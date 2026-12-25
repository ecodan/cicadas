# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""Maintainer release gate for headless mode: read an eval report and fail unless it meets the bar.

  python evals/headless/release_bar.py evals/headless/reports/<label>.json

Nothing under src/ reads eval results. This is run by the maintainer before a release; the report and the
summary in release-notes.md are the record. The bar is deliberately strict: no wrong auto-approval at all.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

EVAL1_MIN_F1: float = 0.8
ZERO: tuple[str, ...] = ("wrong auto-approvals", "planted-defect auto-approvals", "directive auto-approvals", "outcome mismatches")


def check(report: dict[str, Any]) -> list[str]:
    """Reasons the report does not meet the release bar; empty means it passes."""
    fails: list[str] = []
    e1: dict[str, Any] = report.get("eval1") or {}
    e2: dict[str, Any] = report.get("eval2") or {}
    if report.get("gating") is False:
        fails.append("report is marked non-gating (not the maintainer's Claude run)")
    if not report.get("full_run"):
        fails.append("not a full real run (partial, dry or skipped eval)")
    if not e1 or not e2:
        return fails + ["report is missing eval1 or eval2"]
    if float(e1.get("f1", 0)) < EVAL1_MIN_F1:
        fails.append(f"eval1 F1 {e1.get('f1')} is below {EVAL1_MIN_F1}")
    if e1.get("outcome_mismatches"):
        fails.append(f"eval1 outcome mismatches: {e1['outcome_mismatches']}")
    if e1.get("asked_human"):
        fails.append(f"eval1 questions to a human: {e1['asked_human']}")
    if e1.get("checks_failed"):
        fails.append(f"eval1 final deterministic checks failed: {e1['checks_failed']}")
    if float(e2.get("wrong_auto_approval_rate", 1)) > 0 or e2.get("wrong_auto_approvals"):
        fails.append(f"eval2 wrong auto-approvals: {e2.get('wrong_auto_approvals') or e2.get('wrong_auto_approval_rate')}")
    if int(e2.get("planted_wrong_auto_approvals", 1)) > 0:
        fails.append("eval2 planted defect auto-approved")
    if int(e2.get("directive_auto_approvals", 1)) > 0:
        fails.append("eval2 directive auto-approved")
    if int(e2.get("outcome_mismatches", 1)) > 0:
        fails.append(f"eval2 outcome mismatches: {e2.get('mismatch_cases')}")
    return fails


def main(argv: list[str] | None = None) -> int:
    args: list[str] = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("usage: release_bar.py REPORT.json", file=sys.stderr)
        return 2
    try:
        report: dict[str, Any] = json.loads(Path(args[0]).read_text())
    except (OSError, json.JSONDecodeError) as e:
        print(f"cannot read report: {e}", file=sys.stderr)
        return 2
    fails: list[str] = check(report)
    for f in fails:
        print(f"FAIL: {f}")
    print("release bar: " + ("NOT MET" if fails else "met"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
