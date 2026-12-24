# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""`cicadas headless`: driver for agent-operated (headless) Cicadas runs."""

from __future__ import annotations

import argparse
import json
import logging
import sys
from typing import Any, Callable

from headless_config import ConfigError, LOG_FORMAT, check_name, write_presets
from utils import emit

logging.basicConfig(format=LOG_FORMAT, level=logging.WARNING)
logger: logging.Logger = logging.getLogger("cicadas.headless")

EXIT_OK: int = 0
EXIT_FAILED: int = 1
EXIT_CHECK_FAILED: int = 3
EXIT_NEEDS_REVIEW: int = 10
EXIT_BLOCKED: int = 20


class HeadlessError(Exception):
    """A catastrophic or refusal error with a stable reason code and a corrective hint."""

    def __init__(self, code: str, message: str, fix: str = "") -> None:
        super().__init__(message)
        self.code: str = code
        self.fix: str = fix


def report(args: argparse.Namespace, payload: dict[str, Any], exit_code: int, human: str = "") -> int:
    """Print one JSON object on stdout with --json (human text to stderr), else human text."""
    if getattr(args, "json", False):
        print(json.dumps(payload, sort_keys=True))
        if human:
            print(human, file=sys.stderr)
    elif human:
        print(human)
    return exit_code


def report_error(args: argparse.Namespace, err: HeadlessError | ConfigError) -> int:
    payload: dict[str, Any] = {"ok": False, "error": {"code": err.code, "message": str(err), "fix": err.fix}}
    human: str = f"[ERR]  {err.code}: {err}" + (f"\nfix: {err.fix}" if err.fix else "")
    return report(args, payload, EXIT_FAILED, human)


def cmd_configure(args: argparse.Namespace) -> int:
    written: list[str] = write_presets(args.name, args.pairs)
    emit(args.name, "headless.configured", {"keys": written})
    return report(args, {"ok": True, "written": written}, EXIT_OK, f"[OK]   wrote presets: {', '.join(written)}")


def _not_implemented(label: str) -> Callable[[argparse.Namespace], int]:
    def handler(args: argparse.Namespace) -> int:
        raise HeadlessError("not_implemented", f"`headless {label}` is not implemented yet")

    return handler


HANDLERS: dict[str, Callable[[argparse.Namespace], int]] = {
    "configure": cmd_configure,
    "start": _not_implemented("start"),
    "next": _not_implemented("next"),
    "check": _not_implemented("check"),
    "scope": _not_implemented("scope"),
    "decide": _not_implemented("decide"),
    "escalate": _not_implemented("escalate"),
    "resume": _not_implemented("resume"),
    "approve": _not_implemented("approve"),
    "verify": _not_implemented("verify"),
    "acceptance-hashes": _not_implemented("acceptance-hashes"),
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
    add("acceptance-hashes", with_name=False)
    return parser


def main(argv: list[str] | None = None) -> int:
    args: argparse.Namespace = build_parser().parse_args(argv)
    try:
        if hasattr(args, "name"):
            check_name(args.name)
        return HANDLERS[args.sub](args)
    except (HeadlessError, ConfigError) as e:
        return report_error(args, e)
    except Exception as e:  # last resort: fail closed, never exit 0
        logger.exception("unexpected failure")
        return report_error(args, HeadlessError("unexpected_error", str(e)))


if __name__ == "__main__":
    sys.exit(main())
