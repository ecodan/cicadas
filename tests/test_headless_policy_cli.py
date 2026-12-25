# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""`headless policy show|init|set` and the warnings shown by `status` and `verify`, on real temp projects."""

import contextlib
import io
import json
from pathlib import Path
from typing import Any

import headless
import review_policy as rp
import status
from headless_support import FakeAgent, run_cli, write_verdict
from test_headless_driver import DriverTest

NOTICE: str = "No protected paths are set; set protected_paths for sensitive areas."


class PolicyCliTest(DriverTest):
    @property
    def pfile(self) -> Path:
        return self.cicadas_dir / "review-policy.json"

    def text(self, *argv: str) -> tuple[int, str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code: int = headless.main(list(argv))
        return code, out.getvalue()

    def stored(self) -> dict[str, Any]:
        return json.loads(self.pfile.read_text())


class TestShow(PolicyCliTest):
    def test_no_file_reports_the_default_and_no_acceptance(self) -> None:
        code, res = run_cli("policy", "show")
        self.assertEqual(code, 0)
        self.assertEqual((res["source"], res["mode"], res["profile"], res["schema_version"]), ("default", "enforce", "default", 2))
        self.assertEqual(res["protected_paths"], [])
        self.assertEqual(set(res["soft_signals"]), set(rp.SOFT_SIGNALS))
        self.assertFalse([k for k in res if "accept" in k or "hash" in k])
        self.assertFalse(self.pfile.exists())

    def test_text_output_carries_the_no_protected_paths_notice(self) -> None:
        code, out = self.text("policy", "show")
        self.assertEqual(code, 0)
        self.assertIn(NOTICE, out)
        self.assertNotIn("accept", out.lower())
        self.pfile.write_text(json.dumps({"schema_version": 2, "protected_paths": ["src/billing/**"]}))
        self.assertNotIn(NOTICE, self.text("policy", "show")[1])
        self.assertIn("src/billing/**", self.text("policy", "show")[1])

    def test_build_type_limits_the_thresholds(self) -> None:
        code, res = run_cli("policy", "show", "--build-type", "tweak")
        self.assertEqual(code, 0)
        for signal in rp.SOFT_SIGNALS:
            self.assertEqual(list(res["soft_signals"][signal]), ["tweak"])
        self.assertEqual(res["soft_signals"]["assumptions"]["tweak"]["extreme"], 5)

    def test_unknown_build_type_exits_1(self) -> None:
        code, res = run_cli("policy", "show", "--build-type", "epic")
        self.assertEqual((code, res["error"]["code"]), (1, "unknown_build_type"))

    def test_project_file_is_reported_as_project(self) -> None:
        self.pfile.write_text(json.dumps({"schema_version": 2, "mode": "escalate_all"}))
        res = run_cli("policy", "show")[1]
        self.assertEqual((res["source"], res["mode"]), ("project", "escalate_all"))

    def test_schema_1_file_shows_legacy_thresholds(self) -> None:
        self.pfile.write_text(json.dumps({"schema_version": 1, "mode": "enforce"}))
        res = run_cli("policy", "show")[1]
        self.assertEqual((res["profile"], res["schema_version"]), ("legacy", 1))
        self.assertEqual(res["thresholds"]["max_assumptions"], 3)

    def test_malformed_file_exits_1_naming_the_problem(self) -> None:
        self.pfile.write_text("{bad")
        code, res = run_cli("policy", "show")
        self.assertEqual((code, res["error"]["code"]), (1, "policy_unreadable"))


class TestInit(PolicyCliTest):
    def test_init_default_writes_the_default_profile(self) -> None:
        code, res = run_cli("policy", "init", "--profile", "default")
        self.assertEqual((code, res["profile"]), (0, "default"))
        self.assertEqual(self.stored(), rp.packaged_default())
        self.assertFalse(self.pfile.with_name(self.pfile.name + ".tmp").exists())

    def test_second_init_without_force_exits_1_and_leaves_the_file(self) -> None:
        run_cli("policy", "init", "--profile", "default")
        before = self.pfile.read_bytes()
        code, res = run_cli("policy", "init", "--profile", "escalate_all")
        self.assertEqual((code, res["error"]["code"]), (1, "policy_exists"))
        self.assertEqual(self.pfile.read_bytes(), before)

    def test_force_overwrites_with_the_escalate_all_profile(self) -> None:
        run_cli("policy", "init", "--profile", "default")
        self.assertEqual(run_cli("policy", "init", "--profile", "escalate_all", "--force")[0], 0)
        self.assertEqual((self.stored()["mode"], self.stored()["profile"]), ("escalate_all", "escalate_all"))
        self.assertEqual(rp.load_policy(self.pfile)["mode"], "escalate_all")

    def test_unknown_profile_exits_1_and_writes_nothing(self) -> None:
        code, res = run_cli("policy", "init", "--profile", "yolo")
        self.assertEqual((code, res["error"]["code"]), (1, "unknown_profile"))
        self.assertFalse(self.pfile.exists())

    def test_init_creates_the_directory_if_needed(self) -> None:
        self.assertEqual(run_cli("policy", "init", "--profile", "default")[0], 0)
        self.assertTrue(self.pfile.exists())


class TestSet(PolicyCliTest):
    def test_set_threshold_reports_old_and_new_and_creates_the_file(self) -> None:
        code, res = run_cli("policy", "set", "assumptions.initiative", "12")
        self.assertEqual((code, res["old"], res["new"]), (0, 15, 12))
        self.assertFalse([k for k in res if "accept" in k])
        self.assertEqual(self.stored()["soft_signals"]["assumptions"]["initiative"], {"warn": 3, "extreme": 12})
        self.assertEqual(self.stored()["mode"], "enforce")

    def test_set_warn_level_and_effective_policy(self) -> None:
        run_cli("policy", "set", "tasks.bug.warn", "10")
        self.assertEqual(rp.load_policy(self.pfile)["soft_signals"]["tasks"]["bug"], {"warn": 10, "extreme": 20})

    def test_set_mode_rate_and_protected_paths(self) -> None:
        self.assertEqual(run_cli("policy", "set", "mode", "escalate_all")[1]["new"], "escalate_all")
        res = run_cli("policy", "set", "sampling.rate", "0.25")[1]
        self.assertEqual((res["old"], res["new"]), (0.05, 0.25))
        res = run_cli("policy", "set", "protected_paths", "src/billing/**, db/migrations/**")[1]
        self.assertEqual(res["new"], ["src/billing/**", "db/migrations/**"])
        self.assertEqual(rp.load_policy(self.pfile)["protected_paths"], ["src/billing/**", "db/migrations/**"])
        self.assertEqual(run_cli("policy", "set", "protected_paths", "")[1]["new"], [])

    def test_confidence_takes_a_fraction(self) -> None:
        self.assertEqual(run_cli("policy", "set", "confidence.initiative", "0.3")[1]["new"], 0.3)
        self.assertEqual(run_cli("policy", "set", "confidence.initiative", "1.5")[0], 1)

    def test_bad_keys_and_values_exit_1_and_leave_the_file_byte_identical(self) -> None:
        run_cli("policy", "init", "--profile", "default")
        before = self.pfile.read_bytes()
        cases = [
            ("nonsense", "1", "unknown_key"), ("assumptions", "1", "unknown_key"), ("assumptions.epic", "1", "unknown_key"),
            ("assumptions.tweak.high", "1", "unknown_key"), ("assumptions.initiative", "lots", "invalid_value"),
            ("assumptions.initiative", "-1", "invalid_value"), ("sampling.rate", "2", "invalid_value"), ("mode", "yolo", "invalid_value"),
            ("assumptions.initiative", "2", "invalid_value"), ("confidence.initiative.warn", "0.2", "invalid_value"),
        ]
        for key, value, code in cases:
            with self.subTest(key=key, value=value):
                got, res = run_cli("policy", "set", key, value)
                self.assertEqual((got, res["error"]["code"]), (1, code))
                self.assertEqual(self.pfile.read_bytes(), before)

    def test_a_failed_set_creates_no_file(self) -> None:
        self.assertEqual(run_cli("policy", "set", "assumptions.initiative", "-3")[0], 1)
        self.assertFalse(self.pfile.exists())

    def test_set_refuses_an_unreadable_or_schema_1_file(self) -> None:
        self.pfile.write_text("{bad")
        self.assertEqual(run_cli("policy", "set", "mode", "enforce")[1]["error"]["code"], "policy_unreadable")
        self.assertEqual(self.pfile.read_text(), "{bad")
        body = json.dumps({"schema_version": 1, "mode": "enforce"})
        self.pfile.write_text(body)
        code, res = run_cli("policy", "set", "mode", "escalate_all")
        self.assertEqual((code, res["error"]["code"]), (1, "policy_schema_1"))
        self.assertEqual(self.pfile.read_text(), body)

    def test_set_preserves_other_user_edits(self) -> None:
        self.pfile.write_text(json.dumps({"schema_version": 2, "protected_paths": ["x/**"], "approvers": ["dan"]}))
        run_cli("policy", "set", "tasks.initiative", "80")
        s = self.stored()
        self.assertEqual((s["protected_paths"], s["approvers"]), (["x/**"], ["dan"]))
        self.assertEqual(s["soft_signals"]["tasks"]["initiative"]["extreme"], 80)
        self.assertNotIn("sampling", s)

    def test_no_acceptance_fields_are_ever_written(self) -> None:
        run_cli("policy", "init", "--profile", "default")
        run_cli("policy", "set", "mode", "enforce")
        self.assertFalse([k for k in self.stored() if "accept" in k])


class TestRemovedAndDispatch(PolicyCliTest):
    def test_acceptance_hashes_is_an_unknown_subcommand(self) -> None:
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as cm:
            headless.main(["acceptance-hashes"])
        self.assertEqual(cm.exception.code, 2)

    def test_policy_requires_a_subcommand(self) -> None:
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            headless.main(["policy"])


class TestWarningsInStatusAndVerify(PolicyCliTest):
    def drafted(self, assumptions: int = 5, extra: str = "") -> None:
        self.start()
        FakeAgent(self.folder, self.name).drive()
        lines = "\n".join(f"- kind: assumption — a{i}" for i in range(assumptions))
        (self.folder / "decisions.md").write_text("# Decisions\n\n" + lines + "\n" + extra)
        write_verdict(self.folder)

    def test_verify_and_status_show_warnings_after_an_auto_approval(self) -> None:
        self.pfile.write_text(json.dumps({"schema_version": 2, "sampling": {"rate": 0, "salt": "s"}}))
        self.drafted(extra="- kind: dependency — build-time: ruff\n")
        code, res = run_cli("decide", self.name)
        self.assertEqual((code, res["decision"]), (0, "auto_approve"))
        code, ver = run_cli("verify", self.name)
        self.assertEqual((code, ver["outcome"]), (0, "approved"))
        self.assertEqual([w["code"] for w in ver["warnings"]], ["too_many_assumptions", "build_dependency"])
        self.assertEqual(ver["reasons"], [])
        self.assertIn("2 warnings", status._headless_line(self.cicadas_dir, self.name) or "")

    def test_verify_shows_reasons_and_warnings_when_escalated(self) -> None:
        self.pfile.write_text(json.dumps({"schema_version": 2, "sampling": {"rate": 0, "salt": "s"}}))
        self.drafted(extra="- kind: migration — table\n")
        self.assertEqual(run_cli("decide", self.name)[0], 10)
        code, ver = run_cli("verify", self.name)
        self.assertEqual((code, ver["outcome"]), (10, "needs_review"))
        self.assertEqual([(r["code"], r["kind"]) for r in ver["reasons"]], [("migration", "hard")])
        self.assertEqual([w["code"] for w in ver["warnings"]], ["too_many_assumptions"])
        self.assertIn("1 warning", status._headless_line(self.cicadas_dir, self.name) or "")
        self.assertNotIn("1 warnings", status._headless_line(self.cicadas_dir, self.name) or "")

    def test_status_line_unchanged_without_warnings(self) -> None:
        self.start()
        self.assertEqual(status._headless_line(self.cicadas_dir, self.name), "Headless: drafting (in progress)")
