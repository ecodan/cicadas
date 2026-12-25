# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

import io
import json
import os
from contextlib import redirect_stdout
from typing import Any

import kickoff
import run_state as rs
from headless_support import FakeAgent, run_cli, write_verdict
from test_headless_driver import DriverTest


class ApprovalTest(DriverTest):
    def drafted(self, **kw: str) -> None:
        self.start(**kw)
        FakeAgent(self.folder, self.name).drive()
        write_verdict(self.folder)

    def escalate(self) -> None:
        self.drafted()
        self.write_escalate_all_policy()
        self.assertEqual(run_cli("decide", self.name)[0], 10)

    def registry(self) -> dict[str, Any]:
        return json.loads((self.cicadas_dir / "registry.json").read_text())

    def write_enforce_policy(self) -> None:
        """A schema 2 project policy: the packaged default with sampling off, so a clean run auto-approves."""
        (self.cicadas_dir / "review-policy.json").write_text(json.dumps({"schema_version": 2, "sampling": {"rate": 0, "salt": "s"}}))

    def write_escalate_all_policy(self) -> None:
        """A schema 1 project policy in escalate_all mode: every run waits for a human."""
        (self.cicadas_dir / "review-policy.json").write_text(json.dumps({"schema_version": 1, "mode": "escalate_all"}))


class TestKickoffGate(ApprovalTest):
    def kick(self) -> int:
        buf = io.StringIO()
        try:
            with redirect_stdout(buf):
                kickoff.kickoff(self.name, "intent")
        except SystemExit as e:
            return int(e.code or 0)
        return 0

    def test_refuses_without_approval(self) -> None:
        self.drafted()
        self.assertEqual(self.kick(), 1)
        self.assertNotIn(self.name, self.registry()["initiatives"])
        self.assertTrue(self.folder.exists())

    def test_deleting_run_json_does_not_bypass_when_flag_set(self) -> None:
        self.drafted()
        (self.folder / "run.json").unlink()
        self.assertEqual(self.kick(), 1)  # emergence-config headless=true still gates

    def test_env_and_policy_switches_gate_plain_initiatives(self) -> None:
        plain = self.cicadas_dir / "drafts" / "plain"
        plain.mkdir()
        os.environ["CICADAS_REQUIRE_APPROVAL"] = "1"
        try:
            self.assertTrue(rs.approval_required("plain"))
        finally:
            del os.environ["CICADAS_REQUIRE_APPROVAL"]
        self.assertFalse(rs.approval_required("plain"))
        (self.cicadas_dir / "review-policy.json").write_text(json.dumps({"gate_all_kickoffs": True}))
        self.assertTrue(rs.approval_required("plain"))
        (self.cicadas_dir / "review-policy.json").write_text("{broken")
        self.assertTrue(rs.approval_required("plain"))  # unreadable policy fails closed

    def test_interactive_kickoff_unchanged(self) -> None:
        (self.cicadas_dir / "drafts" / "plain").mkdir()
        buf = io.StringIO()
        with redirect_stdout(buf):
            kickoff.kickoff("plain", "i")
        self.assertIn("plain", self.registry()["initiatives"])

    def test_hash_mismatch_after_approval_refused(self) -> None:
        self.escalate()
        run_cli("approve", self.name)
        (self.folder / "tasks.md").write_text((self.folder / "tasks.md").read_text() + "\nedit\n")
        check = rs.approval_valid(self.name)
        self.assertEqual((check.ok, check.code), (False, "hash_mismatch"))
        self.assertEqual(self.kick(), 1)

    def test_corrupt_state_refused(self) -> None:
        self.drafted()
        (self.folder / "run.json").write_text("{x")
        self.assertEqual(rs.approval_valid(self.name).code, "state_unreadable")
        self.assertEqual(self.kick(), 1)


