# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

"""Safely remove linked worktrees (and merged local branches) once work is complete.

Dry-run by default; pass --yes to act. Never uses `git branch -D` or `git worktree remove --force`.
"""

import argparse
import re
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from build_record import log_worktree
from utils import (
    active_dir_name_for_branch,
    default_ref,
    emit,
    get_default_branch,
    get_project_root,
    get_registry_dir,
    load_config,
    load_json,
    save_json,
)
from worktrees import has_landed, list_worktrees

# Files Cicadas or the OS generate inside a worktree; they never count as "uncommitted work".
AUTO_GENERATED = {"context.md", ".DS_Store"}
DEFAULT_STALE_DAYS: int = 14
IGNORED_SHOWN: int = 10
ARCHIVE_NAME = re.compile(r"^(\d{8}-\d{6})-(.+)$")


def _git(root: Path, *args: str) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)
    except OSError as e:  # e.g. a worktree directory that cannot be entered
        return subprocess.CompletedProcess(["git", *args], 1, "", str(e))


def _ref_exists(root: Path, ref: str) -> bool:
    return _git(root, "rev-parse", "--verify", "--quiet", ref).returncode == 0


def is_merged(root: Path, branch: str, target: str) -> bool:
    """True if branch's tip is an ancestor of target. A branch with no work yet counts; see `has_landed`."""
    if not (_ref_exists(root, branch) and _ref_exists(root, target)):
        return False
    return _git(root, "merge-base", "--is-ancestor", branch, target).returncode == 0


def unpushed_count(root: Path, branch: str) -> int:
    """Commits on branch not on its upstream (0 when there is no upstream)."""
    res = _git(root, "rev-list", "--count", f"{branch}@{{upstream}}..{branch}")
    return int(res.stdout.strip() or 0) if res.returncode == 0 else 0


def dirty_files(worktree: Path) -> list[str]:
    """Uncommitted paths in the worktree, ignoring known auto-generated files."""
    res = _git(worktree, "status", "--porcelain")
    out: list[str] = []
    for line in res.stdout.splitlines():
        path = line[3:].split(" -> ")[-1].strip('"')
        if Path(path).name not in AUTO_GENERATED:
            out.append(line)
    return out


def generated_files(worktree: Path) -> list[Path]:
    """Untracked auto-generated files (context.md, .DS_Store) in the worktree."""
    res = _git(worktree, "status", "--porcelain", "--untracked-files=all")
    return [worktree / line[3:] for line in res.stdout.splitlines()
            if line.startswith("??") and Path(line[3:]).name in AUTO_GENERATED]


def ignored_files(worktree: Path) -> list[str]:
    """Ignored paths that removing the worktree would delete; an ignored folder is one entry."""
    res = _git(worktree, "status", "--porcelain", "--ignored", "--untracked-files=normal")
    return [line[3:] for line in res.stdout.splitlines() if line.startswith("!!") and Path(line[3:]).name not in AUTO_GENERATED]


def target_for(root: Path, branch: str, initiative: str | None, merge_ref: str | None) -> str | None:
    """Ref a branch must be merged into: its initiative branch (if it still exists), else the default's."""
    if initiative and not branch.startswith("initiative/") and _ref_exists(root, f"initiative/{initiative}"):
        return f"initiative/{initiative}"
    return merge_ref


def _registry_owner(registry: dict[str, Any], branch: str, path: str) -> dict[str, Any] | None:
    """Owner of a worktree made before owner records: the registry entry that lists its path."""
    if branch.startswith("initiative/"):
        name = branch.removeprefix("initiative/")
        entry = registry.get("initiatives", {}).get(name)
    else:
        entry = registry.get("branches", {}).get(branch)
        name = (entry or {}).get("initiative")
    listed = (entry or {}).get("worktree_path")
    if not listed or Path(listed).resolve() != Path(path).resolve():
        return None
    return {"initiative": name, "branch": branch, "created_at": entry.get("created_at")}


def _initiative_of(registry: dict[str, Any], branch: str, owner: dict[str, Any] | None) -> str | None:
    return registry.get("branches", {}).get(branch, {}).get("initiative") or (owner or {}).get("initiative")


