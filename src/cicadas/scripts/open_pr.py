# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

"""
Open a Pull Request from the current branch to a target branch.
Host-agnostic: prints a URL for Bitbucket remotes, else uses gh, else glab, else prints manual steps.
Returns 1 if the host CLI fails: a failed attempt is never reported as success.
No API keys; uses host CLI auth (e.g. gh auth login) when available.

Note: --body-file paths are resolved relative to the project root (where .cicadas lives),
not the current working directory.
"""

import argparse
import re
import shutil
import subprocess
from pathlib import Path

from amendments import LIGHTWEIGHT, problems, sentence
from build_record import CHECKS_FILE, CODE_ONLY, read_lines
from report_changes import Changes, collect, final_check
from report_evidence import find_folder
from review import ReviewState, branch_scope, build_name, review_state
from utils import emit, get_default_branch, get_project_root, load_config, load_json, print_hint


def _initiative_for_branch(root: "Path", branch: str) -> str:
    """Return initiative name for a registered branch, or the branch name itself."""
    registry: dict = load_json(root / ".cicadas" / "registry.json")
    return registry.get("branches", {}).get(branch, {}).get("initiative", branch)


def _current_branch(root: Path) -> str | None:
    try:
        out = subprocess.check_output(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=root, text=True)
        return out.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None


def _remote_url(root: Path, remote: str = "origin") -> str | None:
    try:
        out = subprocess.check_output(["git", "remote", "get-url", remote], cwd=root, text=True, stderr=subprocess.DEVNULL)
        return out.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None


def _bitbucket_pr_url(remote_url: str | None, source_branch: str | None, target_branch: str | None) -> str | None:
    """Build Bitbucket 'new pull request' URL if remote looks like Bitbucket."""
    if not remote_url or not source_branch or not target_branch:
        return None
    # e.g. https://bitbucket.org/workspace/repo or git@bitbucket.org:workspace/repo.git
    m = re.match(r"(?:https?://(?:[^@/]+@)?bitbucket\.org/|(?:ssh://)?git@bitbucket\.org[:/])([^/]+)/([^/]+?)(?:\.git)?$", remote_url)
    if not m:
        return None
    workspace, repo = m.group(1), m.group(2)
    return f"https://bitbucket.org/{workspace}/{repo}/pull-requests/new?source={source_branch}&dest={target_branch}"


def _check_review_verdict(root: Path, current_branch: str) -> int:
    """
    Refuse on a standing code or security `block` (see review.py). Returns 0 to proceed, 1 to abort.
    Warns, without aborting, on notes and on a missing code review.
    """
    name: str = build_name(root, current_branch)
    state: ReviewState = review_state(root, name, branch_scope(current_branch)) if name else ReviewState(None)
    if state.folder is None:
        registered: bool = current_branch in load_json(root / ".cicadas" / "registry.json").get("branches", {})
        if registered or current_branch.startswith("feat/"):
            print(f"[WARN] No build was found for '{current_branch}', so no review verdict was checked.")
        return 0
    if state.damaged:
        print(f"[WARN] {state.damaged} line(s) of {CHECKS_FILE} could not be read; a verdict may be missing.")
    if state.blocks:
        print(f"[BLOCK] Review verdict for '{name}' is BLOCK.")
        for line in state.blocks:
            print(f"  - {line}")
        print("  Resolve the Blocking findings and review again before opening a PR.")
        if state.folder.parent.name == "active":  # writing an event would recreate an archived build's folder
            emit(name, "pr.blocked", {"reason": "BLOCK verdict from review", "branch": current_branch})
        return 1
    if not state.reviewed:
        print(f"[WARN] No code review recorded for '{name}' (no record and no review.md verdict). Run Code Review before opening a PR.")
    elif state.notes:
        print(f"[NOTE] Review verdict for '{name}' is PASS WITH NOTES.")
        print("  Advisory findings present — review recommended before merging.")
    if state.reviewed and not state.security_reviewed:
        print(f"[WARN] No security review recorded for '{name}'. Run it before opening a PR.")
    return 0


def _code_changed_since(root: Path, commit: object) -> bool:
    """Whether code outside .cicadas/ differs from a saved commit. The value comes from a file, so anything but a hash counts as changed."""
    if not isinstance(commit, str) or not re.fullmatch(r"[0-9a-f]{7,64}", commit):
        return True
    return subprocess.run(["git", "diff", "--quiet", commit, "HEAD", "--", *CODE_ONLY], cwd=root, capture_output=True).returncode != 0


