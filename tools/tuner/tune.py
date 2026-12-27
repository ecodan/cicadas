# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""Command line for the Cicadas tuner. The runbook is TUNER.md beside this file."""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from datetime import date
from pathlib import Path

import collect
import trial

CHECKOUT: Path = Path(__file__).resolve().parents[2]


def scratch(kind: str) -> Path:
    """A new folder directly under the system temp directory: private to this user, throwaway, never committed."""
    return Path(tempfile.mkdtemp(prefix=f"cicadas-tuner-{kind}-")).resolve()


def parser() -> argparse.ArgumentParser:
    top: argparse.ArgumentParser = argparse.ArgumentParser(prog="tune.py", description="Review Cicadas runs (maintainers only).")
    subs = top.add_subparsers(dest="command", required=True)
    gather = subs.add_parser("collect", help="Count what the records show")
    gather.add_argument("projects", nargs="+", type=Path)
    gather.add_argument("--level", type=int, choices=(1, 2, 3), default=1, help="1 records; 2 adds git and pull requests; 3 adds transcripts")
    gather.add_argument("--transcripts", type=Path)
    gather.add_argument("--since", type=date.fromisoformat, help="YYYY-MM-DD: only builds, commits and tokens from this day on")
    trials = subs.add_parser("trial", help="Compare current and leaner instructions").add_subparsers(dest="action", required=True)
    for action in ("prepare", "plan", "run"):
        sub = trials.add_parser(action)
        if action != "prepare":
            sub.add_argument("--work", type=Path, required=True)
            sub.add_argument("--scenarios", required=True, help="Comma-separated scenario ids")
            sub.add_argument("--runs", type=int, default=3)
        if action == "run":
            sub.add_argument("--confirm-runs", type=int, default=0)
    return top


def main(argv: list[str] | None = None) -> int:
    args: argparse.Namespace = parser().parse_args(argv)
    try:
        if args.command == "collect":
            facts: dict = collect.collect(args.projects, args.level, args.transcripts, CHECKOUT, args.since)
            out: Path = scratch("review")
            (out / "facts.json").write_text(json.dumps(facts, indent=2), encoding="utf-8")
            print(collect.summary(facts))
            print(f"[OK]   wrote {out / 'facts.json'}; write the report beside it")
        else:
            if args.action == "prepare":
                work: Path = scratch("trial")
                trial.prepare(work, CHECKOUT)
                print(f"[OK]   --work {work}; edit the instructions under {work / 'lean' / 'src' / 'cicadas'}")
            else:
                scenarios: list[str] = [s for s in args.scenarios.split(",") if s]
                if args.action == "plan":
                    plan: dict = trial.plan(args.work.resolve(), scenarios, args.runs, CHECKOUT)
                    print(f"Changed: {', '.join(plan['changed'])}")
                    print(f"[OK]   {plan['drafting_runs']} drafting runs and {plan['judge_calls']} judge calls: {plan['total']} agent runs")
                    print("       A judge reply that cannot be read is asked once more.")
                else:
                    print(f"[OK]   wrote {trial.run(args.work.resolve(), scenarios, args.runs, args.confirm_runs, CHECKOUT)}")
    except (OSError, ValueError) as error:
        print(f"[ERR]  {error}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
