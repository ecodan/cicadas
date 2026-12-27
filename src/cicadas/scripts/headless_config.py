# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""Preset keys, validation and approver resolution for headless mode."""

from __future__ import annotations

import json
import logging
import os
import re
from pathlib import Path
from typing import Any

from headless_common import caller_path, caller_root
from utils import get_registry_dir, user_config_path

LOG_FORMAT: str = "%(asctime)s [%(levelname)s] <%(filename)s:%(lineno)s> %(message)s"
logger: logging.Logger = logging.getLogger("cicadas.headless")

NAME_RE: re.Pattern[str] = re.compile(r"^[a-z0-9][a-z0-9-]*$")
BUILD_TYPES: tuple[str, ...] = ("initiative", "tweak", "bug", "auto")
PROFILES: tuple[str, ...] = ("product", "technical", "mixed")
PACES: tuple[str, ...] = ("doc", "section", "full")

# Keys that belong to the committed policy; `configure` refuses them.
POLICY_KEYS: frozenset[str] = frozenset(
    {"mode", "thresholds", "protected_paths", "sampling", "approvers", "gate_all_kickoffs", "acceptance", "acceptance_thresholds",
     "schema_version", "profile", "soft_signals"}
)

PRESET_KEYS: dict[str, str] = {
    "headless": "bool",
    "build_type": "enum:" + ",".join(BUILD_TYPES),
    "pace": "enum:" + ",".join(PACES),
    "initiative_profile": "enum:" + ",".join(PROFILES),
    "requirements": "path",
    "references": "list",
    "intent": "str",
    "commit": "bool",
    "max_check_attempts": "int",
}


class ConfigError(Exception):
    """Raised for an invalid preset; carries a stable reason code and a fix hint."""

    def __init__(self, code: str, message: str, fix: str = "") -> None:
        super().__init__(message)
        self.code: str = code
        self.fix: str = fix


def spec_folder(name: str) -> Path:
    """Return active/{name} if it exists, otherwise drafts/{name}."""
    base: Path = get_registry_dir()
    active: Path = base / "active" / name
    return active if active.exists() else base / "drafts" / name


def check_name(name: str) -> None:
    if not NAME_RE.match(name):
        raise ConfigError("invalid_name", f"Invalid initiative name {name!r}", "use [a-z0-9][a-z0-9-]*")


def _coerce(key: str, raw: str) -> Any:
    kind: str = PRESET_KEYS[key]
    if kind == "bool":
        if raw.lower() in ("true", "1", "yes"):
            return True
        if raw.lower() in ("false", "0", "no"):
            return False
        raise ConfigError("invalid_preset", f"{key} must be true or false, got {raw!r}", f"configure {key}=true")
    if kind == "int":
        try:
            value: int = int(raw)
        except ValueError as e:
            raise ConfigError("invalid_preset", f"{key} must be an integer, got {raw!r}", f"configure {key}=3") from e
        if value < 1:
            raise ConfigError("invalid_preset", f"{key} must be >= 1", f"configure {key}=3")
        return value
    if kind.startswith("enum:"):
        allowed: list[str] = kind[5:].split(",")
        if raw not in allowed:
            raise ConfigError("invalid_preset", f"{key} must be one of {allowed}, got {raw!r}", f"configure {key}={allowed[0]}")
        return raw
    if kind == "list":
        return [x.strip() for x in raw.split(",") if x.strip()]
    return raw


def config_path(name: str) -> Path:
    return spec_folder(name) / "emergence-config.json"


def load_presets(name: str) -> dict[str, Any]:
    path: Path = config_path(name)
    if not path.exists():
        return {}
    try:
        data: Any = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as e:
        raise ConfigError("invalid_preset", f"Unreadable {path.name}: {e}", "rewrite it with `headless configure`") from e
    if not isinstance(data, dict):
        raise ConfigError("invalid_preset", f"{path.name} must be a JSON object", "rewrite it with `headless configure`")
    return data


