# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""Shared constants and output helpers for the headless command group."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from utils import get_project_root

EXIT_OK: int = 0
EXIT_FAILED: int = 1
EXIT_CHECK_FAILED: int = 3
EXIT_NEEDS_REVIEW: int = 10
EXIT_BLOCKED: int = 20

SKILL_DIR: Path = Path(__file__).resolve().parent.parent


class HeadlessError(Exception):
    """A catastrophic or refusal error with a stable reason code and a corrective hint."""

    def __init__(self, code: str, message: str, fix: str = "") -> None:
        super().__init__(message)
        self.code: str = code
        self.fix: str = fix


def rel(path: Path) -> str:
    """Repo-relative path when possible, else absolute."""
    try:
        return str(path.resolve().relative_to(get_project_root().resolve()))
    except ValueError:
        return str(path)


def report(args: argparse.Namespace, payload: dict[str, Any], exit_code: int, human: str = "") -> int:
    """Print one JSON object on stdout with --json (human text to stderr), else human text."""
    payload.setdefault("exit_code", exit_code)
    if getattr(args, "json", False):
        print(json.dumps(payload, sort_keys=True))
        if human:
            print(human, file=sys.stderr)
    elif human:
        print(human)
    return exit_code


def report_error(args: argparse.Namespace, err: Exception) -> int:
    code: str = getattr(err, "code", "unexpected_error")
    fix: str = getattr(err, "fix", "")
    payload: dict[str, Any] = {"ok": False, "error": {"code": code, "message": str(err), "fix": fix}}
    human: str = f"[ERR]  {code}: {err}" + (f"\nfix: {fix}" if fix else "")
    return report(args, payload, EXIT_FAILED, human)
