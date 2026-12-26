# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""The linked worktree a commit-enabled headless run works in (its "workspace").

`headless.main` changes into it around each command, so the driver, the step commits and kickoff run there
unchanged and the checkout the command was run from keeps its branch, index and files.
"""

from __future__ import annotations

import argparse
import contextlib
import fcntl
import json
import os
import shutil
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import headless_common as hcm
import run_state as rs
from cleanup_worktree import dirty_files
from headless_common import HeadlessError, caller_root, resolve_source
from headless_config import load_presets, spec_folder
from utils import create_worktree, default_ref, get_default_branch, get_project_root, worktree_path
from worktrees import common_git_dir, has_landed, list_worktrees, read_owner, write_owner

# Commands that write run state, and so move an older run out of the calling checkout first.
WRITING_COMMANDS: frozenset[str] = frozenset({"check", "scope", "decide", "escalate", "approve", "resume"})
SOURCE_DIR: str = "source"  # inside the run folder: inputs copied from outside the draft folder


def branch_name(name: str) -> str:
    return f"initiative/{name}"


def _run_git(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)


def _git(root: Path, *args: str) -> str:
    res = _run_git(root, *args)
    if res.returncode != 0:
        raise HeadlessError("git_failed", f"git {' '.join(args)} failed: {res.stderr.strip()}", "fix the repository state and rerun")
    return res.stdout.strip()


def current_branch(root: Path) -> str | None:
    res = _run_git(root, "symbolic-ref", "-q", "HEAD")
    return res.stdout.strip().removeprefix("refs/heads/") if res.returncode == 0 else None


def uses_git(root: Path) -> bool:
    """The same test the step commits use: without `.git` at the project root nothing is committed."""
    return (root / ".git").exists()


def _workspace_entry(root: Path, name: str) -> dict[str, Any] | None:
    """The worktree an owner record names for this initiative, ready or not."""
    for wt in list_worktrees(root)[1:]:
        if wt.get("owner", {}).get("branch") == branch_name(name):
            return wt
    return None


def find(name: str) -> Path | None:
    """The finished workspace of this run, if there is one."""
    root: Path = caller_root()
    if not uses_git(root):
        return None
    wt = _workspace_entry(root, name)
    if wt and wt["owner"].get("run_ready") is True and Path(wt["path"]).is_dir():
        return Path(wt["path"])
    return None


def _run_data(root: Path, name: str) -> dict[str, Any]:
    for sub in ("active", "drafts"):
        path: Path = root / ".cicadas" / sub / name / "run.json"
        if path.exists():
            try:
                data: Any = json.loads(path.read_text())
            except (OSError, ValueError):
                return {}
            return data if isinstance(data, dict) else {}
    return {}


def _require_branch(workspace: Path, name: str) -> None:
    """An unfinished run commits to the branch that is checked out, so it must be the initiative's."""
    if current_branch(workspace) != branch_name(name) and _run_data(workspace, name).get("phase") != "kicked_off":
        branch: str = branch_name(name)
        raise HeadlessError("wrong_branch", f"the workspace {workspace} is not on {branch}", f"check out {branch} in {workspace}")


def _enter(workspace: Path) -> None:
    hcm.set_workspace(workspace)
    os.chdir(workspace)


def settled() -> bool:
    """True once the command is running where the run lives."""
    return hcm.workspace() is not None


def open_workspace(name: str) -> None:
    """Create (or finish) the workspace and run the rest of the command in it."""
    _enter(create(name))


def _needs_adoption(name: str, args: argparse.Namespace) -> bool:
    """An unfinished commit-enabled run that exists only in the calling checkout, about to be written to."""
    if args.sub not in WRITING_COMMANDS or getattr(args, "evaluate_only", False) or not uses_git(caller_root()):
        return False
    data: dict[str, Any] = _run_data(caller_root(), name)
    return bool(data) and data.get("commit") is not False and data.get("phase") not in rs.TERMINAL


