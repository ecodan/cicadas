# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""Write the line ledger for the SKILL.md split from the frozen baseline.

One entry per non-blank baseline line. Partition 1 maps every line to the
unchanged SKILL.md (disposition keep). Later partitions pass a section map so
each line is routed to the file that must hold it.

Usage: python3 tools/skill_split/make_ledger.py [--baseline PATH] [--out PATH]
"""

import argparse
import json
from collections.abc import Callable
from pathlib import Path

REPO: Path = Path(__file__).resolve().parents[2]
BASELINE: Path = REPO / "tests" / "fixtures" / "skill-split-origin-SKILL.md"
LEDGER: Path = REPO / "tests" / "fixtures" / "skill-split-ledger.json"
SKILL_DEST: str = "src/cicadas/SKILL.md"


def build_entries(baseline_text: str, dest_for_line: Callable[[int, str], str]) -> list[dict]:
    entries: list[dict] = []
    for number, text in enumerate(baseline_text.splitlines(), start=1):
        if not text.strip():
            continue
        entries.append({"line": number, "text": text, "disposition": "keep", "dest": dest_for_line(number, text)})
    return entries


def main() -> None:
    parser: argparse.ArgumentParser = argparse.ArgumentParser()
    parser.add_argument("--baseline", type=Path, default=BASELINE)
    parser.add_argument("--out", type=Path, default=LEDGER)
    parser.add_argument("--force", action="store_true", help="overwrite an existing ledger")
    args: argparse.Namespace = parser.parse_args()
    if args.out.is_symlink():
        raise SystemExit(f"{args.out} is a symlink; refusing to write through it")
    if args.out.is_dir():
        raise SystemExit(f"{args.out} is a directory")
    if args.out.exists() and args.out.stat().st_nlink > 1:
        raise SystemExit(f"{args.out} is a hard link; refusing to write through it")
    approvals: dict = {}
    if args.out.exists():
        if not args.force:
            raise SystemExit(f"{args.out} exists; pass --force to rewrite it (recorded approvals are kept)")
        try:
            previous: dict = json.loads(args.out.read_text(encoding="utf-8"))
        except (ValueError, OSError) as error:
            raise SystemExit(f"{args.out} cannot be read as a ledger ({type(error).__name__}); fix or remove it by hand") from None
        raw_entries: object = previous.get("entries", []) if isinstance(previous, dict) else None
        if not isinstance(previous, dict) or not isinstance(raw_entries, list) or not all(isinstance(e, dict) for e in raw_entries):
            raise SystemExit(f"{args.out} is not a ledger; fix or remove it by hand")
        if not isinstance(previous.get("approvals", {}), dict):
            raise SystemExit(f"{args.out} has malformed approvals; fix it by hand")
        routed: bool = any(e.get("disposition") != "keep" or e.get("dest") != SKILL_DEST or "copy_to" in e for e in previous.get("entries", []))
        if previous.get("inserts") or routed:
            raise SystemExit(f"{args.out} records routing, dispositions or inserts; rebuild it with build_split.py, not make_ledger.py")
        approvals = previous.get("approvals", {})
    entries: list[dict] = build_entries(args.baseline.read_text(encoding="utf-8"), lambda n, t: SKILL_DEST)
    doc: dict = {"baseline": "tests/fixtures/skill-split-origin-SKILL.md", "approvals": approvals, "entries": entries}
    args.out.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {len(entries)} entries to {args.out}")


if __name__ == "__main__":
    main()
