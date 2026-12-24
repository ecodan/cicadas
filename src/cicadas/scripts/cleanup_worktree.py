# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

"""Safely remove linked worktrees (and merged local branches) once work is complete.

Dry-run by default; pass --yes to act. Never uses `git branch -D` or `git worktree remove --force`.
"""

import argparse
import subprocess
import sys
from pathlib import Path

from utils import (
    emit,
    get_default_branch,
    get_project_root,
    get_registry_dir,
    load_json,
    save_json,
)

# Files Cicadas or the OS generate inside a worktree; they never count as "uncommitted work".
AUTO_GENERATED = {"context.md", ".DS_Store"}


def _git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)


def list_worktrees(root: Path) -> list[dict]:
    """Parse `git worktree list --porcelain`. The first entry is the main worktree."""
    res = _git(root, "worktree", "list", "--porcelain")
    entries: list[dict] = []
    cur: dict = {}
    for line in res.stdout.splitlines() + [""]:
        if not line:
            if cur:
                entries.append(cur)
                cur = {}
            continue
        key, _, val = line.partition(" ")
        if key == "worktree":
            cur["path"] = val
        elif key == "branch":
            cur["branch"] = val.removeprefix("refs/heads/")
        elif key in ("prunable", "locked"):
            cur[key] = val or True
        elif key in ("bare", "detached"):
            cur[key] = True
    return entries


def _ref_exists(root: Path, ref: str) -> bool:
    return _git(root, "rev-parse", "--verify", "--quiet", ref).returncode == 0


def is_merged(root: Path, branch: str, target: str, require_diverged: bool = False) -> bool:
    """True if branch's tip is an ancestor of target. With require_diverged, a branch whose tip
    equals the target's (fresh, no work yet) is not reported as merged (used for stale flagging)."""
    if not (_ref_exists(root, branch) and _ref_exists(root, target)):
        return False
    if require_diverged and _git(root, "rev-parse", branch).stdout == _git(root, "rev-parse", target).stdout:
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


def target_for(registry: dict, branch: str, root: Path, default_branch: str) -> str:
    """Branch a feature must be merged into: its initiative branch (if it still exists), else default."""
    initiative = registry.get("branches", {}).get(branch, {}).get("initiative")
    if initiative and _ref_exists(root, f"initiative/{initiative}"):
        return f"initiative/{initiative}"
    return default_branch


def find_stale(root: Path, registry: dict, default_branch: str) -> list[tuple[str, str, str]]:
    """Return (kind, path, detail) for stale linked worktrees. kind is 'prunable' or 'merged'."""
    stale: list[tuple[str, str, str]] = []
    for wt in list_worktrees(root)[1:]:
        path = wt["path"]
        if "prunable" in wt or not Path(path).exists():
            stale.append(("prunable", path, "directory missing; git worktree prune"))
            continue
        branch = wt.get("branch")
        if not branch:
            continue
        target = target_for(registry, branch, root, default_branch)
        if is_merged(root, branch, target, require_diverged=True):
            stale.append(("merged", path, f"{branch} is merged into {target}"))
    return stale


def plan_branch(root: Path, registry: dict, branch: str, default_branch: str, target: str | None = None) -> dict:
    """Decide what cleaning up `branch` would do. Returns a dict with 'problems' (blockers)."""
    target = target or (default_branch if branch.startswith("initiative/") else target_for(registry, branch, root, default_branch))
    plan: dict = {"branch": branch, "target": target, "worktree": None, "problems": []}
    worktrees = list_worktrees(root)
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
    if not is_merged(root, branch, target):
        plan["problems"].append(f"{branch} is not merged into {target}")
    n = unpushed_count(root, branch)
    if n:
        plan["problems"].append(f"{branch} has {n} unpushed commit(s)")
    wt = plan["worktree"]
    if wt and "prunable" not in wt and Path(wt["path"]).exists():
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
            if not keep_branch:
                print(f"[DRY]  would delete local branch {branch} (git branch -d)")
            continue
        if wt:
            for f in generated_files(Path(wt["path"])):
                f.unlink()  # untracked auto-generated files would otherwise block `git worktree remove`
            res = _git(root, "worktree", "remove", wt["path"])  # no --force: git itself refuses if dirty
            if res.returncode != 0:
                ok = False
                print(f"[SKIP] {branch}: git worktree remove failed: {res.stderr.strip()}")
                continue
            print(f"[OK]   removed worktree {wt['path']}")
            emit(registry.get("branches", {}).get(branch, {}).get("initiative") or branch, "worktree.removed", {"branch": branch, "worktree_path": wt["path"]})
        if not keep_branch:
            res = _git(root, "branch", "-d", branch)
            if res.returncode != 0:
                ok = False
                print(f"[WARN] {branch}: not deleted: {res.stderr.strip()}")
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
    """Feature branches of an initiative first, then the initiative branch itself."""
    feats = [b for b, info in registry.get("branches", {}).items() if info.get("initiative") == name]
    init_branch = f"initiative/{name}"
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
        stale = find_stale(root, registry, get_default_branch())
        for kind, path, detail in stale:
            print(f"[STALE] {kind}: {path} ({detail})")
        merged = [s for s in stale if s[0] == "merged"]
        prune_orphans(root, args.yes)
        if merged:
            print("Re-run with the branch names to clean them up, e.g. cleanup-worktree <branch> [--yes]")
    if not args.yes:
        print("Dry run only. Re-run with --yes to perform it. Remote branches are never touched; delete them yourself with 'git push origin --delete <branch>'.")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
