# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""Command line for the Cicadas tuner. The runbook is TUNER.md beside this file."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import collect
import inbox
import trial

CHECKOUT: Path = Path(__file__).resolve().parents[2]


def parser() -> argparse.ArgumentParser:
    top: argparse.ArgumentParser = argparse.ArgumentParser(prog="tune.py", description="Review Cicadas runs (maintainers only).")
    subs = top.add_subparsers(dest="command", required=True)
    gather = subs.add_parser("collect", help="Count what the records show")
    gather.add_argument("projects", nargs="+", type=Path)
    gather.add_argument("--level", type=int, choices=(1, 2, 3), default=1, help="1 records; 2 adds git and pull requests; 3 adds transcripts")
    gather.add_argument("--transcripts", type=Path)
    gather.add_argument("--out", type=Path, required=True, help="Folder outside any git work tree")
    query = subs.add_parser("check-query", help="Check a web search query before sending it")
    query.add_argument("--facts", type=Path, required=True)
    query.add_argument("query")
    query.add_argument("--allow", action="append", default=[], help="A word the maintainer has seen and approved")
    trials = subs.add_parser("trial", help="Compare current and leaner instructions").add_subparsers(dest="action", required=True)
    for action in ("prepare", "plan", "run"):
        sub = trials.add_parser(action)
        sub.add_argument("--work", type=Path, required=True)
        if action != "prepare":
            sub.add_argument("--scenarios", required=True, help="Comma-separated scenario ids")
            sub.add_argument("--runs", type=int, default=3)
        if action == "run":
            sub.add_argument("--confirm-runs", type=int, default=0)
    send = subs.add_parser("submit", help="Check the findings and file them in the inbox")
    for name in ("facts", "findings", "report"):
        send.add_argument(f"--{name}", type=Path, required=True)
    send.add_argument("--allow", action="append", default=[], help="A word the maintainer has seen and approved")
    return top


def main(argv: list[str] | None = None) -> int:
    args: argparse.Namespace = parser().parse_args(argv)
    try:
        if args.command == "collect":
            if inbox.in_a_project(args.out):
                raise ValueError(f"{args.out} is inside a git work tree or a project; facts hold private names")
            facts: dict = collect.collect(args.projects, args.level, args.transcripts, CHECKOUT)
            args.out.mkdir(parents=True, exist_ok=True)
            (args.out / "facts.json").write_text(json.dumps(facts, indent=2), encoding="utf-8")
            print(collect.summary(facts))
            print(f"[OK]   wrote {args.out / 'facts.json'}")
        elif args.command == "check-query":
            problems: list[str] = inbox.query_problems(args.query, json.loads(args.facts.read_text(encoding="utf-8")), CHECKOUT, args.allow)
            if problems:
                raise ValueError("do not send this query: " + "; ".join(problems))
            print("[OK]   query is safe to send")
        elif args.command == "trial":
            if args.action == "prepare":
                trial.prepare(args.work.resolve(), CHECKOUT)
                print(f"[OK]   edit the instructions under {args.work.resolve() / 'lean' / 'src' / 'cicadas'}")
            else:
                scenarios: list[str] = [s for s in args.scenarios.split(",") if s]
                if args.action == "plan":
                    plan: dict = trial.plan(args.work.resolve(), scenarios, args.runs, CHECKOUT)
                    print(f"Changed: {', '.join(plan['changed'])}")
                    print(f"[OK]   {plan['drafting_runs']} drafting runs and {plan['judge_calls']} judge calls: {plan['total']} agent runs")
                    print("       A judge reply that cannot be read is asked once more.")
                else:
                    print(f"[OK]   wrote {trial.run(args.work.resolve(), scenarios, args.runs, args.confirm_runs, CHECKOUT)}")
        else:
            filed: Path = inbox.submit(args.facts, args.findings, args.report, CHECKOUT, args.allow)
            where: str = "" if inbox.main_checkout(CHECKOUT) else "; carry this to your Cicadas checkout's .cicadas/inbox/"
            print(f"[OK]   {filed}{where}")
    except (OSError, ValueError) as error:
        print(f"[ERR]  {error}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
