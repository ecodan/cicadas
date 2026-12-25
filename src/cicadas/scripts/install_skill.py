# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""Install the bundled Cicadas skill into each coding agent's skills folder (user or project scope).

  cicadas install-skill --agent claude-code,codex [--link] [--update] [--force] [--dest DIR] [--dry-run] [--json] [--uninstall]
  cicadas install-skill --agent all                 # every vendor-confirmed harness, each directory once
  cicadas install-skill --agent cursor --project    # install into the current project instead of the user folder

Agent names, paths and their vendor sources live in harness_registry.py.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import shutil
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import harness_registry as hr
from utils import package_version

SOURCE_DIR: Path = Path(__file__).resolve().parent.parent
STAMP_NAME: str = ".cicadas-install.json"
SKILL_FOLDER: str = "cicadas"
ALL_AGENTS: tuple[str, ...] = hr.all_names()
USER_AGENTS: tuple[str, ...] = tuple(h.name for h in hr.REGISTRY if h.user_dir is not None)
IGNORED: tuple[str, ...] = ("__pycache__", "*.pyc", STAMP_NAME, ".DS_Store")
PROJECT_NOTE: str = "project installs are committed with the repo; some harnesses require you to trust the project before loading project skills"


@dataclass(frozen=True)
class Target:
    """One physical install directory and every selected agent it serves."""

    agents: tuple[str, ...]
    path: Path
    scope: str  # "user" or "project"
    status: str  # "supported", or "experimental" if any served agent is

    @property
    def agent(self) -> str:
        """First agent served; kept for callers that predate grouping."""
        return self.agents[0]


@dataclass
class Result:
    agent: str
    path: str
    action: str
    reason: str = ""
    agents: tuple[str, ...] = ()
    scope: str = "user"
    status: str = hr.SUPPORTED

    def to_dict(self) -> dict[str, Any]:
        return {
            "agent": self.agent,
            "path": self.path,
            "action": self.action,
            "reason": self.reason,
            "agents": list(self.agents or (self.agent,)),
            "scope": self.scope,
            "status": self.status,
        }


class UsageError(Exception):
    pass


def tree_hash(root: Path) -> str:
    """Content hash of the skill tree (relative names and bytes), ignoring caches and the stamp."""
    h = hashlib.sha256()
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root)
        if any(part == "__pycache__" for part in rel.parts) or p.suffix == ".pyc" or p.name in (STAMP_NAME, ".DS_Store") or not p.is_file():
            continue
        h.update(str(rel).encode() + b"\0" + p.read_bytes() + b"\0")
    return h.hexdigest()


def user_root(h: hr.Harness, env: Mapping[str, str]) -> Path | None:
    """Absolute user-level skills folder for a harness, or None when it has none."""
    if h.user_dir is None:
        return None
    home = Path(env.get("HOME") or str(Path.home()))
    base = Path(env.get("XDG_CONFIG_HOME") or str(home / ".config")) if h.user_base == "xdg" else home
    return base / h.user_dir


def group_targets(raw: list[tuple[str, Path, str, str]]) -> list[Target]:
    """Merge (agent, path, scope, status) entries that resolve to the same directory, keeping first-seen order."""
    order: list[str] = []
    merged: dict[str, tuple[list[str], Path, str, str]] = {}
    for agent, path, scope, status in raw:
        key = os.path.normpath(str(path))
        if key not in merged:
            order.append(key)
            merged[key] = ([agent], path, scope, status)
            continue
        agents, p, sc, st = merged[key]
        if agent not in agents:
            agents.append(agent)
        merged[key] = (agents, p, sc, hr.EXPERIMENTAL if hr.EXPERIMENTAL in (st, status) else hr.SUPPORTED)
    return [Target(tuple(merged[k][0]), merged[k][1], merged[k][2], merged[k][3]) for k in order]


