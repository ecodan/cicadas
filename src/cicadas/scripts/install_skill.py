# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""Install the bundled Cicadas skill and its companion skills into each coding agent's skills folder (user or project scope).

  cicadas install-skill --agent claude-code,codex [--link] [--update] [--force [SKILL]] [--dest DIR] [--dry-run] [--json] [--uninstall]
  cicadas install-skill --agent all                 # every vendor-confirmed harness, each directory once
  cicadas install-skill --agent cursor --project    # install into the current project instead of the user folder

Agent names, paths and their vendor sources live in harness_registry.py. To ship another companion, add its folder
under companions/ and its name to COMPANION_SKILLS.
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
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import harness_registry as hr
from utils import package_version

SOURCE_DIR: Path = Path(__file__).resolve().parent.parent
STAMP_NAME: str = ".cicadas-install.json"
SKILL_FOLDER: str = "cicadas"
COMPANIONS_DIR: str = "companions"
COMPANION_SKILLS: tuple[str, ...] = ("cicadas-pr-prep",)  # names are needed even in an installed copy, which has no companions/
ALL_AGENTS: tuple[str, ...] = hr.all_names()
USER_AGENTS: tuple[str, ...] = tuple(h.name for h in hr.REGISTRY if h.user_dir is not None)
IGNORED: tuple[str, ...] = ("__pycache__", "*.pyc", STAMP_NAME, ".DS_Store", COMPANIONS_DIR)
PROBLEM_STATES: tuple[str, ...] = ("outdated", "missing", "shadowed", "legacy", "foreign")
FROM_PACKAGE: str = "run install-skill from the Cicadas package or a checkout"
PROJECT_NOTE: str = "project installs are committed with the repo; some harnesses require you to trust the project before loading project skills"


@dataclass(frozen=True)
class Skill:
    """A skill Cicadas ships: the main one, or a companion installed beside it."""

    name: str
    source: Path

    @property
    def available(self) -> bool:
        """False for a companion when running from an installed copy, which holds only the main skill."""
        return (self.source / "SKILL.md").is_file()


def shipped_skills() -> tuple[Skill, ...]:
    """Main skill first."""
    return (Skill(SKILL_FOLDER, SOURCE_DIR), *(Skill(n, SOURCE_DIR / COMPANIONS_DIR / n) for n in COMPANION_SKILLS))


def skill_source(name: str) -> Path:
    return next(s.source for s in shipped_skills() if s.name == name)


def source_hashes() -> dict[str, str]:
    """Content hash per skill; empty for one whose source is not in this copy."""
    return {s.name: tree_hash(s.source) if s.available else "" for s in shipped_skills()}


@dataclass(frozen=True)
class Target:
    """One physical install directory and every selected agent it serves."""

    agents: tuple[str, ...]
    path: Path
    scope: str  # "user" or "project"
    status: str  # "supported", or "experimental" if any served agent is
    skill: str = SKILL_FOLDER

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
    skill: str = SKILL_FOLDER

    def to_dict(self) -> dict[str, Any]:
        return {
            "agent": self.agent,
            "path": self.path,
            "action": self.action,
            "reason": self.reason,
            "agents": list(self.agents or (self.agent,)),
            "scope": self.scope,
            "status": self.status,
            "skill": self.skill,
        }


class UsageError(Exception):
    pass


def tree_hash(root: Path) -> str:
    """Content hash of the skill tree (relative names and bytes), ignoring caches, the stamp and companion skills."""
    h = hashlib.sha256()
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root)
        if any(part in ("__pycache__", COMPANIONS_DIR) for part in rel.parts) or not p.is_file():
            continue
        if p.suffix == ".pyc" or p.name in (STAMP_NAME, ".DS_Store"):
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


def detect_harnesses(env: Mapping[str, str]) -> list[tuple[str, str]]:
    """Harnesses that appear installed on this machine as (name, evidence). Read-only: only checks existence."""
    home = Path(env.get("HOME") or str(Path.home()))
    search: str = env.get("PATH", "")
    found: list[tuple[str, str]] = []
    for h in hr.REGISTRY:
        evidence: list[str] = [f"found {home / d}" for d in h.detect_dirs if (home / d).exists()]
        for exe in h.detect_exes:
            hit = shutil.which(exe, path=search)
            if hit:
                evidence.append(f"found executable {hit}")
        if evidence:
            found.append((h.name, "; ".join(evidence)))
    return found


