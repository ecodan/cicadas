# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""Install the bundled Cicadas skill into each coding agent's user-level skills folder.

  cicadas install-skill --agent claude-code,codex [--link] [--update] [--force] [--dest DIR] [--dry-run] [--json] [--uninstall]
  cicadas install-skill --agent cursor --project          # writes .cursor/rules/cicadas.mdc in the current project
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

from utils import package_version

SOURCE_DIR: Path = Path(__file__).resolve().parent.parent
STAMP_NAME: str = ".cicadas-install.json"
SKILL_FOLDER: str = "cicadas"
USER_AGENTS: tuple[str, ...] = ("claude-code", "codex", "antigravity", "rovodev")
ALL_AGENTS: tuple[str, ...] = (*USER_AGENTS, "cursor")
IGNORED: tuple[str, ...] = ("__pycache__", "*.pyc", STAMP_NAME, ".DS_Store")


@dataclass(frozen=True)
class Target:
    agent: str
    path: Path
    kind: str  # "skill-dir" or "cursor-rule"


@dataclass
class Result:
    agent: str
    path: str
    action: str
    reason: str = ""

    def to_dict(self) -> dict[str, str]:
        return {"agent": self.agent, "path": self.path, "action": self.action, "reason": self.reason}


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


def resolve_targets(agents: list[str], env: Mapping[str, str], dest: Path | None, project: bool, cwd: Path) -> tuple[list[Target], list[str]]:
    """Map agent names to install targets; returns (targets, notes). Raises UsageError on bad input before anything is written."""
    notes: list[str] = []
    names: list[str] = list(ALL_AGENTS) if agents == ["all"] else agents
    unknown: list[str] = [a for a in names if a not in ALL_AGENTS]
    if unknown:
        raise UsageError(f"unknown agent(s): {', '.join(unknown)}; supported: {', '.join(ALL_AGENTS)}, all")
    if dest is not None and len(names) != 1:
        raise UsageError("--dest needs exactly one --agent")
    home = Path(env.get("HOME") or str(Path.home()))
    roots: dict[str, Path] = {
        "claude-code": home / ".claude" / "skills",
        "codex": Path(env.get("CODEX_HOME") or str(home / ".codex")) / "skills",
        "antigravity": home / ".agents" / "skills",
        "rovodev": home / ".rovodev" / "skills",
    }
    targets: list[Target] = []
    for a in names:
        if a == "cursor":
            if not project:
                if agents == ["all"]:
                    notes.append("cursor skipped: it has no user-level skills folder; run with --agent cursor --project inside a project")
                    continue
                raise UsageError("cursor has no user-level skills folder; use --agent cursor --project inside a project")
            targets.append(Target(a, cwd / ".cursor" / "rules" / "cicadas.mdc", "cursor-rule"))
        else:
            root = dest if dest is not None else roots[a]
            targets.append(Target(a, root / SKILL_FOLDER, "skill-dir"))
    return targets, notes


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


def desired_stamp(mode: str) -> dict[str, Any]:
    return {"version": package_version(), "source": str(SOURCE_DIR), "mode": mode, "tree_hash": tree_hash(SOURCE_DIR),
            "installed_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")}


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


def install_dir(t: Target, link: bool, update: bool, force: bool, dry: bool) -> Result:
    p = t.path
    mode = "link" if link else "copy"
    stamp = read_stamp(p) if p.is_dir() and not p.is_symlink() else None
    exists = p.exists() or p.is_symlink()
    if not exists:
        action, reason = "installed", ""
    elif points_at_source(p):
        if link:
            return Result(t.agent, str(p), "unchanged")
        if not force:
            return Result(t.agent, str(p), "skipped", "a link to this source exists; use --force to replace it with a copy")
        action, reason = "replaced", "link replaced by copy"
    elif stamp is not None:
        same = stamp.get("version") == package_version() and stamp.get("source") == str(SOURCE_DIR) and stamp.get("tree_hash") == tree_hash(SOURCE_DIR)
        if same and stamp.get("mode") == mode:
            return Result(t.agent, str(p), "unchanged")
        if not (update or force):
            return Result(t.agent, str(p), "outdated", f"installed {stamp.get('version')} differs; use --update")
        action, reason = "updated", f"was {stamp.get('version')}"
    else:
        if not force:
            return Result(t.agent, str(p), "skipped", "not created by Cicadas; use --force to replace it")
        action, reason = "replaced", "foreign path replaced"
    if dry:
        return Result(t.agent, str(p), f"would-be-{action}", reason)

    def make(tmp: Path) -> None:
        if link:
            tmp.symlink_to(SOURCE_DIR.resolve(), target_is_directory=True)
        else:
            shutil.copytree(SOURCE_DIR, tmp, ignore=shutil.ignore_patterns(*IGNORED))
            (tmp / STAMP_NAME).write_text(json.dumps(desired_stamp("copy"), indent=2) + "\n")

    stage_and_replace(p, make)
    return Result(t.agent, str(p), action, reason)


def install_rule(t: Target, update: bool, force: bool, dry: bool) -> Result:
    p = t.path
    src = (SOURCE_DIR / "SKILL.md").read_text()
    if p.exists():
        if p.read_text() == src:
            return Result(t.agent, str(p), "unchanged")
        if not (update or force):
            return Result(t.agent, str(p), "outdated", "differs from this SKILL.md; use --update")
        action = "updated"
    else:
        action = "installed"
    if dry:
        return Result(t.agent, str(p), f"would-be-{action}")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(src)
    return Result(t.agent, str(p), action)


def uninstall(t: Target, dry: bool) -> Result:
    p = t.path
    if not (p.exists() or p.is_symlink()):
        return Result(t.agent, str(p), "absent")
    owned = points_at_source(p) or (t.kind == "skill-dir" and p.is_dir() and not p.is_symlink() and read_stamp(p) is not None)
    if t.kind == "cursor-rule":
        owned = p.is_file() and p.read_text() == (SOURCE_DIR / "SKILL.md").read_text()
    if not owned:
        return Result(t.agent, str(p), "skipped", "not created by Cicadas; left in place")
    if dry:
        return Result(t.agent, str(p), "would-be-removed")
    remove_path(p)
    return Result(t.agent, str(p), "removed")


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="cicadas install-skill", description="Install the Cicadas skill into coding agents' user-level skills folders.")
    ap.add_argument("--agent", required=True, help=f"comma-separated: {', '.join(ALL_AGENTS)}, or all")
    ap.add_argument("--link", action="store_true", help="symlink to the source instead of copying (for checkouts)")
    ap.add_argument("--update", action="store_true", help="replace an older Cicadas install")
    ap.add_argument("--force", action="store_true", help="replace a path Cicadas did not create")
    ap.add_argument("--project", action="store_true", help="cursor only: write .cursor/rules/cicadas.mdc in the current project")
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
    results: list[Result] = []
    code = 0
    for t in targets:
        try:
            if args.uninstall:
                results.append(uninstall(t, args.dry_run))
            elif t.kind == "cursor-rule":
                results.append(install_rule(t, args.update, args.force, args.dry_run))
            else:
                results.append(install_dir(t, args.link, args.update, args.force, args.dry_run))
        except OSError as e:
            results.append(Result(t.agent, str(t.path), "failed", str(e)))
            code = 1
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
            print(f"[{'ERR' if r['action'] == 'failed' else 'OK'}]  {r['agent']}: {r['action']} {r['path']}" + (f" ({r['reason']})" if r["reason"] else ""))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