@contextlib.contextmanager
def entered(args: argparse.Namespace) -> Iterator[None]:
    """Run a headless command where its run lives, and restore the directory afterwards."""
    cwd: str = os.getcwd()
    hcm.set_caller(get_project_root(), Path(cwd))
    try:
        name: str | None = getattr(args, "name", None)
        if name and uses_git(caller_root()):
            if current_branch(caller_root()) == branch_name(name):
                if (read_owner(caller_root()) or {}).get("run_ready") is True:
                    hcm.set_workspace(caller_root())
            elif found := find(name):
                _require_branch(found, name)
                _enter(found)
            elif _needs_adoption(name, args):
                open_workspace(name)
        yield
    finally:
        os.chdir(cwd)
        hcm.reset()


def _base(root: Path) -> str:
    """The ref a new workspace starts from (the merged state of the default branch)."""
    ref: str | None = default_ref(root)
    default: str = get_default_branch(root)
    if ref is not None:
        local_exists: bool = _run_git(root, "rev-parse", "--verify", "--quiet", f"refs/heads/{default}").returncode == 0
        if ref != default and local_exists and _run_git(root, "merge-base", "--is-ancestor", default, ref).returncode != 0:
            print(f"[WARN] {default} and {ref} have diverged; using {ref}.", file=sys.stderr)
        return ref
    if _run_git(root, "rev-parse", "--verify", "--quiet", "HEAD").returncode != 0:
        raise HeadlessError("no_base", "the repository has no commits", "make a first commit, or configure commit=false")
    if "origin" in _git(root, "remote").split():
        raise HeadlessError("no_base", f"neither {default} nor origin/{default} exists",
                            "run `git fetch origin`, then `git remote set-head origin -a` "
                            "(if origin has no branches yet, push your default branch first); or configure commit=false")
    print(f"[WARN] no origin and no local {default}; starting from HEAD.", file=sys.stderr)
    return "HEAD"


def _require_unused_name(root: Path, base: str, name: str) -> None:
    """A base that already holds this initiative would mix the new run into it."""
    registry = _run_git(root, "show", f"{base}:./.cicadas/registry.json")
    try:
        initiatives: Any = json.loads(registry.stdout).get("initiatives", {}) if registry.returncode == 0 else {}
    except (ValueError, AttributeError):
        initiatives = {}
    if name in initiatives or _run_git(root, "cat-file", "-e", f"{base}:./.cicadas/active/{name}").returncode == 0:
        raise HeadlessError("name_in_use", f"initiative {name} already exists on {base}", "use another name, or archive that initiative")


def _add_worktree(root: Path, name: str) -> Path:
    """Branch initiative/{name} from the base and check it out in a new worktree marked unfinished."""
    branch: str = branch_name(name)
    base: str = _base(root)
    base_sha: str = _git(root, "rev-parse", f"{base}^{{commit}}")
    _require_unused_name(root, base, name)
    existing = _run_git(root, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}")
    if existing.returncode == 0 and existing.stdout.strip() != base_sha:
        raise HeadlessError("branch_exists", f"{branch} already exists and has no workspace",
                            f"restore it with `git worktree add PATH {branch}` and run the commands inside it, or delete the branch")
    target: Path = worktree_path(root, branch)
    if target.exists():
        raise HeadlessError("git_failed", f"the workspace directory {target} already exists", "move or remove it")
    created: bool = existing.returncode != 0
    if created:
        _git(root, "branch", "--no-track", branch, base)
    try:
        workspace: Path = create_worktree(root, branch, target, initiative=name, run_ready=False)
        if (read_owner(workspace) or {}).get("run_ready") is not False:
            _run_git(root, "worktree", "remove", str(workspace))
            raise HeadlessError("git_failed", f"could not record the owner of {workspace}", "check that the git directory is writable")
    except (subprocess.CalledProcessError, HeadlessError) as e:
        if created:
            _run_git(root, "update-ref", "-d", f"refs/heads/{branch}", base_sha)  # it has no commits of its own
        if isinstance(e, HeadlessError):
            raise
        raise HeadlessError("git_failed", f"git worktree add failed: {(e.stderr or str(e)).strip()}", "fix the repository state and rerun") from e
    print(f"[INFO] workspace {workspace}: {branch} from {base} ({base_sha[:12]})", file=sys.stderr)
    return workspace