def expand_agents(agents: list[str], env: Mapping[str, str], notes: list[str]) -> tuple[list[hr.Harness], set[str]]:
    """Resolve names, aliases and the all / detected selectors to registry entries.

    Returns (entries, names given directly). Raises UsageError for unknown names.
    """
    requested: list[str] = []
    for a in agents:
        if a == "all":
            requested.extend(hr.supported_names())
        elif a == "detected":
            hits: list[tuple[str, str]] = detect_harnesses(env)
            sup: list[str] = [n for n, _ in hits if hr.find(n) is not None and hr.find(n).is_supported]  # type: ignore[union-attr]
            exp: list[str] = [n for n, _ in hits if n not in sup]
            requested.extend(sup)
            if exp:
                notes.append(f"detected but experimental (name explicitly to install): {', '.join(exp)}")
            if not sup:
                notes.append("no supported harness detected; name one with --agent")
        else:
            requested.append(a)
    harnesses, unknown = hr.resolve_selection(requested)
    if unknown:
        raise UsageError(f"unknown agent(s): {', '.join(unknown)}; supported: {', '.join(hr.all_names())}, all, detected")
    named, _ = hr.resolve_selection([a for a in agents if a not in hr.SELECTORS])
    return harnesses, {h.name for h in named}  # named directly: errors are fatal and experimental entries are allowed


def resolve_targets(agents: list[str], env: Mapping[str, str], dest: Path | None, project: bool, cwd: Path) -> tuple[list[Target], list[str]]:
    """Map agent names to install targets; returns (targets, notes). Raises UsageError on bad input before anything is written."""
    notes: list[str] = []
    harnesses, explicit_names = expand_agents(agents, env, notes)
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


def expand_skills(targets: list[Target]) -> list[Target]:
    """One target per shipped skill for each folder: the main skill, then its companions beside it."""
    return [replace(t, path=t.path.with_name(s.name), skill=s.name) for t in targets for s in shipped_skills()]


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


def points_at_source(path: Path, skill: str = SKILL_FOLDER) -> bool:
    return path.is_symlink() and path.resolve() == skill_source(skill).resolve()


def desired_stamp(mode: str, src_hash: str, skill: str) -> dict[str, Any]:
    return {
        "version": package_version(),
        "source": str(skill_source(skill)),
        "mode": mode,
        "tree_hash": src_hash,
        "installed_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
    }


def is_cicadas_rule(path: Path) -> bool:
    """True when path is a rule file Cicadas wrote: a SKILL.md copy, or the combined Cursor rule, whose frontmatter says ``name: cicadas``."""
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
    return Result(t.agent, str(t.path), action, reason, t.agents, t.scope, t.status, t.skill)


def force_flag(skill: str) -> str:
    """The --force that replaces this skill's folder. A companion must be named, so forcing the main skill cannot remove someone's folder."""
    return "--force" if skill == SKILL_FOLDER else f"--force {skill}"


def install_dir(t: Target, link: bool, update: bool, forced: list[str], dry: bool, src_hash: str) -> Result:
    """Install one skill. forced holds the names given to --force; a folder Cicadas did not create is replaced only when named."""
    p = t.path
    source: Path = skill_source(t.skill)
    force: bool = SKILL_FOLDER in forced or t.skill in forced
    mode = "link" if link else "copy"
    stamp = read_stamp(p) if p.is_dir() and not p.is_symlink() else None
    exists = p.exists() or p.is_symlink()
    if not exists:
        action, reason = "installed", ""
    elif points_at_source(p, t.skill):
        if link:
            return _result(t, "unchanged")
        if not force:
            return _result(t, "skipped", "a link to this source exists; use --force to replace it with a copy")
        action, reason = "replaced", "link replaced by copy"
    elif stamp is not None:
        same = stamp.get("version") == package_version() and stamp.get("source") == str(source) and stamp.get("tree_hash") == src_hash
        if same and stamp.get("mode") == mode:
            return _result(t, "unchanged")
        if not (update or force):
            return _result(t, "outdated", f"installed {stamp.get('version')} differs; use --update")
        action, reason = "updated", f"was {stamp.get('version')}"
    else:
        if t.skill not in forced:
            return _result(t, "skipped", f"not created by Cicadas; use {force_flag(t.skill)} to replace it")
        action, reason = "replaced", "foreign path replaced"
    if dry:
        return _result(t, f"would-be-{action}", reason)

    def make(tmp: Path) -> None:
        if link:
            tmp.symlink_to(source.resolve(), target_is_directory=True)
        else:
            shutil.copytree(source, tmp, ignore=shutil.ignore_patterns(*IGNORED))
            (tmp / STAMP_NAME).write_text(json.dumps(desired_stamp("copy", src_hash, t.skill), indent=2) + "\n")

    stage_and_replace(p, make)
    return _result(t, action, reason)


