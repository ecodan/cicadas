# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

"""Linked worktrees: listing, owner records and whether a branch's work has landed.

An owner record is `cicadas-owner.json` in the worktree's own directory inside the shared git directory
(`<common git dir>/worktrees/<id>/`). Git deletes it with the worktree and never shows it in `git status`.
"""

import json
import os
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

OWNER_FILE: str = "cicadas-owner.json"
# Reflog actions that always add work of the branch's own.
_COMMIT_ACTIONS: tuple[str, ...] = ("commit", "cherry-pick", "revert", "am")


def _git(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)


def common_git_dir(root: Path) -> Path | None:
    """The git directory shared by all worktrees of the repository at root, or None without git."""
    res = _git(root, "rev-parse", "--git-common-dir")
    if res.returncode != 0:
        return None
    return (root / res.stdout.strip()).resolve()


def _pointed_path(pointer: Path, prefix: str = "") -> Path | None:
    """The path written in a git pointer file (`.git` or `gitdir`), relative ones resolved from its folder."""
    try:
        text = pointer.read_text().strip()
    except (OSError, UnicodeDecodeError):
        return None
    if not text.startswith(prefix):
        return None
    return Path(os.path.normpath(pointer.parent / text.removeprefix(prefix).strip()))


def _admin_dirs(common: Path) -> dict[Path, Path]:
    """Map each linked worktree path to its directory under `<common>/worktrees/`."""
    result: dict[Path, Path] = {}
    for admin in sorted((common / "worktrees").glob("*")):
        dot_git = _pointed_path(admin / "gitdir")
        if dot_git is not None:
            result[dot_git.parent.resolve()] = admin
    return result


def _branch_of(root: Path, git_dir: Path) -> str | None:
    res = _git(root, f"--git-dir={git_dir}", "symbolic-ref", "-q", "HEAD")
    return res.stdout.strip().removeprefix("refs/heads/") if res.returncode == 0 else None


def _parse_porcelain(text: str) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    cur: dict[str, Any] = {}
    for line in text.splitlines() + [""]:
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


def _list_from_admin_dirs(root: Path, common: Path) -> list[dict[str, Any]]:
    """`git worktree list` needs git 2.7; older versions are read from the shared git directory."""
    main: dict[str, Any] = {"path": str(common.parent if common.name == ".git" else common)}
    branch = _branch_of(root, common)
    main.update({"branch": branch} if branch else {"detached": True})
    entries: list[dict[str, Any]] = [main]
    for path, admin in _admin_dirs(common).items():
        entry: dict[str, Any] = {"path": str(path)}
        branch = _branch_of(root, admin)
        entry.update({"branch": branch} if branch else {"detached": True})
        if (admin / "locked").exists():
            entry["locked"] = True
        if not path.exists():
            entry["prunable"] = True
        entries.append(entry)
    return entries


def _read_record(path: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and isinstance(data.get("branch"), str) else None


def list_worktrees(root: Path) -> list[dict[str, Any]]:
    """All worktrees of the repository, main worktree first. Linked ones carry `owner` when recorded."""
    common = common_git_dir(root)
    if common is None:
        return []
    res = _git(root, "worktree", "list", "--porcelain")
    entries = _parse_porcelain(res.stdout) if res.returncode == 0 else _list_from_admin_dirs(root, common)
    admins = _admin_dirs(common)
    for entry in entries[1:]:
        admin = admins.get(Path(entry["path"]).resolve())
        owner = _read_record(admin / OWNER_FILE) if admin else None
        if owner:
            entry["owner"] = owner
    return entries


def _admin_dir_of(worktree: Path) -> Path | None:
    """The admin directory of a linked worktree; None for the main worktree or a non-worktree."""
    dot_git = worktree / ".git"
    if not dot_git.is_file():
        return None
    return _pointed_path(dot_git, "gitdir:")


def write_owner(worktree: Path, branch: str, initiative: str | None, run_ready: bool | None = None) -> bool:
    """Record who a linked worktree belongs to. `run_ready` is written only for headless workspaces."""
    admin = _admin_dir_of(worktree)
    if admin is None:
        return False
    previous = _read_record(admin / OWNER_FILE) or {}
    record: dict[str, Any] = {
        "schema_version": 1,
        "initiative": initiative,
        "branch": branch,
        "created_at": previous.get("created_at") or datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    if run_ready is not None:
        record["run_ready"] = run_ready
    tmp = admin / f"{OWNER_FILE}.tmp"
    try:
        tmp.write_text(json.dumps(record))
        os.replace(tmp, admin / OWNER_FILE)
    except OSError:
        return False
    return True


def read_owner(worktree: Path) -> dict[str, Any] | None:
    """The owner record of a linked worktree, or None when there is none or it cannot be read."""
    admin = _admin_dir_of(worktree)
    return _read_record(admin / OWNER_FILE) if admin else None


def _sha(root: Path, ref: str) -> str | None:
    res = _git(root, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
    return res.stdout.strip() if res.returncode == 0 else None


def _plain_name(ref: str) -> str:
    for prefix in ("refs/heads/", "refs/remotes/", "origin/"):
        ref = ref.removeprefix(prefix)
    return ref


def _sync_names(root: Path, target: str) -> set[str]:
    """Branch names whose commits are not this branch's own work: the target and the default branch."""
    names = {_plain_name(target), "main", "master"}
    res = _git(root, "symbolic-ref", "-q", "refs/remotes/origin/HEAD")
    if res.returncode == 0:
        names.add(res.stdout.strip().removeprefix("refs/remotes/origin/"))
    return names


def _is_work(subject: str, names: set[str], upstream: str | None) -> bool:
    """Whether a reflog entry moved the branch because of work, not because it caught up with the target."""
    action, _, detail = subject.partition(":")
    words = [w for w in action.split() if not w.startswith("(")]  # drops `(finish)` and the like
    if not words:
        return True
    verb, args = words[0], [w for w in words[1:] if not w.startswith("-")]
    if verb in _COMMIT_ACTIONS:
        return True
    if verb in ("rebase", "branch", "Branch"):
        return False
    if verb == "merge":
        return not args or any(_plain_name(a) not in names for a in args)
    if verb == "pull":
        # `pull origin master` names its source; a bare `pull` takes the branch's upstream.
        source = args[-1] if len(args) > 1 else upstream
        return source is None or _plain_name(source) not in names
    if verb == "reset":
        return _plain_name(detail.strip().removeprefix("moving to ")) not in names
    return True


def has_landed(root: Path, branch: str, target: str) -> bool:
    """True if branch's work is contained in target.

    A branch that has no work of its own yet (its tip is still where it was created, or it has only caught
    up with the target) has not landed. Without the creation entry in the reflog, containment decides, and
    a tip equal to the target's does not count.
    """
    tip, goal = _sha(root, branch), _sha(root, target)
    if tip is None or goal is None:
        return False
    if _git(root, "merge-base", "--is-ancestor", tip, goal).returncode != 0:
        return False
    res = _git(root, "log", "-g", "--format=%H%x09%gs", f"refs/heads/{branch}", "--")
    log = [line.partition("\t") for line in res.stdout.splitlines()] if res.returncode == 0 else []
    if not log or not log[-1][2].startswith("branch: Created from"):
        return tip != goal
    if tip == log[-1][0]:
        return False
    up = _git(root, "rev-parse", "--abbrev-ref", f"{branch}@{{upstream}}")
    upstream = up.stdout.strip() if up.returncode == 0 else None
    names = _sync_names(root, target)
    return any(_is_work(subject, names, upstream) for _, _, subject in log[:-1])
