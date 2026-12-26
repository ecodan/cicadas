# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""`cicadas headless`: driver for agent-operated (headless) Cicadas runs."""

from __future__ import annotations

import argparse
import logging
import sys
from typing import Callable

import headless_driver as drv
import headless_policy as pol
import headless_review as rev
import headless_workspace as hw
from headless_common import EXIT_OK, HeadlessError, report, report_error
from headless_config import LOG_FORMAT, ConfigError, check_name, write_presets
from run_state import RunStateError
from utils import emit

logging.basicConfig(format=LOG_FORMAT, level=logging.WARNING)
logger: logging.Logger = logging.getLogger("cicadas.headless")

def cmd_configure(args: argparse.Namespace) -> int:
    written: list[str] = write_presets(args.name, args.pairs)
    emit(args.name, "headless.configured", {"keys": written})
    return report(args, {"ok": True, "written": written}, EXIT_OK, f"[OK]   wrote presets: {', '.join(written)}")


HANDLERS: dict[str, Callable[[argparse.Namespace], int]] = {
    "configure": cmd_configure,
    "start": drv.cmd_start,
    "next": drv.cmd_next,
    "check": drv.cmd_check,
    "scope": drv.cmd_scope,
    "decide": rev.cmd_decide,
    "escalate": rev.cmd_escalate,
    "resume": rev.cmd_resume,
    "approve": rev.cmd_approve,
    "verify": drv.cmd_verify,
    "policy": pol.cmd_policy,
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cicadas.py headless", description="Headless (agent-operated) Cicadas driver")
    sub = parser.add_subparsers(dest="sub", required=True)

    def add(name: str, with_name: bool = True) -> argparse.ArgumentParser:
        p = sub.add_parser(name)
        if with_name:
            p.add_argument("name", help="Initiative name")
        p.add_argument("--json", action="store_true", help="Print one JSON object on stdout")
        return p

    p = add("configure")
    p.add_argument("pairs", nargs="+", metavar="key=value")
    p = add("start")
    p.add_argument("--restart", action="store_true")
    p = add("next")
    p.add_argument("--role", choices=["drafter", "reviewer"], default="drafter")
    add("check")
    p = add("scope")
    p.add_argument("--type", required=True, choices=["initiative", "tweak", "bug"])
    p.add_argument("--reason", required=True)
    p.add_argument("--profile", choices=["product", "technical", "mixed"])
    p = add("decide")
    p.add_argument("--evaluate-only", action="store_true")
    p = add("escalate")
    p.add_argument("--reason", required=True)
    g = p.add_mutually_exclusive_group()
    g.add_argument("--blocked", action="store_true")
    g.add_argument("--abandon", action="store_true")
    add("resume")
    p = add("approve")
    p.add_argument("--by")
    add("verify")
    p = sub.add_parser("policy", help="Inspect and tune the review policy")
    ps = p.add_subparsers(dest="policy_cmd", required=True)
    q = ps.add_parser("show")
    q.add_argument("--build-type")
    q.add_argument("--json", action="store_true")
    q = ps.add_parser("init")
    q.add_argument("--profile", required=True)
    q.add_argument("--force", action="store_true")
    q.add_argument("--json", action="store_true")
    q = ps.add_parser("set")
    q.add_argument("key")
    q.add_argument("value")
    q.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args: argparse.Namespace = build_parser().parse_args(argv)
    try:
        if hasattr(args, "name"):
            check_name(args.name)
        with hw.entered(args):
            return HANDLERS[args.sub](args)
    except (HeadlessError, ConfigError, RunStateError) as e:
        return report_error(args, e)
    except Exception as e:  # last resort: fail closed, never exit 0
        logger.exception("unexpected failure")
        return report_error(args, HeadlessError("unexpected_error", str(e)))


if __name__ == "__main__":
    sys.exit(main())