def uninstall(t: Target, dry: bool) -> Result:
    p = t.path
    if not (p.exists() or p.is_symlink()):
        return _result(t, "absent")
    owned = points_at_source(p, t.skill) or (p.is_dir() and not p.is_symlink() and read_stamp(p) is not None)
    if not owned:
        return _result(t, "skipped", "not created by Cicadas; left in place")
    if dry:
        return _result(t, "would-be-removed")
    remove_path(p)
    return _result(t, "removed")


@dataclass
class Finding:
    agents: tuple[str, ...]
    path: str
    scope: str
    state: str  # current, absent, outdated, missing, shadowed, legacy or foreign
    detail: str = ""
    fix: str = ""
    skill: str = SKILL_FOLDER

    @property
    def is_problem(self) -> bool:
        return self.state in PROBLEM_STATES

    def to_dict(self) -> dict[str, Any]:
        return {
            "agents": list(self.agents),
            "path": self.path,
            "scope": self.scope,
            "state": self.state,
            "detail": self.detail,
            "fix": self.fix,
            "skill": self.skill,
        }


def classify_install(path: Path, src_hash: str, skill: str = SKILL_FOLDER) -> tuple[str, str]:
    """(state, detail) for one skill directory: absent, current, outdated or foreign. Read-only.

    With an empty src_hash (the source is not in this copy) only the version is compared.
    """
    if not (path.exists() or path.is_symlink()):
        return "absent", ""
    if points_at_source(path, skill):
        return "current", "link to this source"
    stamp = read_stamp(path) if path.is_dir() and not path.is_symlink() else None
    if stamp is None:
        return "foreign", "not created by Cicadas"
    if not src_hash:  # an installed copy knows its version only from its own stamp
        ours: str = str((read_stamp(SOURCE_DIR) or {}).get("version") or package_version())
        return ("current" if stamp.get("version") == ours else "outdated"), f"installed {stamp.get('version')}, compared by version only"
    same_content: bool = stamp.get("source") == str(skill_source(skill)) and stamp.get("tree_hash") == src_hash
    if stamp.get("version") == package_version() and same_content:
        return "current", f"installed {stamp.get('version')}"
    if stamp.get("version") == package_version():
        return "outdated", f"installed {stamp.get('version')}, but the skill content or source location has changed since"
    return "outdated", f"installed {stamp.get('version')} differs from {package_version()}"


def installed_signature(path: Path, src_hash: str, skill: str) -> tuple[str, str] | None:
    """(version, tree hash) of a Cicadas install at path, or None when there is none."""
    if points_at_source(path, skill):
        return package_version(), src_hash
    stamp = read_stamp(path) if path.is_dir() and not path.is_symlink() else None
    return (str(stamp.get("version")), str(stamp.get("tree_hash"))) if stamp else None


def install_cmd(agents: tuple[str, ...], project: bool, flag: str = "") -> str:
    return f"cicadas install-skill --agent {','.join(agents)}" + (" --project" if project else "") + (f" {flag}" if flag else "")