@dataclass
class WorktreeInfo:
    """One linked worktree, as `status` and `cleanup-worktree` report it."""

    path: str
    branch: str | None
    owner: str | None = None
    missing: bool = False
    dirty: str = "unknown"  # clean | dirty | unknown
    merged: str = "merge unknown"  # merged | not merged | no commits yet | merge unknown
    age_days: int | None = None
    commit_days: int | None = None
    reasons: list[str] = field(default_factory=list)
    blockers: list[str] = field(default_factory=list)

    @property
    def removable(self) -> bool:
        return not self.blockers and (self.merged == "merged" or self.missing)

    def row(self) -> str:
        head = f"{self.branch or '(detached)'}  →  {self.path}  owner: {self.owner or 'none'}"
        if self.missing:
            return f"{head}  [MISSING]"
        ages = [f"age {self.age_days}d"] if self.age_days is not None else []
        ages += [f"last commit {self.commit_days}d"] if self.commit_days is not None else []
        return f"{head}  [{self.merged}] [{self.dirty}]  {', '.join(ages)}".rstrip()

    def stale_line(self) -> str:
        verdict = "removable" if self.removable else f"blocked: {'; '.join(self.blockers) or self.merged}"
        if self.missing and self.removable:
            verdict += " (git worktree prune)"
        return f"[STALE] {', '.join(self.reasons)}: {self.path} ({self.branch or 'detached'}, owner: {self.owner or 'none'}) {verdict}"


def stale_days_setting(config: dict[str, Any]) -> tuple[int, str | None]:
    """`worktree_stale_days` from config.json, and a warning when the value is not a whole number of 1 or more."""
    value = config.get("worktree_stale_days", DEFAULT_STALE_DAYS)
    if type(value) is int and value >= 1:
        return value, None
    return DEFAULT_STALE_DAYS, f"worktree_stale_days must be a whole number of 1 or more, not {value!r}; using {DEFAULT_STALE_DAYS}."


def _parse_time(text: str | None) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(text or "")
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def _archived(root: Path, name: str, since: datetime, refs: list[str | None]) -> bool:
    """True if an archive folder for `name`, no older than `since`, is here or on one of the refs."""
    folder = root / ".cicadas" / "archive"
    entries = [p.name for p in folder.iterdir()] if folder.is_dir() else []
    for ref in filter(None, refs):
        res = _git(root, "ls-tree", "--name-only", ref, "--", ".cicadas/archive/")
        entries += [Path(line).name for line in res.stdout.splitlines()]
    for entry in entries:
        match = ARCHIVE_NAME.match(entry)
        if match and match.group(2) == name:
            when = datetime.strptime(match.group(1), "%Y%m%d-%H%M%S").replace(tzinfo=UTC)
            if when >= since.replace(microsecond=0):
                return True
    return False


def _describe(root: Path, registry: dict[str, Any], wt: dict[str, Any], default_branch: str, merge_ref: str | None, stale_days: int) -> WorktreeInfo:
    path: str = wt["path"]
    branch: str | None = wt.get("branch")
    owner = wt.get("owner") or (_registry_owner(registry, branch, path) if branch else None)
    info = WorktreeInfo(path=path, branch=branch, missing="prunable" in wt or not Path(path).exists())
    if owner:
        info.owner = owner.get("initiative") or owner["branch"]
    if not info.missing:
        res = _git(Path(path), "status", "--porcelain")
        if res.returncode == 0:
            info.dirty = "dirty" if dirty_files(Path(path)) else "clean"

    now = datetime.now(UTC)
    created = _parse_time((owner or {}).get("created_at"))
    log = _git(root, "log", "-1", "--format=%ct", branch, "--") if branch else None
    if log is None and not info.missing:
        log = _git(Path(path), "log", "-1", "--format=%ct")
    committed = datetime.fromtimestamp(int(log.stdout.strip()), UTC) if log and log.returncode == 0 and log.stdout.strip() else None
    info.age_days = (now - created).days if created else None
    info.commit_days = (now - committed).days if committed else None

    initiative = _initiative_of(registry, branch, owner) if branch else (owner or {}).get("initiative")
    target = target_for(root, branch, initiative, merge_ref) if branch else None
    if branch and target and _ref_exists(root, target) and _ref_exists(root, branch):
        if has_landed(root, branch, target):
            info.merged = "merged"
        else:
            info.merged = "no commits yet" if is_merged(root, branch, target) else "not merged"

    if branch == default_branch:
        return info

    init_branch = f"initiative/{initiative}" if initiative else None
    if info.missing:
        info.reasons.append("missing")
    else:
        if info.merged == "merged":
            info.reasons.append("merged")
        elif owner and init_branch and branch != init_branch and merge_ref and has_landed(root, init_branch, merge_ref):
            info.reasons.append("initiative merged")
        if owner and created:
            name = initiative or active_dir_name_for_branch(owner["branch"])
            if _archived(root, name, created, [merge_ref, init_branch if init_branch and _ref_exists(root, init_branch) else None]):
                info.reasons.append("archived")
        if owner:
            latest = max(filter(None, (created, committed)), default=None)
            if latest and now - latest > timedelta(days=stale_days):
                info.reasons.append(f"inactive {(now - latest).days}d")

    if info.missing:
        if "locked" in wt:
            info.blockers.append("worktree is locked")
    elif not branch:
        info.blockers.append("detached HEAD")
    else:
        info.blockers += plan_branch(root, registry, branch, default_branch)["problems"]
        if not info.blockers and info.merged != "merged":
            info.blockers.append(info.merged)
    return info


