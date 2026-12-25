# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""`cicadas headless policy show|init|set`: inspect and tune the review policy."""

from __future__ import annotations

import argparse
import copy
import json
import os
from pathlib import Path
from typing import Any

import review_policy as rp
from headless_common import EXIT_OK, HeadlessError, report
from headless_config import policy_path

PROFILES: tuple[str, ...] = ("default", "escalate_all")
BUILD_TYPES: tuple[str, ...] = ("initiative", "tweak", "bug")
LEVELS: tuple[str, ...] = ("warn", "extreme")
NO_PROTECTED_NOTICE: str = "No protected paths are set; set protected_paths for sensitive areas."


def _fail(code: str, message: str, fix: str = "") -> HeadlessError:
    return HeadlessError(code, message, fix)


def profile_policy(profile: str) -> dict[str, Any]:
    """The policy file content for a named profile (a full schema 2 document)."""
    if profile not in PROFILES:
        raise _fail("unknown_profile", f"unknown profile {profile!r}", f"use one of: {', '.join(PROFILES)}")
    policy: dict[str, Any] = rp.packaged_default()
    if profile == "escalate_all":
        policy.update(profile="escalate_all", mode="escalate_all")
    return policy


def write_atomic(path: Path, policy: dict[str, Any]) -> None:
    """Write JSON through a temp file and rename, so a failure never leaves a half-written policy."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp: Path = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(policy, indent=2) + "\n")
    os.replace(tmp, path)


# --- show ------------------------------------------------------------------------------

def cmd_show(args: argparse.Namespace) -> int:
    build_type: str | None = args.build_type
    if build_type is not None and build_type not in BUILD_TYPES:
        raise _fail("unknown_build_type", f"unknown build type {build_type!r}", f"use one of: {', '.join(BUILD_TYPES)}")
    path: Path = policy_path()
    policy: dict[str, Any] = rp.load_policy(path)
    soft: dict[str, Any] = {
        k: ({build_type: v[build_type]} if build_type else v)
        for k, v in (policy.get("soft_signals") or {}).items()
        if not build_type or build_type in v
    }
    payload: dict[str, Any] = {
        "ok": True, "source": "project" if path.exists() else "default", "path": str(path),
        "profile": policy.get("profile", "legacy"),
        "schema_version": policy["schema_version"], "mode": policy["mode"], "soft_signals": soft, "protected_paths": policy["protected_paths"],
        "sampling": policy["sampling"],
    }
    if not rp.is_current_schema(policy):
        payload["thresholds"] = policy["thresholds"]
    lines: list[str] = [
        f"Policy: {payload['source']} ({payload['profile']}), schema {payload['schema_version']}, mode {payload['mode']}",
        f"File: {path}",
    ]
    for signal, per_type in soft.items():
        for bt, lv in per_type.items():
            lines.append(f"  {signal}.{bt}: warn {lv['warn']}, extreme {lv['extreme']}")
    if "thresholds" in payload:
        lines.append("  thresholds (schema 1): " + ", ".join(f"{k}={v}" for k, v in payload["thresholds"].items()))
    lines.append(f"Sampling rate: {payload['sampling']['rate']}")
    lines.append("Protected paths: " + (", ".join(payload["protected_paths"]) if payload["protected_paths"] else NO_PROTECTED_NOTICE))
    return report(args, payload, EXIT_OK, "\n".join(lines))


# --- init ------------------------------------------------------------------------------

def cmd_init(args: argparse.Namespace) -> int:
    path: Path = policy_path()
    if path.exists() and not args.force:
        raise _fail("policy_exists", f"{path} already exists", "pass --force to overwrite it")
    policy: dict[str, Any] = profile_policy(args.profile)
    write_atomic(path, policy)
    return report(args, {"ok": True, "path": str(path), "profile": args.profile}, EXIT_OK, f"[OK]   wrote {path} ({args.profile} profile)")


# --- set -------------------------------------------------------------------------------

def _number(raw: str, key: str, lo: float, hi: float | None, as_int: bool) -> float | int:
    try:
        n: float = float(raw)
    except ValueError as e:
        raise _fail("invalid_value", f"{key}: {raw!r} is not a number", "give a number") from e
    if n != n or n < lo or (hi is not None and n > hi):
        top: str = "infinity" if hi is None else format(hi, "g")
        raise _fail("invalid_value", f"{key}: {raw} must be between {lo:g} and {top}", "give a value in range")
    return int(n) if as_int and n == int(n) else n


def _parse_key(key: str) -> tuple[str, list[str]]:
    """Returns (kind, path) where kind is mode|rate|paths|signal."""
    if key == "mode":
        return "mode", ["mode"]
    if key == "sampling.rate":
        return "rate", ["sampling", "rate"]
    if key == "protected_paths":
        return "paths", ["protected_paths"]
    parts: list[str] = key.split(".")
    if len(parts) in (2, 3) and parts[0] in rp.SOFT_SIGNALS and parts[1] in BUILD_TYPES and (len(parts) == 2 or parts[2] in LEVELS):
        return "signal", ["soft_signals", parts[0], parts[1], parts[2] if len(parts) == 3 else "extreme"]
    raise _fail("unknown_key", f"unknown key {key!r}", "use mode, sampling.rate, protected_paths, or SIGNAL.BUILD_TYPE[.warn|.extreme] "
                f"(SIGNAL: {', '.join(rp.SOFT_SIGNALS)}; BUILD_TYPE: {', '.join(BUILD_TYPES)})")


def _get(d: dict[str, Any], path: list[str]) -> Any:
    for p in path:
        d = d.get(p) if isinstance(d, dict) else None  # type: ignore[assignment]
    return d


def _put(d: dict[str, Any], path: list[str], value: Any) -> None:
    for p in path[:-1]:
        d = d.setdefault(p, {})
    d[path[-1]] = value


def _convert(kind: str, path: list[str], raw: str, key: str) -> Any:
    if kind == "mode":
        if raw not in rp.MODES:
            raise _fail("invalid_value", f"mode must be one of {rp.MODES}, got {raw!r}", "set mode to escalate_all or enforce")
        return raw
    if kind == "rate":
        return _number(raw, key, 0.0, 1.0, False)
    if kind == "paths":
        return [x.strip() for x in raw.split(",") if x.strip()]
    signal: str = path[1]
    return _number(raw, key, 0.0, 1.0 if signal == "confidence" else None, signal != "confidence")


def _check_pair(merged: dict[str, Any], path: list[str], key: str) -> None:
    """warn and extreme must be ordered: confidence warns above its floor; every other signal warns below its ceiling."""
    entry: dict[str, Any] = _get(merged, path[:-1]) or {}
    warn, extreme = entry.get("warn"), entry.get("extreme")
    if warn is None or extreme is None:
        return
    bad: bool = warn < extreme if path[1] == "confidence" else warn > extreme
    if bad:
        order: str = "at least" if path[1] == "confidence" else "at most"
        raise _fail("invalid_value", f"{key}: warn ({warn}) must be {order} extreme ({extreme})", "adjust the other level first or set both")


def cmd_set(args: argparse.Namespace) -> int:
    kind, path = _parse_key(args.key)
    new: Any = _convert(kind, path, args.value, args.key)
    pfile: Path = policy_path()
    if pfile.exists():
        rp.load_policy(pfile)  # fails closed on an unreadable or invalid file before anything is written
        raw: dict[str, Any] = json.loads(pfile.read_text())
        if raw.get("schema_version") != rp.CURRENT_SCHEMA:
            raise _fail("policy_schema_1", f"{pfile.name} is a schema 1 policy; set works on schema 2",
                        "run `policy init --profile default --force` to replace it")
    else:
        raw = profile_policy("default")
    effective: dict[str, Any] = rp.merge_policy(rp.packaged_default(), copy.deepcopy(raw))
    old: Any = _get(effective, path)
    _put(raw, path, new)
    effective = rp.merge_policy(rp.packaged_default(), copy.deepcopy(raw))
    if kind == "signal":
        _check_pair(effective, path, args.key)
    write_atomic(pfile, raw)
    return report(args, {"ok": True, "key": args.key, "old": old, "new": new, "path": str(pfile)}, EXIT_OK, f"[OK]   {args.key}: {old} -> {new}")


def cmd_policy(args: argparse.Namespace) -> int:
    return {"show": cmd_show, "init": cmd_init, "set": cmd_set}[args.policy_cmd](args)