class TestApproveResume(ApprovalTest):
    def test_approve_then_resume_kicks_off(self) -> None:
        self.escalate()
        code, res = run_cli("approve", self.name, "--by", "ci-approver")
        self.assertEqual((code, res["by"]), (0, "ci-approver"))
        self.assertEqual(self.run_json()["approval"]["path"], "human")
        code, res = run_cli("resume", self.name)
        self.assertEqual((code, res["phase"]), (0, "kicked_off"))
        self.assertIn(self.name, self.registry()["initiatives"])
        self.assertTrue((self.cicadas_dir / "active" / self.name / "run.json").exists())
        self.assertFalse(self.folder.exists())
        self.assertEqual(run_cli("verify", self.name)[0], 0)
        events = [json.loads(line)["type"] for line in (self.cicadas_dir / "active" / self.name / "events.jsonl").read_text().splitlines()]
        for t in ("headless.started", "headless.escalated", "headless.approved", "initiative.kicked_off"):
            self.assertIn(t, events)

    def test_approve_requires_needs_review(self) -> None:
        self.drafted()
        code, res = run_cli("approve", self.name)
        self.assertEqual((code, res["error"]["code"]), (1, "wrong_phase"))

    def test_approver_allowlist(self) -> None:
        self.escalate()
        gp = self.root / "g.json"
        gp.write_text(json.dumps({"headless": {"approvers": ["alice"]}}))
        os.environ["CICADAS_GLOBAL_CONFIG"] = str(gp)
        try:
            self.assertEqual(run_cli("approve", self.name)[1]["error"]["code"], "approver_not_allowed")
            self.assertEqual(run_cli("approve", self.name, "--by", "mallory")[1]["error"]["code"], "approver_not_allowed")
            self.assertEqual(run_cli("approve", self.name, "--by", "alice")[0], 0)
        finally:
            del os.environ["CICADAS_GLOBAL_CONFIG"]

    def test_feedback_resume_revise_and_second_review(self) -> None:
        self.escalate()
        self.assertEqual(run_cli("resume", self.name)[0], 10)  # no feedback yet; no state change
        self.assertEqual(self.run_json()["phase"], "needs_review")
        fb = self.folder / "feedback" / "round-1"
        fb.mkdir(parents=True)
        (fb / "a.md").write_text("tighten FR-1")
        code, res = run_cli("resume", self.name)
        self.assertEqual((code, res["next_step"]), (0, "revise"))
        self.assertEqual(self.run_json()["phase"], "revising")
        self.assertIn("feedback/round-1/a.md", run_cli("next", self.name)[1]["inputs"][0])
        (self.folder / "decisions.md").write_text("# Decisions\n\n- kind: assumption — tightened\n")
        self.assertEqual(run_cli("check", self.name)[0], 0)
        self.assertEqual(self.run_json()["phase"], "drafted")
        write_verdict(self.folder)
        code, res = run_cli("decide", self.name)
        self.assertEqual(code, 10)
        self.assertIn("previously_escalated", [r["code"] for r in res["reasons"]])
        fb2 = self.folder / "feedback" / "round-2"
        fb2.mkdir()
        (fb2 / "b.md").write_text("more")
        self.assertEqual(run_cli("resume", self.name)[0], 0)
        self.assertEqual([r["n"] for r in self.run_json()["feedback_rounds"]], [1, 2])

    def test_blocked_resume_with_answers_reissues_intake(self) -> None:
        self.start()
        src = self.run_json()["source"]["sha256"]
        from headless_support import intake
        (self.folder / "intake.json").write_text(json.dumps(intake(src, fail=("states-a-goal",))))
        self.assertEqual(run_cli("check", self.name)[0], 20)
        self.assertEqual(run_cli("resume", self.name)[0], 20)  # no answers: no change
        self.assertEqual(self.run_json()["phase"], "blocked")
        (self.folder / "answers.md").write_text("1. The goal is X.")
        code, res = run_cli("resume", self.name)
        self.assertEqual((code, res["next_step"]), (0, "intake"))
        self.assertTrue((self.folder / "feedback" / "round-1" / "answers.md").exists())
        nxt = run_cli("next", self.name)[1]
        self.assertEqual(nxt["step"], "intake")
        self.assertIn(".cicadas/drafts/demo/answers.md", nxt["inputs"])
        (self.folder / "intake.json").write_text(json.dumps(intake(src)))
        self.assertEqual(run_cli("check", self.name)[0], 0)

    def test_abandon_exit_1_and_verify(self) -> None:
        self.escalate()
        code, res = run_cli("escalate", self.name, "--reason", "no", "--abandon")
        self.assertEqual((code, res["outcome"]), (1, "abandoned"))
        self.assertEqual(run_cli("verify", self.name)[1]["error"]["code"], "run_incomplete")

    def test_status_shows_headless_line(self) -> None:
        self.escalate()
        import status
        buf = io.StringIO()
        reg = self.registry()
        reg["initiatives"][self.name] = {"intent": "i", "owner": "o", "signals": [], "created_at": "x"}
        (self.cicadas_dir / "registry.json").write_text(json.dumps(reg))
        with redirect_stdout(buf):
            status.show_status()
        self.assertIn("Headless: needs_review (in progress)", buf.getvalue())


class TestAutoPath(ApprovalTest):
    def test_enforce_default_auto_approves_and_kicks_off(self) -> None:
        self.drafted()
        self.write_enforce_policy()
        code, res = run_cli("decide", self.name)
        self.assertEqual((code, res["decision"], res["kicked_off"]), (0, "auto_approve", True))
        self.assertEqual(self.run_json()["approval"]["path"], "auto")
        self.assertEqual(run_cli("verify", self.name)[0], 0)

    def test_stale_acceptance_keys_are_ignored(self) -> None:
        """Policy files written before runtime acceptance was removed still load and behave like files without the keys."""
        self.drafted()
        (self.cicadas_dir / "review-policy.json").write_text(json.dumps({
            "schema_version": 2, "sampling": {"rate": 0, "salt": "s"}, "acceptance_thresholds": {"eval1_f1": 0.99},
            "acceptance": {"policy_hash": "sha256:old", "skill_hash": "sha256:old", "engine_hash": "sha256:old"}}))
        code, res = run_cli("decide", self.name)
        self.assertEqual((code, res["decision"]), (0, "auto_approve"))