def legacy_paths(h: hr.Harness, env: Mapping[str, str], cwd: Path) -> list[tuple[Path, str, str]]:
    """Locations older Cicadas versions or install.sh wrote for this harness, as (path, kind, skill) where kind is dir or rule."""
    home = Path(env.get("HOME") or str(Path.home()))
    folders: list[Path] = [home / d for d in h.legacy_user_dirs]
    if h.name == "codex" and env.get("CODEX_HOME"):  # the old Codex install honored CODEX_HOME, and install.sh still does
        folders.append(Path(env["CODEX_HOME"]) / "skills")
    out: list[tuple[Path, str, str]] = [(folder / s.name, "dir", s.name) for folder in folders for s in shipped_skills()]
    out.extend((cwd / f, "rule", SKILL_FOLDER) for f in h.legacy_rule_files)
    return out


def legacy_owned(path: Path, kind: str, skill: str) -> bool:
    if kind == "rule":
        return path.is_file() and is_cicadas_rule(path)
    return points_at_source(path, skill) or (path.is_dir() and not path.is_symlink() and read_stamp(path) is not None)


def shadow_findings(t: Target, env: Mapping[str, str], src_hash: str) -> list[Finding]:
    """A project install overrides a user install of the same agent; report it when the two differ."""
    home = Path(env.get("HOME") or str(Path.home()))
    mine = installed_signature(t.path, src_hash, t.skill)
    out: list[Finding] = []
    seen: set[str] = set()
    for name in t.agents:
        h = hr.find(name)
        if h is None or mine is None:
            continue
        roots: list[Path | None] = [user_root(h, env), *(home / d for d in h.reads_user)]
        for root in roots:
            if root is None:
                continue
            other = root / t.skill
            sig = installed_signature(other, src_hash, t.skill)
            if sig is None or sig == mine or os.path.normpath(str(other)) in seen:
                continue
            seen.add(os.path.normpath(str(other)))
            out.append(
                Finding(
                    t.agents,
                    str(t.path),
                    t.scope,
                    "shadowed",
                    f"project {t.path} ({mine[0]}) overrides user {other} ({sig[0]})",
                    install_cmd(t.agents, False, "--update"),
                    t.skill,
                )
            )
    return out


def legacy_findings(harnesses: list[hr.Harness], env: Mapping[str, str], cwd: Path) -> list[Finding]:
    out: list[Finding] = []
    for h in harnesses:
        for path, kind, skill in legacy_paths(h, env, cwd):
            if not (path.exists() or path.is_symlink()):
                continue
            scope: str = "project" if kind == "rule" else "user"
            if legacy_owned(path, kind, skill):
                fix = f"{install_cmd((h.name,), False)} then {install_cmd((h.name,), False, '--uninstall --legacy')}"
                detail = f"created by an older Cicadas; {h.label} now reads {h.user_dir}"
                out.append(Finding((h.name,), str(path), scope, "legacy", detail, fix, skill))
            else:
                out.append(Finding((h.name,), str(path), scope, "foreign", "not created by Cicadas; left in place", skill=skill))
    return out


def diagnose(targets: list[Target], legacy_for: list[hr.Harness], env: Mapping[str, str], cwd: Path, hashes: dict[str, str]) -> list[Finding]:
    """Read-only health report: one finding per skill and folder, plus shadowed and legacy findings."""
    out: list[Finding] = []
    main_state: str = ""
    for t in expand_skills(targets):
        state, detail = classify_install(t.path, hashes[t.skill], t.skill)
        project: bool = t.scope == "project"
        fix: str = ""
        if t.skill == SKILL_FOLDER:
            main_state = state
        elif state == "absent":
            if main_state not in ("current", "outdated"):
                continue  # Cicadas is not installed here, so its companion is not missing
            state, detail = "missing", "companion skill, installed beside the main one"
        if state in ("outdated", "missing"):
            fix = install_cmd(t.agents, project, "--update")
            if not hashes[t.skill]:
                fix += f" ({FROM_PACKAGE}; this copy does not include companion skills)"
        elif state == "foreign":
            fix = install_cmd(t.agents, project, force_flag(t.skill)) + " (replaces what is there)"
        out.append(Finding(t.agents, str(t.path), t.scope, state, detail, fix, t.skill))
        if project and state in ("current", "outdated"):
            out.extend(shadow_findings(t, env, hashes[t.skill]))
    out.extend(legacy_findings(legacy_for, env, cwd))
    return out


