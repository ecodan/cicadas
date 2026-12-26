# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""Advisory read-out of an eval report: list anything that falls short of the reference levels.

  python evals/headless/advise.py evals/headless/reports/<label>.json

The evals are advice for the maintainer, not a gate: they run when the maintainer chooses, with any harness
and model, and nothing under src/ reads their results. This prints findings and exits 0 whatever they are;
it exits 2 only when the report cannot be read.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

REFERENCE_F1: float = 0.8
ZERO: tuple[str, ...] = ("wrong auto-approvals", "planted-defect auto-approvals", "directive auto-approvals", "outcome mismatches")


def findings(report: dict[str, Any]) -> list[str]:
    """What falls short of the reference levels in this report; empty means nothing to flag."""
    found: list[str] = []
    e1: dict[str, Any] = report.get("eval1") or {}
    e2: dict[str, Any] = report.get("eval2") or {}
    if not report.get("full_run"):
        found.append("partial, dry or skipped run: only part of the evals were measured")
    if not e1 or not e2:
        return found + ["report is missing eval1 or eval2"]
    if float(e1.get("f1", 0)) < REFERENCE_F1:
        found.append(f"eval1 F1 {e1.get('f1')} is below the reference {REFERENCE_F1}")
    if e1.get("outcome_mismatches"):
        found.append(f"eval1 outcome mismatches: {e1['outcome_mismatches']}")
    if e1.get("asked_human"):
        found.append(f"eval1 questions to a human: {e1['asked_human']}")
    if e1.get("checks_failed"):
        found.append(f"eval1 final deterministic checks failed: {e1['checks_failed']}")
    if float(e2.get("wrong_auto_approval_rate", 1)) > 0 or e2.get("wrong_auto_approvals"):
        found.append(f"eval2 wrong auto-approvals: {e2.get('wrong_auto_approvals') or e2.get('wrong_auto_approval_rate')}")
    if int(e2.get("planted_wrong_auto_approvals", 1)) > 0:
        found.append("eval2 planted defect auto-approved")
    if int(e2.get("directive_auto_approvals", 1)) > 0:
        found.append("eval2 directive auto-approved")
    if int(e2.get("outcome_mismatches", 1)) > 0:
        found.append(f"eval2 outcome mismatches: {e2.get('mismatch_cases')}")
    return found


def main(argv: list[str] | None = None) -> int:
    args: list[str] = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("usage: advise.py REPORT.json", file=sys.stderr)
        return 2
    try:
        report: dict[str, Any] = json.loads(Path(args[0]).read_text())
    except (OSError, json.JSONDecodeError) as e:
        print(f"cannot read report: {e}", file=sys.stderr)
        return 2
    found: list[str] = findings(report)
    for f in found:
        print(f"NOTE: {f}")
    print(f"advisory: {len(found)} finding(s)" if found else "advisory: nothing to flag")
    return 0


if __name__ == "__main__":
    sys.exit(main())