def worktree_report(root: Path, registry: dict[str, Any], default_branch: str, merge_ref: str | None, stale_days: int) -> list[WorktreeInfo]:
    """Every linked worktree with its owner, state, reasons to be stale and what blocks removal."""
    return [_describe(root, registry, wt, default_branch, merge_ref, stale_days) for wt in list_worktrees(root)[1:]]


def plan_branch(root: Path, registry: dict, branch: str, default_branch: str, target: str | None = None) -> dict:
    """Decide what cleaning up `branch` would do. Returns a dict with 'problems' (blockers)."""
    worktrees = list_worktrees(root)
    owner = next((wt.get("owner") for wt in worktrees if wt.get("branch") == branch and wt.get("owner")), None)
    merge_ref = default_ref(root)
    target = target or target_for(root, branch, _initiative_of(registry, branch, owner), merge_ref)
    plan: dict = {"branch": branch, "target": target or default_branch, "worktree": None, "problems": []}
    main_path = worktrees[0]["path"] if worktrees else str(root)
    for wt in worktrees:
        if wt.get("branch") == branch:
            if wt["path"] == main_path:
                plan["problems"].append(f"{branch} is checked out in the main worktree; switch branches first")
            else:
                plan["worktree"] = wt
    if branch == default_branch:
        plan["problems"].append("refusing to clean up the default branch")
    if not _ref_exists(root, branch):
        plan["problems"].append(f"branch {branch} does not exist")
        return plan
    if target is None:
        plan["problems"].append(f"merge state unknown: no ref for {default_branch}")
    elif not is_merged(root, branch, target):
        plan["problems"].append(f"{branch} is not merged into {target}")
    n = unpushed_count(root, branch)
    if n:
        plan["problems"].append(f"{branch} has {n} unpushed commit(s)")
    wt = plan["worktree"]
    if wt and "prunable" not in wt and Path(wt["path"]).exists():
        if Path(wt["path"]).resolve() == root.resolve():
            plan["problems"].append(f"{wt['path']} is the current worktree; run this from another checkout")
        if _git(Path(wt["path"]), "status", "--porcelain").returncode != 0:
            plan["problems"].append(f"git cannot read worktree {wt['path']}")
        dirty = dirty_files(Path(wt["path"]))
        if dirty:
            plan["problems"].append(f"worktree {wt['path']} has uncommitted changes ({len(dirty)} file(s), e.g. {dirty[0].strip()})")
        if "locked" in wt:
            plan["problems"].append(f"worktree {wt['path']} is locked")
    return plan