def resolve_targets(agents: list[str], env: Mapping[str, str], dest: Path | None, project: bool, cwd: Path) -> tuple[list[Target], list[str]]:
    """Map agent names to install targets; returns (targets, notes). Raises UsageError on bad input before anything is written."""
    notes: list[str] = []
    requested: list[str] = []
    for a in agents:
        requested.extend(hr.supported_names() if a == "all" else [a])
    harnesses, unknown = hr.resolve_selection(requested)
    if unknown:
        raise UsageError(f"unknown agent(s): {', '.join(unknown)}; supported: {', '.join(hr.all_names())}, all")
    named, _ = hr.resolve_selection([a for a in agents if a != "all"])
    explicit_names: set[str] = {h.name for h in named}  # named directly, so errors are fatal and experimental entries are allowed
    if dest is not None and len(harnesses) != 1:
        raise UsageError("--dest needs exactly one --agent")
    scope: str = "project" if project else "user"
    raw: list[tuple[str, Path, str, str]] = []
    for h in harnesses:
        explicit: bool = h.name in explicit_names
        if dest is not None:
            raw.append((h.name, dest / SKILL_FOLDER, scope, h.status))
            continue
        if project:
            if h.project_dir is None:
                if explicit:
                    raise UsageError(f"{h.name} has no project skills folder; omit --project for a user install")
                notes.append(f"{h.name} skipped: it has no project skills folder")
                continue
            raw.append((h.name, cwd / h.project_dir / SKILL_FOLDER, scope, h.status))
        else:
            root = user_root(h, env)
            if root is None:
                if explicit:
                    raise UsageError(f"{h.name} has no user-level skills folder; use --project inside a project")
                notes.append(f"{h.name} skipped: it has no user-level skills folder; run with --project inside a project")
                continue
            raw.append((h.name, root / SKILL_FOLDER, scope, h.status))
    if "all" in agents:
        skipped: list[str] = [h.name for h in hr.REGISTRY if not h.is_supported and h.name not in explicit_names]
        if skipped:
            notes.append(f"skipped experimental (name explicitly to install): {', '.join(skipped)}")
    return group_targets(raw), notes


def read_stamp(path: Path) -> dict[str, Any] | None:
    try:
        data = json.loads((path / STAMP_NAME).read_text())
        return data if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def remove_path(path: Path) -> None:
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.exists():
        shutil.rmtree(path)


def points_at_source(path: Path) -> bool:
    return path.is_symlink() and path.resolve() == SOURCE_DIR.resolve()


def desired_stamp(mode: str, src_hash: str) -> dict[str, Any]:
    return {
        "version": package_version(),
        "source": str(SOURCE_DIR),
        "mode": mode,
        "tree_hash": src_hash,
        "installed_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
    }


def is_cicadas_rule(path: Path) -> bool:
    """True when path is a rule file an older Cicadas wrote: a verbatim SKILL.md copy whose frontmatter says ``name: cicadas``."""
    try:
        text = path.read_text()
    except (OSError, UnicodeDecodeError):
        return False
    if not text.startswith("---"):
        return False
    front = text.split("---", 2)[1] if text.count("---") >= 2 else ""
    return any(line.strip() == f"name: {SKILL_FOLDER}" for line in front.splitlines())


def stage_and_replace(target: Path, make: Any) -> None:
    """Build the new install in a temporary sibling, then swap it in, so a failed copy leaves the old install intact."""
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.parent / f".{target.name}.tmp-{os.getpid()}"
    remove_path(tmp)
    try:
        make(tmp)
        if target.exists() or target.is_symlink():
            remove_path(target)
        tmp.rename(target)
    finally:
        if tmp.exists() or tmp.is_symlink():
            remove_path(tmp)


def _result(t: Target, action: str, reason: str = "") -> Result:
    return Result(t.agent, str(t.path), action, reason, t.agents, t.scope, t.status)


