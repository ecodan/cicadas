# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

"""
Read the review verdicts of a build. `open-pr` and `cicadas review` share this.

The records in `checks.jsonl` decide. `review.md` counts only for code review, in a build
with no code review record.

Exit codes:
  0 — PASS or PASS WITH NOTES (safe to merge)
  1 — BLOCK (a code or security review blocks)
  2 — no code review is recorded, or review.md cannot be read
"""

import argparse
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from build_record import CHECKS_FILE, GATE_KINDS, blocking_reviews, latest_verdicts, parse_verdict, read_lines, unreadable_lines
from report_evidence import ARCHIVE_RE, find_folder
from utils import get_project_root, load_json
from worktrees import read_owner

PREFIXES: tuple[str, ...] = ("initiative/", "fix/", "tweak/", "skill/")  # the name after these is the build's name


@dataclass(frozen=True)
class ReviewState:
    folder: Path | None
    blocks: tuple[str, ...] = ()  # one line for each standing block
    notes: bool = False
    reviewed: bool = False  # a code review covers the branch asked about
    unreadable: Path | None = None  # a review.md with no verdict line
    security_reviewed: bool = False
    damaged: int = 0  # lines of checks.jsonl that could not be read


def _current_branch(root: Path) -> str | None:
    try:
        out: str = subprocess.check_output(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=root, text=True)
        return out.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None


def build_name(root: Path, branch: str) -> str:
    """The build a branch belongs to, or '' when nothing says.

    The registry is asked first. A linked worktree may not list its own branch, so its owner record, then the
    branch name and then the records of active and archived builds are asked next.
    """
    registry: dict = load_json(root / ".cicadas" / "registry.json")
    entry: dict = registry.get("branches", {}).get(branch) or {}
    if entry.get("initiative"):
        return str(entry["initiative"])
    owner: dict = read_owner(root) or {}
    if owner.get("branch") == branch and owner.get("initiative"):
        return str(owner["initiative"])
    if branch.startswith(PREFIXES):
        return branch.split("/", 1)[1]
    archived: list[Path] = sorted((root / ".cicadas" / "archive").glob(f"*/{CHECKS_FILE}"), reverse=True)  # newest first
    for path in [*sorted((root / ".cicadas" / "active").glob(f"*/{CHECKS_FILE}")), *archived]:
        if any(record.get("branch") == branch for record in read_lines(path)):
            stamped: re.Match[str] | None = ARCHIVE_RE.match(path.parent.name)
            return stamped.group(3) if stamped else path.parent.name
    return ""


def branch_scope(branch: str) -> str | None:
    """A partition answers for its own branch; every other branch answers for the whole build."""
    return branch if branch.startswith("feat/") else None


def _final_branch(folder: Path, name: str) -> str:
    prefix: str = "tweak" if (folder / "tweaklet.md").exists() else "fix" if (folder / "buglet.md").exists() else "initiative"
    return f"{prefix}/{name}"


def review_state(root: Path, name: str, branch: str | None = None) -> ReviewState:
    """The verdicts that apply to one partition branch, or (branch None) to the whole build."""
    folder: Path | None = find_folder(name, root, drafts=False)  # a draft must not hide an archived build
    if folder is None:
        return ReviewState(None)
    records: list[dict] = read_lines(folder / CHECKS_FILE)
    latest: dict[tuple[str, str], dict] = latest_verdicts(records)
    scoped: list[tuple[tuple[str, str], dict]] = [(key, r) for key, r in latest.items() if branch is None or key[0] in (branch, "")]
    blocks: list[str] = [
        f"{r.get('kind')} review blocked on {r.get('branch') or 'an unrecorded branch'}"
        for r in blocking_reviews(records, _final_branch(folder, name), root, branch)
    ]
    notes: bool = any(r.get("verdict") == "notes" for _, r in scoped)
    reviewed: bool = any(kind == "code" for (_, kind), _ in scoped)
    unreadable: Path | None = None
    path: Path = folder / "review.md"
    if not any(kind == "code" for _, kind in latest) and path.is_file():
        lines: list[str] = path.read_text(encoding="utf-8", errors="replace").splitlines()
        verdicts: list[str] = [v for line in lines if (v := parse_verdict(line))]
        if not verdicts:
            unreadable = path
        else:
            reviewed = True
            notes = notes or "PASS WITH NOTES" in verdicts
            if "BLOCK" in verdicts:
                blocks.append(f"code review blocked in {path}")
    security: bool = any(kind == "security" for (_, kind), _ in scoped)
    return ReviewState(folder, tuple(blocks), notes, reviewed, unreadable, security, unreadable_lines(folder / CHECKS_FILE))


def check_review(initiative: str | None = None) -> int:
    root: Path = get_project_root()
    current: str = _current_branch(root) or ""
    if initiative is None:
        if not current:
            print("Not a git repository or detached HEAD.")
            return 2
        initiative = build_name(root, current)
        if not initiative or find_folder(initiative, root) is None:
            print(f"Branch '{current}' is not registered in registry.json.")
            return 2
    scope: str | None = branch_scope(current) if current and build_name(root, current) == initiative else None
    state: ReviewState = review_state(root, initiative, scope)

    if state.damaged:
        print(f"[WARN] {state.damaged} line(s) of {CHECKS_FILE} could not be read; a verdict may be missing.")
    if state.blocks:
        print(f"Code review verdict for '{initiative}'{f' on {scope}' if scope else ''}: BLOCK")
        for line in state.blocks:
            print(f"  {line}")
        print("  Resolve all Blocking findings before merging.")
        return 1
    if state.unreadable:
        print(f"[WARN] Could not parse verdict from {state.unreadable}.")
        print("  Expected a line like: **Verdict: PASS**")
        return 2
    if not state.reviewed:
        print(f"No review.md found for initiative '{initiative}', and no code review is recorded{f' for {scope}' if scope else ''}.")
        print("  Run the Code Review (see emergence/code-review.md).")
        return 2
    print(f"Code review verdict for '{initiative}'{f' on {scope}' if scope else ''}: {'PASS WITH NOTES' if state.notes else 'PASS'}")
    print("  Advisory findings present — review before merging." if state.notes else "  No blocking findings.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="With no kind: check the recorded verdicts. With `code` or `security`: have a second agent review this branch.",
        epilog="Running a review exits 0 pass, 1 block, 2 when it could not run or gave no verdict (nothing recorded).",
    )
    parser.add_argument("kind", nargs="?", choices=GATE_KINDS, help="Run this review")
    parser.add_argument("--initiative", default=None, help="Initiative name (default: detected from current branch)")
    parser.add_argument("--base", help="Review the changes since this ref (default: where the branch left its parent)")
    parser.add_argument("--tool", help="Tool that runs the reviewer (default: the review_tool setting, or the one installed)")
    parser.add_argument("--model", help="Model that reviews (default: the review_model setting)")
    parser.add_argument("--builder-model", help="Model that built the work; `auto` uses it")
    args: argparse.Namespace = parser.parse_args(argv)
    if args.kind is None:
        if args.base or args.tool or args.model or args.builder_model:
            parser.error("--base, --tool, --model and --builder-model go with `code` or `security`")
        return check_review(initiative=args.initiative)
    # Imported here: review_run imports this module.
    from review_run import run_review

    return run_review(args.kind, args.initiative, base=args.base, tool=args.tool, model=args.model, builder_model=args.builder_model)


if __name__ == "__main__":
    raise SystemExit(main())