def _check_changes(root: Path, branch: str) -> int:
    """Refuse a silent edit of an approved spec and, on the initiative branch, an unmet requirement. Returns 0 to proceed."""
    registered: dict = load_json(root / ".cicadas" / "registry.json").get("branches", {}).get(branch) or {}
    final: bool = branch.startswith("initiative/")
    name: str = branch.split("/", 1)[1] if final else str(registered.get("initiative") or "")
    folder: Path | None = find_folder(name, root) if name else None
    if folder is None or any((folder / doc).exists() for doc in LIGHTWEIGHT):
        return 0
    failures, remarks = problems(folder, root)
    if failures:
        print(f"[BLOCK] Approved specs of '{name}' were changed without an amendment:")
        for problem in failures:
            print(f"  - {problem}")
        print("  Restore the original wording and record the change with `cicadas amend`.")
        emit(name, "pr.blocked", {"reason": "specs changed without an amendment", "branch": branch})
        return 1
    for remark in remarks:
        print(f"[WARN] {sentence(remark)}")
    if not final:
        return 0

    records: list[dict] = read_lines(folder / CHECKS_FILE)
    record: dict | None = final_check(records)
    changes: Changes = collect(folder, root, records)
    if changes.unmet:
        print(f"[BLOCK] The final check of '{name}' found requirements that are not met:")
        for item in changes.unmet:
            print(f"  - {item}")
        print("  Finish them, or record an amendment, then run the final check again.")
        emit(name, "pr.blocked", {"reason": "requirements not met", "branch": branch})
        return 1
    if record is None or record.get("type") == "skip":
        print("[WARN] No final check against the original request was saved. See emergence/final-check.md.")
        return 0
    if not changes.counted:
        print(f"[WARN] Final check: {changes.headline}.")
    if _code_changed_since(root, record.get("commit")):
        print("[WARN] The code changed after the final check; run it again.")
    if not changes.independent:
        print(f"[WARN] {changes.independence}.")
    for row in (*changes.rows, *changes.design):
        if row.self_approved:
            print(f"[WARN] Approved by the same agent that built it: {row.title} ({row.source})")
        if not row.recorded:
            print(f"[WARN] The builder did not record this difference: {' '.join(row.original.split())}")
        elif row.looser:
            print(f"[WARN] Loosened {'design decision' if row in changes.design else 'requirement'}: {row.title} ({row.source})")
    return 0


def _create_with_cli(name: str, cmd: list[str], root: Path, initiative: str, base: str, head: str) -> int:
    """Run a host CLI, leaving its output visible. Returns 0 if it opened the PR, 1 if it failed."""
    code: int = subprocess.run(cmd, cwd=root).returncode
    if code != 0:
        print(f"[ERR]  {name} failed (exit {code}); no PR was opened. See its message above.")
        return 1
    emit(initiative, "pr.opened", {"base": base, "head": head})
    return 0


def open_pr(base_branch: str | None = None, body_file: str | None = None, title: str | None = None) -> int:
    root: Path = get_project_root()
    current: str | None = _current_branch(root)
    initiative: str = _initiative_for_branch(root, current) if current else ""
    if not current:
        print("Not a git repository or detached HEAD.")
        return 1
    base: str = base_branch or get_default_branch()
    if current == base:
        print(f"Current branch is already {base}. Switch to a feature branch first.")
        return 1

    if _check_review_verdict(root, current) != 0 or _check_changes(root, current) != 0:
        return 1

    # Check if this is an initiative branch and suggest archiving first for 1-PR flow
    if current.startswith("initiative/"):
        name = current.split("/", 1)[1]
        active_dir = root / ".cicadas" / "active" / name
        if active_dir.exists():
            print(f"[TIP]  To include finalization in this PR (1-PR flow):")
            print(f"       1. Run 'cicadas synthesize {name} --initiative'")
            print(f"       2. Run 'cicadas archive {name} --type initiative'")
            print(f"       3. Commit and push the archive move and registry deletion.")
            print(f"       (You can always undo with 'cicadas unarchive {name}' if rework is needed.)")
            print("-" * 40)

    body_path: Path | None = (root / body_file) if body_file else None
    if body_path and not body_path.is_file():
        print(f"[ERR]  PR body file not found: {body_path}")
        return 1

    # 1) Bitbucket has no supported CLI, so gh/glab could only fail there
    url: str | None = _bitbucket_pr_url(_remote_url(root), current, base)
    if url:
        print(f"Open a Pull Request in Bitbucket:\n  {url}")
        return 0

    # 2) GitHub CLI. --fill keeps gh from prompting; an explicit title or body overrides it.
    gh: str | None = shutil.which("gh")
    if gh:
        cmd: list[str] = [gh, "pr", "create", "--base", base, "--head", current, "--fill"]
        if title:
            cmd.extend(["--title", title])
        if body_path:
            cmd.extend(["--body-file", str(body_path)])
        return _create_with_cli("gh", cmd, root, initiative, base, current)

    # 3) GitLab CLI. --fill would also push, unlike gh with --head, so pushing is turned off.
    glab: str | None = shutil.which("glab")
    if glab:
        cmd = [glab, "mr", "create", "--target-branch", base, "--source-branch", current, "--fill", "--yes", "--push=false"]
        if title:
            cmd.extend(["--title", title])
        if body_path:
            cmd.extend(["--description", body_path.read_text()])
        return _create_with_cli("glab", cmd, root, initiative, base, current)

    # 4) Fallback
    print("No PR CLI found (gh, glab). Push your branch and open a Pull Request in your host's UI:")
    print(f"  Branch: {current} → {base}")
    print("  (GitHub, GitLab, Bitbucket, or merge locally.)")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Open a PR from current branch to target (host-agnostic)")
    parser.add_argument("--base", default=None, help="Target branch (default: default branch)")
    parser.add_argument("--title", default=None, help="PR title (default: taken from the commits)")
    parser.add_argument("--body-file", default=None, help="Path to PR description file (relative to project root)")
    parser.add_argument("--no-hints", action="store_true", help="Suppress next-step hints")
    args = parser.parse_args()
    ret = open_pr(base_branch=args.base, body_file=args.body_file, title=args.title)
    if ret:
        raise SystemExit(ret)
    try:
        config = load_config()
    except Exception:
        config = {}
    print_hint([
        "Next: merge the PR, then complete the initiative",
        '  Tell your agent: 💬 "Complete the initiative"',
    ], args, config)
    raise SystemExit(0)