def _carry(raw: str, folder: Path, target: Path, required: bool) -> str:
    """Make one input file available in the workspace's run folder; returns the path to record there."""
    try:
        path: Path = resolve_source(folder, raw)
    except HeadlessError as e:
        if required:
            raise
        outside: bool = e.code == "source_outside_repo"
        return str((caller_root() / raw).resolve()) if outside else raw
    if path.is_relative_to(folder.resolve()):
        return str(path.relative_to(folder.resolve()))
    copy: Path = Path(SOURCE_DIR) / path.relative_to(caller_root().resolve())
    (target / copy).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(path, target / copy)
    return str(copy)


def _rewrite(path: Path, data: dict[str, Any]) -> None:
    tmp: Path = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")
    os.replace(tmp, path)


def _copy_run(name: str, workspace: Path) -> None:
    """Copy the draft folder and its inputs into the workspace. The original is only read."""
    folder: Path = spec_folder(name)
    target: Path = workspace / ".cicadas" / "drafts" / name
    if target.exists():
        shutil.rmtree(target)  # a half-finished copy, or one committed on the base
    shutil.copytree(folder, target, ignore=shutil.ignore_patterns("run.lock", "*.tmp"))

    presets: dict[str, Any] = load_presets(name)
    if presets.get("requirements"):
        presets["requirements"] = _carry(str(presets["requirements"]), folder, target, required=True)
    if presets.get("references"):
        presets["references"] = [_carry(str(r), folder, target, required=False) for r in presets["references"]]
    if presets:
        _rewrite(target / "emergence-config.json", presets)
    data: dict[str, Any] = _run_data(caller_root(), name)
    if data.get("source"):
        source: dict[str, Any] = data["source"]
        source["path"] = _carry(str(source["path"]), folder, target, required=True)
        source["references"] = [_carry(str(r), folder, target, required=False) for r in source.get("references", [])]
        _rewrite(target / "run.json", data)


@contextlib.contextmanager
def _creating(root: Path, name: str) -> Iterator[None]:
    """One creator at a time: a second one must not delete a copy the first is making."""
    common: Path | None = common_git_dir(root)
    if common is None:
        raise HeadlessError("git_failed", "not a git repository", "run from a checkout of the repository")
    with open(common / f"cicadas-workspace-{name}.lock", "w") as fh:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as e:
            raise rs.RunStateError("run_locked", f"another headless command is creating the workspace for {name}", "wait and retry") from e
        try:
            yield
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)


def create(name: str) -> Path:
    """Find or make the run's workspace: branch, worktree, copy of the run, then the ready mark.

    Only a workspace recorded with `run_ready: false` is copied over again. A worktree without the mark
    belongs to interactive work, and its drafts are never touched.
    """
    root: Path = caller_root()
    with _creating(root, name):
        entry = _workspace_entry(root, name)
        if entry is None:
            workspace: Path = _add_worktree(root, name)
        else:
            workspace = Path(entry["path"])
            ready: Any = entry["owner"].get("run_ready")
            if ready is None:
                raise HeadlessError("branch_exists", f"{branch_name(name)} is checked out in {workspace}, which is not a headless workspace",
                                    f"run the headless commands inside {workspace}, or remove that worktree and the branch")
            if not workspace.is_dir():
                raise HeadlessError("git_failed", f"the workspace directory {workspace} is missing", "run `git worktree prune` and retry")
            _require_branch(workspace, name)
            if ready is True:
                return workspace
        _copy_run(name, workspace)
        if not write_owner(workspace, branch_name(name), name, run_ready=True):
            raise HeadlessError("git_failed", f"could not record the owner of {workspace}", "check that the git directory is writable")
    print(f"[INFO] .cicadas/drafts/{name} in {root} is now an unused copy; the run's files are in the workspace.", file=sys.stderr)
    return workspace


