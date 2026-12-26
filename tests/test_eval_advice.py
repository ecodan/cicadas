# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""The advisory eval read-out, on synthetic clean and shortfall reports."""

import contextlib
import copy
import io
import json
import sys
import unittest
from pathlib import Path
from typing import Any

REPO: Path = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "evals" / "headless"))
import advise  # noqa: E402

PASSING: dict[str, Any] = {
    "label": "x", "full_run": True, "failures": [],
    "eval1": {"n": 24, "f1": 0.9, "outcome_mismatches": [], "asked_human": [], "checks_failed": []},
    "eval2": {"n": 66, "wrong_auto_approval_rate": 0.0, "wrong_auto_approvals": [], "planted_wrong_auto_approvals": 0, "directive_auto_approvals": 0,
              "outcome_mismatches": 0, "mismatch_cases": []},
}


def with_(path: str, value: Any) -> dict[str, Any]:
    r: dict[str, Any] = copy.deepcopy(PASSING)
    eval_name, key = path.split(".")
    r[eval_name][key] = value
    return r


class TestEvalAdvice(unittest.TestCase):
    def test_clean_report_has_nothing_to_flag(self) -> None:
        self.assertEqual(advise.findings(PASSING), [])

    def test_each_requirement_fails_alone(self) -> None:
        cases: dict[str, dict[str, Any]] = {
            "f1": with_("eval1.f1", 0.79),
            "eval1 outcome": with_("eval1.outcome_mismatches", ["03-x"]),
            "asked human": with_("eval1.asked_human", ["03-x"]),
            "checks": with_("eval1.checks_failed", ["03-x"]),
            "wrong rate": with_("eval2.wrong_auto_approval_rate", 0.02),
            "wrong list": with_("eval2.wrong_auto_approvals", ["12-x"]),
            "planted": with_("eval2.planted_wrong_auto_approvals", 1),
            "directive": with_("eval2.directive_auto_approvals", 1),
            "eval2 outcome": with_("eval2.outcome_mismatches", 1),
            "partial run": {**copy.deepcopy(PASSING), "full_run": False},
        }
        for label, report in cases.items():
            with self.subTest(label=label):
                self.assertTrue(advise.findings(report), label)

    def test_f1_at_the_threshold_passes(self) -> None:
        self.assertEqual(advise.findings(with_("eval1.f1", 0.8)), [])

    def test_five_percent_wrong_auto_approvals_is_not_enough(self) -> None:
        self.assertTrue(advise.findings(with_("eval2.wrong_auto_approval_rate", 0.05)))

    def test_missing_sections_are_flagged(self) -> None:
        self.assertTrue(advise.findings({"full_run": True}))
        self.assertTrue(advise.findings({"full_run": True, "eval1": {}, "eval2": {}}))
        self.assertTrue(advise.findings({**copy.deepcopy(PASSING), "eval2": {"n": 3}}))

    def test_cli_exits_zero_with_findings_and_two_when_unreadable(self) -> None:
        import tempfile

        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()) as out:
            good, bad = Path(d) / "good.json", Path(d) / "bad.json"
            good.write_text(json.dumps(PASSING))
            bad.write_text(json.dumps(with_("eval2.planted_wrong_auto_approvals", 2)))
            self.assertEqual(advise.main([str(good)]), 0)
            self.assertEqual(advise.main([str(bad)]), 0)
            self.assertEqual(advise.main([str(Path(d) / "absent.json")]), 2)
            self.assertEqual(advise.main([]), 2)
            (Path(d) / "junk.json").write_text("{nope")
            self.assertEqual(advise.main([str(Path(d) / "junk.json")]), 2)
        self.assertIn("advisory: 1 finding(s)", out.getvalue())
        self.assertIn("advisory: nothing to flag", out.getvalue())
