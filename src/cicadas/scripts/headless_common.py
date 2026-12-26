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


# Where the current command was run, and the workspace it moved into (see headless_workspace.entered).
_caller_root: Path | None = None
_caller_cwd: Path | None = None
_workspace: Path | None = None


def set_caller(root: Path, cwd: Path) -> None:
    global _caller_root, _caller_cwd
    _caller_root, _caller_cwd = root, cwd


def set_workspace(path: Path) -> None:
    global _workspace
    _workspace = path


def reset() -> None:
    global _caller_root, _caller_cwd, _workspace
    _caller_root = _caller_cwd = _workspace = None


def workspace() -> Path | None:
    return _workspace


def caller_root() -> Path:
    """The checkout the command was run in."""
    return _caller_root or get_project_root()


def caller_path(raw: str) -> Path:
    """A path the caller gave, relative to where the command was run."""
    path: Path = Path(raw)
    return path if path.is_absolute() or _caller_cwd is None else _caller_cwd / path


def rel(path: Path) -> str:
    """Path relative to the calling checkout when inside it, else absolute."""
    try:
        return str(path.resolve().relative_to(caller_root().resolve()))
    except ValueError:
        return str(path.resolve())


def resolve_source(folder: Path, raw: str) -> Path:
    """The requirements or reference file `raw` names: beside the specs, from the repo root, or as given."""
    root: Path = get_project_root().resolve()
    for cand in (folder / raw, root / raw, Path(raw)):
        if cand.is_file():
            resolved: Path = cand.resolve()
            try:
                resolved.relative_to(root)
            except ValueError as e:
                raise HeadlessError("source_outside_repo", f"requirements source {raw} is outside the repository", "copy it into the repo") from e
            return resolved
    raise HeadlessError("source_missing", f"requirements source not found: {raw}", "check the `requirements` preset")


def report(args: argparse.Namespace, payload: dict[str, Any], exit_code: int, human: str = "") -> int:
    """Print one JSON object on stdout with --json (human text to stderr), else human text."""
    payload.setdefault("exit_code", exit_code)
    if _workspace is not None:
        payload.setdefault("workspace", str(_workspace))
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