def validate_presets(presets: dict[str, Any]) -> None:
    """Validate a merged preset dict; raises ConfigError naming the first bad key."""
    for key in presets:
        if key in POLICY_KEYS:
            raise ConfigError("policy_key", f"{key!r} belongs to the committed policy", "edit .cicadas/review-policy.json")
    if presets.get("headless") is True:
        if "build_type" not in presets:
            raise ConfigError("invalid_preset", "build_type is required when headless is true", "configure build_type=initiative")
        if not presets.get("requirements"):
            raise ConfigError("invalid_preset", "requirements is required when headless is true", "configure requirements=requirements.md")
    for key, kind in PRESET_KEYS.items():
        if key not in presets:
            continue
        value: Any = presets[key]
        ok: bool = True
        if kind == "bool":
            ok = isinstance(value, bool)
        elif kind == "int":
            ok = isinstance(value, int) and not isinstance(value, bool) and value >= 1
        elif kind.startswith("enum:"):
            ok = value in kind[5:].split(",")
        elif kind == "list":
            ok = isinstance(value, list) and all(isinstance(x, str) for x in value)
        else:
            ok = isinstance(value, str) and bool(value)
        if not ok:
            raise ConfigError("invalid_preset", f"{key} has an invalid value {value!r}", f"configure {key}=<{kind}>")
    if presets.get("build_type") in ("initiative",) and presets.get("initiative_profile") is None:
        # default profile is applied at `start`; nothing to reject here.
        pass


def write_presets(name: str, pairs: list[str]) -> list[str]:
    """Merge key=value pairs into emergence-config.json atomically; returns written keys."""
    check_name(name)
    folder: Path = spec_folder(name)
    if not folder.exists():
        raise ConfigError("no_folder", f"No drafts or active folder for {name}", f"mkdir -p .cicadas/drafts/{name}")
    current: dict[str, Any] = load_presets(name)
    written: list[str] = []
    for pair in pairs:
        if "=" not in pair:
            raise ConfigError("invalid_preset", f"Expected key=value, got {pair!r}", "configure key=value")
        key, raw = pair.split("=", 1)
        if key in POLICY_KEYS:
            raise ConfigError("policy_key", f"{key!r} belongs to the committed policy", "edit .cicadas/review-policy.json")
        if key not in PRESET_KEYS:
            raise ConfigError("invalid_preset", f"Unknown preset key {key!r}", f"known keys: {', '.join(sorted(PRESET_KEYS))}")
        current[key] = _coerce(key, raw)
        written.append(key)
    validate_merged: dict[str, Any] = dict(current)
    # requirements/build_type only mandatory once headless is on; validate shape always.
    validate_presets(validate_merged)
    path: Path = config_path(name)
    tmp: Path = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(current, indent=2) + "\n")
    os.replace(tmp, path)
    return written


def policy_path() -> Path:
    override: str | None = os.environ.get("CICADAS_REVIEW_POLICY")
    # Read from the calling checkout, so an uncommitted policy still applies to a run in its workspace.
    return caller_path(override) if override else caller_root() / ".cicadas" / "review-policy.json"


def global_config_path() -> Path:
    override: str | None = os.environ.get("CICADAS_GLOBAL_CONFIG")
    return caller_path(os.path.expanduser(override)) if override else user_config_path()


def resolve_approvers() -> list[str]:
    """Policy approvers win; otherwise global config headless.approvers; else empty (no allowlist)."""
    try:
        pol: Any = json.loads(policy_path().read_text()) if policy_path().exists() else {}
    except (OSError, json.JSONDecodeError):
        pol = {}
    if isinstance(pol, dict) and pol.get("approvers"):
        return [str(a) for a in pol["approvers"]]
    gpath: Path = global_config_path()
    try:
        g: Any = json.loads(gpath.read_text()) if gpath.exists() else {}
    except (OSError, json.JSONDecodeError):
        g = {}
    approvers: Any = (g.get("headless") or {}).get("approvers") if isinstance(g, dict) else None
    return [str(a) for a in approvers] if approvers else []