def install_dir(t: Target, link: bool, update: bool, force: bool, dry: bool, src_hash: str) -> Result:
    p = t.path
    mode = "link" if link else "copy"
    stamp = read_stamp(p) if p.is_dir() and not p.is_symlink() else None
    exists = p.exists() or p.is_symlink()
    if not exists:
        action, reason = "installed", ""
    elif points_at_source(p):
        if link:
            return _result(t, "unchanged")
        if not force:
            return _result(t, "skipped", "a link to this source exists; use --force to replace it with a copy")
        action, reason = "replaced", "link replaced by copy"
    elif stamp is not None:
        same = stamp.get("version") == package_version() and stamp.get("source") == str(SOURCE_DIR) and stamp.get("tree_hash") == src_hash
        if same and stamp.get("mode") == mode:
            return _result(t, "unchanged")
        if not (update or force):
            return _result(t, "outdated", f"installed {stamp.get('version')} differs; use --update")
        action, reason = "updated", f"was {stamp.get('version')}"
    else:
        if not force:
            return _result(t, "skipped", "not created by Cicadas; use --force to replace it")
        action, reason = "replaced", "foreign path replaced"
    if dry:
        return _result(t, f"would-be-{action}", reason)

    def make(tmp: Path) -> None:
        if link:
            tmp.symlink_to(SOURCE_DIR.resolve(), target_is_directory=True)
        else:
            shutil.copytree(SOURCE_DIR, tmp, ignore=shutil.ignore_patterns(*IGNORED))
            (tmp / STAMP_NAME).write_text(json.dumps(desired_stamp("copy", src_hash), indent=2) + "\n")

    stage_and_replace(p, make)
    return _result(t, action, reason)


def uninstall(t: Target, dry: bool) -> Result:
    p = t.path
    if not (p.exists() or p.is_symlink()):
        return _result(t, "absent")
    owned = points_at_source(p) or (p.is_dir() and not p.is_symlink() and read_stamp(p) is not None)
    if not owned:
        return _result(t, "skipped", "not created by Cicadas; left in place")
    if dry:
        return _result(t, "would-be-removed")
    remove_path(p)
    return _result(t, "removed")


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="cicadas install-skill", description="Install the Cicadas skill into coding agents' skills folders.")
    ap.add_argument("--agent", required=True, help=f"comma-separated: {', '.join(hr.all_names())}, or all (vendor-confirmed agents only)")
    ap.add_argument("--link", action="store_true", help="symlink to the source instead of copying (for checkouts)")
    ap.add_argument("--update", action="store_true", help="replace an older Cicadas install")
    ap.add_argument("--force", action="store_true", help="replace a path Cicadas did not create")
    ap.add_argument("--project", action="store_true", help="install into the current project's skills folder instead of the user folder")
    ap.add_argument("--dest", type=Path, help="skills folder to use instead of the agent's default (one agent only)")
    ap.add_argument("--dry-run", action="store_true", help="report what would happen, write nothing")
    ap.add_argument("--uninstall", action="store_true", help="remove installs that Cicadas created")
    ap.add_argument("--json", action="store_true", help="print one JSON object on stdout")
    return ap


def run(argv: list[str], env: Mapping[str, str] | None = None, cwd: Path | None = None) -> tuple[int, dict[str, Any]]:
    args = build_parser().parse_args(argv)
    agents: list[str] = [a.strip() for a in args.agent.split(",") if a.strip()]
    try:
        targets, notes = resolve_targets(agents, env if env is not None else os.environ, args.dest, args.project, cwd or Path.cwd())
    except UsageError as e:
        return 1, {"ok": False, "error": str(e), "results": []}
    src_hash: str = "" if args.uninstall else tree_hash(SOURCE_DIR)
    results: list[Result] = []
    code = 0
    for t in targets:
        try:
            if args.uninstall:
                results.append(uninstall(t, args.dry_run))
            else:
                results.append(install_dir(t, args.link, args.update, args.force, args.dry_run, src_hash))
        except OSError as e:
            results.append(_result(t, "failed", str(e)))
            code = 1
    if args.project and not args.uninstall and results:
        notes.append(PROJECT_NOTE)
    return code, {"ok": code == 0, "version": package_version(), "notes": notes, "results": [r.to_dict() for r in results]}


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    try:
        code, out = run(argv)
    except SystemExit as e:  # argparse usage errors
        return int(e.code or 0)
    if "--json" in argv:
        print(json.dumps(out, indent=2))
    else:
        if out.get("error"):
            print(f"[ERR]  {out['error']}", file=sys.stderr)
        for n in out.get("notes", []):
            print(f"[INFO] {n}")
        for r in out["results"]:
            print(
                f"[{'ERR' if r['action'] == 'failed' else 'OK'}]  {','.join(r['agents'])}: {r['action']} {r['path']}"
                + (f" ({r['reason']})" if r["reason"] else "")
            )
    return code


if __name__ == "__main__":
    raise SystemExit(main())
