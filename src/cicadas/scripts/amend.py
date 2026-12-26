# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

"""
Record a change to an approved spec without rewriting it, or check that nobody did.

    cicadas.py amend NAME --doc prd.md --section "FR-4 Export" --now "..." --why "..."
                     --effect loosens --by agent --model M --approved-by separate --approver-model M2
    cicadas.py amend NAME --check [--json]

Say what changes with one of --text, --text-file, --section, --replaces and --new.
Exit codes: 0 recorded, or nothing wrong. 1 refused, or a problem was found.
"""

import argparse
import json
import os
import subprocess
from datetime import UTC, datetime
from pathlib import Path

from amendments import AMENDABLE, EFFECTS, FROZEN, LIGHTWEIGHT, SELF_APPROVED, AmendError, Change, Problem, add, problems
from utils import emit, get_project_root


def _where(root: Path) -> str:
    """The branch and commit the change was made on, so a reader can tell whether the code came first."""
    try:
        out: list[str] = [
            subprocess.check_output(["git", "-C", str(root), "rev-parse", *args, "HEAD"], text=True, stderr=subprocess.DEVNULL).strip()
            for args in (("--abbrev-ref",), ("--short",))
        ]
    except (OSError, subprocess.SubprocessError):
        return "outside git"
    return f"on {out[0]} at {out[1]}"


def _file_or_text(text: str | None, path: str | None) -> str | None:
    if path is None:
        return text
    try:
        return Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise AmendError(f"could not read {path}: {error}") from error


def _people(args: argparse.Namespace) -> tuple[str, str]:
    """The `By` and `Approved by` lines."""
    if args.by == "agent" and not args.model:
        raise AmendError("--by agent needs --model")
    if args.approved_by == "separate" and not args.approver_model:
        raise AmendError("--approved-by separate needs --approver-model")
    if args.approved_by == "same" and args.by != "agent":
        raise AmendError("--approved-by same goes with --by agent; for a person use --approved-by human")
    by: str = f"builder agent ({args.model})" if args.by == "agent" else "human"
    approvals: dict[str, str] = {
        "human": "human",
        "separate": f"separate agent, fresh context ({args.approver_model})",
        "same": f"{SELF_APPROVED} ({args.model})",
    }
    return by, approvals[args.approved_by]


def amend(args: argparse.Namespace, root: Path) -> str:
    """Add the amendment and return its number."""
    folder: Path = root / ".cicadas" / "active" / args.name
    if args.doc in FROZEN:
        raise AmendError(f"{args.doc} is frozen; amend the document that carries the requirement ({', '.join(AMENDABLE)})")
    if args.doc not in AMENDABLE:
        raise AmendError(f"{args.doc} takes no amendments; edit the plan documents directly. Amendable: {', '.join(AMENDABLE)}")
    if (root / ".cicadas" / "drafts" / args.name).is_dir() and not folder.is_dir():
        raise AmendError(f"{args.name} is not kicked off yet; edit the draft directly")
    if any((folder / name).exists() for name in LIGHTWEIGHT):
        raise AmendError("tweaks and bug fixes take no amendments; edit the document directly")
    path: Path = folder / args.doc
    if not path.is_file():
        raise AmendError(f"there is no {args.doc} in .cicadas/active/{args.name}")
    for label in ("why", "effect", "by", "approved_by"):
        if not getattr(args, label):
            raise AmendError(f"--{label.replace('_', '-')} is required")
    now: str | None = _file_or_text(args.now, args.now_file)
    if now is None:
        raise AmendError("--now or --now-file is required")
    replaces: str | None = args.replaces.upper().removeprefix("A") if args.replaces else None
    if replaces is not None and not replaces.isdecimal():
        raise AmendError("--replaces takes an amendment number such as A1")
    by, approved_by = _people(args)
    change = Change(
        now=now, why=args.why, by=by, approved_by=approved_by, effect=args.effect,
        stage=f"{datetime.now(UTC):%Y-%m-%d}, {args.stage or _where(root)}", title=args.title or "",
        text=_file_or_text(args.text, args.text_file), section=args.section, replaces=int(replaces) if replaces else None, new=args.new,
    )
    text, number = add(path.read_text(encoding="utf-8"), change)
    temporary: Path = path.with_suffix(".md.tmp")
    temporary.write_text(text, encoding="utf-8")
    os.replace(temporary, path)
    emit(args.name, "spec.amended", {"document": args.doc, "amendment": number, "effect": args.effect})
    return number


def check(name: str, root: Path, as_json: bool) -> int:
    from report_evidence import find_folder  # imported here: it loads the report's rules, which adding does not need

    folder: Path | None = find_folder(name, root)
    if folder is None:
        print(f"[ERR]  No draft, active or archived initiative named '{name}'.")
        return 1
    failures, remarks = problems(folder, root)
    if as_json:
        rows: list[dict[str, object]] = [{"document": p.doc, "line": p.line, "message": p.message} for p in failures]
        print(json.dumps({"ok": not failures, "problems": rows, "remarks": remarks}))
        return 1 if failures else 0
    problem: Problem
    for problem in failures:
        print(f"[ERR]  {problem}")
    for remark in remarks:
        print(f"[INFO] {remark[0].upper()}{remark[1:]}.")
    if failures:
        print("Restore the original wording and record the change with `cicadas amend`.")
        return 1
    if not any(remark.startswith("original not saved") for remark in remarks):
        print("[OK]   The approved wording is unchanged apart from recorded amendments.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Record a change to an approved spec, or check that nothing was changed silently.")
    parser.add_argument("name", help="Initiative name")
    parser.add_argument("--check", action="store_true", help="Compare the specs with the originals saved at kickoff")
    parser.add_argument("--json", action="store_true", help="With --check: print one JSON object")
    parser.add_argument("--doc", help=f"Document to amend: {', '.join(AMENDABLE)}")
    where = parser.add_mutually_exclusive_group()
    where.add_argument("--text", help="The original text to change, as whole lines")
    where.add_argument("--text-file", help="File with the original text to change")
    where.add_argument("--section", metavar="HEADING", help="Change everything under this heading")
    where.add_argument("--replaces", metavar="An", help="Change a block that is already amended, by its latest amendment")
    where.add_argument("--new", action="store_true", help="Add something the document did not have (needs --title)")
    new = parser.add_mutually_exclusive_group()
    new.add_argument("--now", help="The new version")
    new.add_argument("--now-file", help="File with the new version")
    parser.add_argument("--why", help="The reason")
    parser.add_argument("--effect", choices=EFFECTS, help="What it does to the original request or decision")
    parser.add_argument("--by", choices=("human", "agent"), help="Who made the change")
    parser.add_argument("--model", help="Model of the agent that made it")
    parser.add_argument(
        "--approved-by", choices=("human", "separate", "same"),
        help="separate: an agent that started without the builder's conversation, ideally a different model; same: the builder approved it itself",
    )
    parser.add_argument("--approver-model", help="Model of the separate agent")
    parser.add_argument("--title", help="Short name of what changes (default: its first line)")
    parser.add_argument("--stage", help="When in the build (default: the current branch and commit)")
    args: argparse.Namespace = parser.parse_args()

    root: Path = get_project_root()
    if args.check:
        return check(args.name, root, args.json)
    if not args.doc:
        parser.error("--doc is required unless --check is given")
    try:
        number: str = amend(args, root)
    except AmendError as error:
        print(f"[ERR]  {str(error)[0].upper()}{str(error)[1:]}.")
        return 1
    print(f"[OK]   {args.doc}: {number} recorded")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