def cleanup_branches(branches: list[str], yes: bool = False, keep_branch: bool = False, target: str | None = None) -> bool:
    """Plan (and with yes, execute) cleanup for each branch. Returns True if nothing was blocked."""
    root = get_project_root()
    registry_path = get_registry_dir() / "registry.json"
    registry: dict = load_json(registry_path)
    default_branch = get_default_branch()
    ok = True
    changed = False
    for branch in branches:
        plan = plan_branch(root, registry, branch, default_branch, target)
        wt = plan["worktree"]
        if plan["problems"]:
            ok = False
            for p in plan["problems"]:
                print(f"[SKIP] {branch}: {p}")
            continue
        if not yes:
            if wt:
                print(f"[DRY]  would remove worktree {wt['path']} ({branch} merged into {plan['target']})")
                ignored = ignored_files(Path(wt["path"])) if Path(wt["path"]).exists() else []
                if ignored:
                    more = f", +{len(ignored) - IGNORED_SHOWN} more" if len(ignored) > IGNORED_SHOWN else ""
                    print(f"[NOTE] ignored files would be deleted too: {', '.join(ignored[:IGNORED_SHOWN])}{more}")
            if not keep_branch:
                print(f"[DRY]  would delete local branch {branch} (git branch -d)")
            continue
        if wt:
            for f in generated_files(Path(wt["path"])):
                f.unlink()  # untracked auto-generated files would otherwise block `git worktree remove`
            res = _git(root, "worktree", "remove", wt["path"])  # no --force: git itself refuses if dirty
            if res.returncode == 0:
                log_worktree(root, "removed", Path(wt["path"]), wt.get("branch"))
            if res.returncode != 0:
                ok = False
                print(f"[SKIP] {branch}: git worktree remove failed: {res.stderr.strip()}")
                continue
            print(f"[OK]   removed worktree {wt['path']}")
            emit(_initiative_of(registry, branch, wt.get("owner")) or branch, "worktree.removed", {"branch": branch, "worktree_path": wt["path"]})
        if not keep_branch:
            res = _git(root, "branch", "-d", branch)
            if res.returncode != 0:
                ok = False
                target_ref: str = plan["target"]
                step = f"update your local {target_ref.removeprefix('origin/')}" if target_ref.startswith("origin/") else f"check out {target_ref}"
                done = "worktree removed, " if wt else ""
                print(f"[WARN] {branch}: {done}branch kept; {step}, then run git branch -d {branch}")
                print(f"       git said: {res.stderr.strip()}")
            else:
                print(f"[OK]   deleted local branch {branch}")
        for section in ("branches", "initiatives"):
            key = branch.removeprefix("initiative/") if section == "initiatives" else branch
            entry = registry.get(section, {}).get(key)
            if entry and "worktree_path" in entry and (not wt or entry["worktree_path"] == wt["path"] or not Path(entry["worktree_path"]).exists()):
                entry.pop("worktree_path")
                changed = True
    if yes:
        _git(root, "worktree", "prune")
        if changed:
            save_json(registry_path, registry)
    return ok


def prune_orphans(root: Path, yes: bool) -> None:
    """Report (dry-run) or prune worktree entries whose directories are gone."""
    res = _git(root, "worktree", "prune", "-v", *([] if yes else ["--dry-run"]))
    for line in (res.stdout + res.stderr).splitlines():
        print(f"{'[OK]  ' if yes else '[DRY] '} {line.strip()}")


def initiative_branches(registry: dict, name: str, root: Path) -> list[str]:
    """Feature branches of an initiative (registry and owner records) first, then the initiative branch itself."""
    init_branch = f"initiative/{name}"
    feats = [b for b, info in registry.get("branches", {}).items() if info.get("initiative") == name]
    for wt in list_worktrees(root)[1:]:
        branch = wt.get("branch")
        if branch and branch != init_branch and branch not in feats and wt.get("owner", {}).get("initiative") == name:
            feats.append(branch)
    return feats + ([init_branch] if _ref_exists(root, init_branch) else [])


def main() -> None:
    parser = argparse.ArgumentParser(description="Safely remove worktrees and merged local branches (dry-run by default)")
    parser.add_argument("branches", nargs="*", help="Branch(es) to clean up, e.g. feat/foo")
    parser.add_argument("--initiative", help="Clean up all features of this initiative, then the initiative branch")
    parser.add_argument("--target", help="Override merge target (default: initiative branch for features, default branch otherwise)")
    parser.add_argument("--keep-branch", action="store_true", help="Remove the worktree but keep the local branch")
    parser.add_argument("--yes", action="store_true", help="Perform the cleanup (otherwise only print the plan)")
    args = parser.parse_args()

    root = get_project_root()
    registry: dict = load_json(get_registry_dir() / "registry.json")
    branches: list[str] = list(args.branches)
    if args.initiative:
        branches += initiative_branches(registry, args.initiative, root)
    ok = True
    if branches:
        ok = cleanup_branches(branches, yes=args.yes, keep_branch=args.keep_branch, target=args.target)
    else:
        days, warning = stale_days_setting(load_config())
        if warning:
            print(f"[WARN] {warning}")
        stale = [w for w in worktree_report(root, registry, get_default_branch(), default_ref(root), days) if w.reasons]
        for info in stale:
            print(info.stale_line())
        prune_orphans(root, args.yes)
        if any(w.removable and not w.missing for w in stale):
            print("Re-run with the branch names to clean them up, e.g. cleanup-worktree <branch> [--yes]")
    if not args.yes:
        print("Dry run only. Re-run with --yes to perform it. Remote branches are never touched; delete them yourself with 'git push origin --delete <branch>'.")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