def _read_registry(path: Path) -> dict[str, Any]:
    data: Any = json.loads(path.read_text())
    branches: Any = data.get("branches", {}) if isinstance(data, dict) else None
    if not isinstance(branches, dict) or not all(isinstance(i, dict) and isinstance(i.get("modules", []), list) for i in branches.values()):
        raise ValueError("unexpected registry layout")
    return data


def _existing_ref(root: Path, branch: str) -> str | None:
    for ref, name in ((f"refs/heads/{branch}", branch), (f"refs/remotes/origin/{branch}", f"origin/{branch}")):
        if _run_git(root, "rev-parse", "--verify", "--quiet", ref).returncode == 0:
            return name
    return None


def _has_uncommitted_work(worktree: Path) -> bool:
    """True for uncommitted changes, and when git cannot tell."""
    if not worktree.is_dir():
        return False
    return _run_git(worktree, "status", "--porcelain").returncode != 0 or bool(dirty_files(worktree))


def active_registry() -> tuple[dict[str, Any], list[str], list[str]]:
    """Active branches across every worktree's registry: (registry, unreadable worktrees, skipped entries).

    Entries of the calling checkout always count. One found only elsewhere is left out when its work has
    landed or its branch is gone (reported), but never while its branch is checked out with uncommitted work.
    Module lists of a branch registered in several places are joined.
    """
    caller: Path = caller_root().resolve()
    worktrees: list[dict[str, Any]] = list_worktrees(caller) if uses_git(caller) else []
    paths: list[Path] = [caller] + [Path(w["path"]).resolve() for w in worktrees if Path(w["path"]).resolve() != caller]
    by_path: dict[Path, dict[str, Any]] = {Path(w["path"]).resolve(): w for w in worktrees}
    combined: dict[str, dict[str, Any]] = {}
    found_in: dict[str, list[Path]] = {}
    unreadable: list[str] = []
    for path in paths:
        registry_file: Path = path / ".cicadas" / "registry.json"
        if path != caller and not path.is_dir():
            unlock = f"`git worktree unlock {path}`, then " if "locked" in by_path[path] else ""
            unreadable.append(f"worktree {path} is missing (restore it, or run {unlock}`git worktree prune`)")
            continue
        try:
            if not registry_file.exists():
                continue
            registry = _read_registry(registry_file)
        except (OSError, ValueError):
            unreadable.append(f"{registry_file} cannot be read (repair it)")
            continue
        for branch, info in registry.get("branches", {}).items():
            entry = combined.setdefault(branch, {**info, "modules": []})
            entry["modules"] = sorted(set(entry["modules"]) | set(info.get("modules", [])))
            entry.setdefault("initiative", info.get("initiative"))
            found_in.setdefault(branch, []).append(path)

    merge_ref: str | None = default_ref(caller) if worktrees else None
    dirty: set[str] = {w["branch"] for w in worktrees if w.get("branch") and _has_uncommitted_work(Path(w["path"]))}
    skipped: list[str] = []
    for branch, places in found_in.items():
        if caller in places or branch in dirty or not worktrees:
            continue
        ref: str | None = _existing_ref(caller, branch)
        if ref is None:
            skipped.append(f"{branch} (registered in {places[0]}): branch not found locally or on origin, so its modules were not compared")
            del combined[branch]
        elif merge_ref and has_landed(caller, ref, merge_ref):
            del combined[branch]
    return {"branches": combined}, unreadable, skipped