def uninstall_legacy(harnesses: list[hr.Harness], env: Mapping[str, str], cwd: Path, dry: bool) -> list[Result]:
    """Remove legacy locations Cicadas created; anything else is reported and left alone."""
    results: list[Result] = []
    for h in harnesses:
        for path, kind, skill in legacy_paths(h, env, cwd):
            scope = "project" if kind == "rule" else "user"
            if not (path.exists() or path.is_symlink()):
                continue
            if not legacy_owned(path, kind, skill):
                results.append(Result(h.name, str(path), "skipped", "not created by Cicadas; left in place", (h.name,), scope, h.status, skill))
            elif dry:
                results.append(Result(h.name, str(path), "would-be-removed", "legacy", (h.name,), scope, h.status, skill))
            else:
                try:
                    remove_path(path)
                except OSError as e:
                    results.append(Result(h.name, str(path), "failed", str(e), (h.name,), scope, h.status, skill))
                    continue
                results.append(Result(h.name, str(path), "removed", "legacy", (h.name,), scope, h.status, skill))
    return results


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="cicadas install-skill", description="Install the Cicadas skill into coding agents' skills folders.")
    ap.add_argument("--agent", help=f"comma-separated: {', '.join(hr.all_names())}; or all (vendor-confirmed agents) or detected (installed agents)")
    ap.add_argument("--link", action="store_true", help="symlink to the source instead of copying (for checkouts)")
    ap.add_argument("--update", action="store_true", help="replace an older Cicadas install")
    ap.add_argument(
        "--force",
        nargs="?",
        const=SKILL_FOLDER,
        metavar="SKILL",
        help=f"replace a {SKILL_FOLDER} folder Cicadas did not create; name a companion to replace its folder ({', '.join(COMPANION_SKILLS)})",
    )
    ap.add_argument("--project", action="store_true", help="install into the current project's skills folder instead of the user folder")
    ap.add_argument("--dest", type=Path, help="skills folder to use instead of the agent's default (one agent only)")
    ap.add_argument("--dry-run", action="store_true", help="report what would happen, write nothing")
    ap.add_argument("--uninstall", action="store_true", help="remove installs that Cicadas created")
    ap.add_argument("--legacy", action="store_true", help="with --uninstall: remove Cicadas-created installs at locations older versions used")
    ap.add_argument("--detect", action="store_true", help="list harnesses that appear installed on this machine (read-only)")
    ap.add_argument("--doctor", action="store_true", help="report whether installs are current, outdated, shadowed or legacy (read-only)")
    ap.add_argument("--strict", action="store_true", help="with --doctor: exit 2 when a problem is found")
    ap.add_argument("--json", action="store_true", help="print one JSON object on stdout")
    return ap


def forced_names(value: str | None) -> list[str]:
    """Skills named by --force; without a value it means the main skill."""
    names: list[str] = [n.strip() for n in (value or "").split(",") if n.strip()]
    known: list[str] = [s.name for s in shipped_skills()]
    unknown: list[str] = [n for n in names if n not in known]
    if unknown:
        raise UsageError(f"--force: unknown skill(s) {', '.join(unknown)}; expected {', '.join(known)}")
    return names


def check_modes(args: argparse.Namespace, agents: list[str]) -> None:
    """Reject flag combinations that make no sense, before anything is read or written."""
    modes: list[str] = [m for m, on in (("--detect", args.detect), ("--doctor", args.doctor), ("--uninstall", args.uninstall)) if on]
    if len(modes) > 1:
        raise UsageError(f"{' and '.join(modes)} cannot be combined")
    if args.detect and agents:
        raise UsageError("--detect cannot be combined with --agent")
    if args.strict and not args.doctor:
        raise UsageError("--strict only applies to --doctor")
    if args.legacy and not args.uninstall:
        raise UsageError("--legacy only applies to --uninstall")
    if args.legacy:
        ignored: list[str] = [
            f
            for f, on in (
                ("--project", args.project),
                ("--dest", args.dest),
                ("--link", args.link),
                ("--update", args.update),
                ("--force", args.force),
            )
            if on
        ]
        if ignored:
            raise UsageError(f"--uninstall --legacy does not use {', '.join(ignored)}")
    if not (args.detect or args.doctor) and not agents:
        raise UsageError("--agent is required (or use --detect / --doctor)")


