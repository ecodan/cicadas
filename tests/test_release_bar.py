# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""The maintainer release gate, on synthetic passing and failing eval reports."""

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
import release_bar  # noqa: E402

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


class TestReleaseBar(unittest.TestCase):
    def test_passing_report_meets_the_bar(self) -> None:
        self.assertEqual(release_bar.check(PASSING), [])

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
                self.assertTrue(release_bar.check(report), label)

    def test_non_gating_report_never_meets_the_bar(self) -> None:
        self.assertTrue(release_bar.check({**copy.deepcopy(PASSING), "gating": False}))
        self.assertEqual(release_bar.check({**copy.deepcopy(PASSING), "gating": True}), [])

    def test_f1_at_the_threshold_passes(self) -> None:
        self.assertEqual(release_bar.check(with_("eval1.f1", 0.8)), [])

    def test_five_percent_wrong_auto_approvals_is_not_enough(self) -> None:
        self.assertTrue(release_bar.check(with_("eval2.wrong_auto_approval_rate", 0.05)))

    def test_missing_sections_fail_closed(self) -> None:
        self.assertTrue(release_bar.check({"full_run": True}))
        self.assertTrue(release_bar.check({"full_run": True, "eval1": {}, "eval2": {}}))
        self.assertTrue(release_bar.check({**copy.deepcopy(PASSING), "eval2": {"n": 3}}))

    def test_cli_exit_codes(self) -> None:
        import tempfile

        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()) as out:
            good, bad = Path(d) / "good.json", Path(d) / "bad.json"
            good.write_text(json.dumps(PASSING))
            bad.write_text(json.dumps(with_("eval2.planted_wrong_auto_approvals", 2)))
            self.assertEqual(release_bar.main([str(good)]), 0)
            self.assertEqual(release_bar.main([str(bad)]), 1)
            self.assertEqual(release_bar.main([str(Path(d) / "absent.json")]), 2)
            self.assertEqual(release_bar.main([]), 2)
            (Path(d) / "junk.json").write_text("{nope")
            self.assertEqual(release_bar.main([str(Path(d) / "junk.json")]), 2)
        self.assertIn("release bar: NOT MET", out.getvalue())