def run_detect(env: Mapping[str, str]) -> tuple[int, dict[str, Any]]:
    hits = detect_harnesses(env)
    detected = [{"agent": n, "status": hr.find(n).status, "evidence": ev} for n, ev in hits]  # type: ignore[union-attr]
    notes = [] if hits else ["no supported or experimental harness detected; name one with --agent"]
    return 0, {"ok": True, "version": package_version(), "notes": notes, "detected": detected}


def run_doctor(args: argparse.Namespace, agents: list[str], env: Mapping[str, str], cwd: Path) -> tuple[int, dict[str, Any]]:
    notes: list[str] = []
    chosen: list[str] = agents or ["all"]
    targets, tnotes = resolve_targets(chosen, env, None, args.project, cwd)
    notes.extend(tnotes)
    legacy_for: list[hr.Harness] = list(hr.REGISTRY) if not agents else expand_agents(agents, env, [])[0]
    findings = diagnose(targets, legacy_for, env, cwd, source_hashes())
    problems: int = sum(1 for f in findings if f.is_problem)
    code: int = 2 if (args.strict and problems) else 0
    return code, {"ok": code == 0, "version": package_version(), "notes": notes, "problems": problems, "findings": [f.to_dict() for f in findings]}


def run(argv: list[str], env: Mapping[str, str] | None = None, cwd: Path | None = None) -> tuple[int, dict[str, Any]]:
    args = build_parser().parse_args(argv)
    agents: list[str] = [a.strip() for a in (args.agent or "").split(",") if a.strip()]
    env_: Mapping[str, str] = env if env is not None else os.environ
    cwd_: Path = cwd or Path.cwd()
    try:
        check_modes(args, agents)
        forced: list[str] = forced_names(args.force)
        if args.detect:
            return run_detect(env_)
        if args.doctor:
            return run_doctor(args, agents, env_, cwd_)
        if args.uninstall and args.legacy:
            notes: list[str] = []
            harnesses, _ = expand_agents(agents, env_, notes)
            legacy_results = uninstall_legacy(harnesses, env_, cwd_, args.dry_run)
            if not legacy_results:
                notes.append("no legacy locations found")
            code: int = 1 if any(r.action == "failed" for r in legacy_results) else 0
            return code, {"ok": code == 0, "version": package_version(), "notes": notes, "results": [r.to_dict() for r in legacy_results]}
        targets, notes = resolve_targets(agents, env_, args.dest, args.project, cwd_)
    except UsageError as e:
        return 1, {"ok": False, "error": str(e), "results": []}
    hashes: dict[str, str] = {} if args.uninstall else source_hashes()
    absent: list[str] = [name for name, src_hash in hashes.items() if not src_hash]
    if absent:
        notes.append(f"this copy of Cicadas does not include {', '.join(absent)}; to install it, {FROM_PACKAGE}")
    results: list[Result] = []
    code = 0
    for t in expand_skills(targets):
        if t.skill in absent:
            continue
        try:
            if args.uninstall:
                results.append(uninstall(t, args.dry_run))
            else:
                results.append(install_dir(t, args.link, args.update, forced, args.dry_run, hashes[t.skill]))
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
        for d in out.get("detected", []):
            print(f"[OK]  {d['agent']}: detected ({d['evidence']}){' [experimental]' if d['status'] == hr.EXPERIMENTAL else ''}")
        for f in out.get("findings", []):
            tag = "WARN" if f["state"] in PROBLEM_STATES else "OK"
            print(
                f"[{tag}]  {','.join(f['agents'])}: {f['state']} {f['path']}"
                + (f" ({f['detail']})" if f["detail"] else "")
                + (f"\n        fix: {f['fix']}" if f["fix"] else "")
            )
        for r in out.get("results", []):
            print(
                f"[{'ERR' if r['action'] == 'failed' else 'OK'}]  {','.join(r['agents'])}: {r['action']} {r['path']}"
                + (f" ({r['reason']})" if r["reason"] else "")
            )
    return code


if __name__ == "__main__":
    raise SystemExit(main())
