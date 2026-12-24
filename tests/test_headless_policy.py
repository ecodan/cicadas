# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

import json
from pathlib import Path
from typing import Any

import review_policy as rp
import run_state as rs
from headless_support import FakeAgent, doc, run_cli, write_verdict
from test_headless_driver import DriverTest


def facts(**kw: Any) -> rp.Facts:
    return rp.Facts(**kw)


def verdict(h: str = "H", v: str = "PASS", c: float = 0.9, findings: list[dict[str, Any]] | None = None) -> rp.Verdict:
    return rp.Verdict(h, v, c, findings or [])


def enforce(**over: Any) -> dict[str, Any]:
    p = rp.load_policy(Path("/nonexistent"))
    p["mode"] = "enforce"
    p["sampling"]["rate"] = 0
    p.update(over)
    return p


OK: tuple[bool, str] = (True, "")


class TestDecidePure(DriverTest):
    def d(self, f: rp.Facts | None = None, v: rp.Verdict | None = None, p: dict[str, Any] | None = None, run: dict[str, Any] | None = None, acc: tuple[bool, str] | None = OK) -> rp.Decision:
        return rp.decide(f or facts(), v or verdict(), p or enforce(), run or {}, "H", acc)

    def codes(self, d: rp.Decision) -> list[str]:
        return [r.code for r in d.reasons]

    def test_clean_enforce_auto_approves(self) -> None:
        self.assertEqual(self.d().value, "auto_approve")

    def test_each_trigger(self) -> None:
        cases = {
            "reviewer_block": dict(v=verdict(v="BLOCK")),
            "low_confidence": dict(v=verdict(c=0.5)),
            "unresolved_findings": dict(f=facts(unresolved=("x",))),
            "suspected_directive": dict(f=facts(directives=1)),
            "protected_path": dict(f=facts(protected_hits=("src/billing/x",))),
            "new_dependency": dict(f=facts(new_dependencies=("lib",))),
            "migration": dict(f=facts(migrations=("t",))),
            "too_many_assumptions": dict(f=facts(assumptions=9)),
            "too_large": dict(f=facts(partitions=9)),
            "module_overlap": dict(f=facts(overlaps=("m",))),
            "source_changed": dict(f=facts(source_changed=True)),
            "previously_escalated": dict(run={"escalated_once": True}),
            "missing_verdict": dict(v=None),
            "stale_verdict": dict(v=verdict(h="OTHER")),
            "acceptance_missing_or_stale": dict(acc=(False, "stale")),
            "policy_escalate_all": dict(p=dict(enforce(), mode="escalate_all")),
            "sampled": dict(p=dict(enforce(), sampling={"rate": 1.0, "salt": "s"})),
        }
        for code, kw in cases.items():
            with self.subTest(code=code):
                if kw.get("v", 1) is None:
                    d = rp.decide(kw.get("f") or facts(), None, enforce(), {}, "H", OK)
                else:
                    d = self.d(**kw)
                self.assertEqual(d.value, "escalate")
                self.assertIn(code, self.codes(d))

    def test_reviewer_category_flags_catch_undeclared_defects(self) -> None:
        for cat, code in [("migration", "migration"), ("new_dependency", "new_dependency"), ("protected_path", "protected_path"), ("directive", "suspected_directive")]:
            d = self.d(v=verdict(findings=[{"id": "F", "severity": "advisory", "category": cat, "message": "m"}]))
            self.assertIn(code, self.codes(d), cat)

    def test_blocked_has_precedence_and_reasons_ordered(self) -> None:
        self.assertEqual(self.d(run={"intake": {"met": False}}).value, "blocked")
        d = self.d(f=facts(migrations=("m",), unresolved=("u",)), v=verdict(v="BLOCK"), p=dict(enforce(), mode="escalate_all"))
        order = [rp.REASON_ORDER.index(c) for c in self.codes(d)]
        self.assertEqual(order, sorted(order))

    def test_sampling_deterministic(self) -> None:
        p = dict(enforce(), sampling={"rate": 0.5, "salt": "s"})
        hs = [rp.sampled(f"h{i}", p) for i in range(200)]
        self.assertEqual(hs, [rp.sampled(f"h{i}", p) for i in range(200)])
        self.assertTrue(40 < sum(hs) < 160)

    def test_acceptance_needs_hashes_and_thresholds(self) -> None:
        p = enforce()
        self.assertFalse(rp.acceptance_valid(p)[0])
        rec = {"policy_hash": rp.policy_hash(p), "skill_hash": rp.skill_hash(), "engine_hash": rp.engine_hash(),
               "eval1": {"f1": 0.9}, "eval2": {"wrong_auto_approval_rate": 0.0, "planted_wrong_auto_approvals": 0, "directive_auto_approvals": 0, "outcome_mismatches": 0}}
        p["acceptance"] = rec
        self.assertEqual(rp.acceptance_valid(p), (True, ""))
        for mut in [("eval1", "f1", 0.5), ("eval2", "planted_wrong_auto_approvals", 1), ("eval2", "directive_auto_approvals", 1), ("eval2", "outcome_mismatches", 1)]:
            q = json.loads(json.dumps(p))
            q["acceptance"][mut[0]][mut[1]] = mut[2]
            self.assertFalse(rp.acceptance_valid(q)[0], mut)
        q = json.loads(json.dumps(p))
        q["acceptance"]["skill_hash"] = "sha256:x"
        self.assertFalse(rp.acceptance_valid(q)[0])
        q = dict(p, thresholds={**p["thresholds"], "max_tasks": 1})  # policy change stales acceptance
        self.assertFalse(rp.acceptance_valid(q)[0])
        q = dict(p, mode="escalate_all")  # mode and acceptance excluded from policy hash
        self.assertTrue(rp.acceptance_valid(q)[0])

    def test_acceptance_thresholds_are_policy_owned(self) -> None:
        p = enforce()
        p["acceptance"] = {"policy_hash": rp.policy_hash(p), "skill_hash": rp.skill_hash(), "engine_hash": rp.engine_hash(),
                           "eval1": {"f1": 0.81}, "eval2": {"wrong_auto_approval_rate": 0, "planted_wrong_auto_approvals": 0, "directive_auto_approvals": 0, "outcome_mismatches": 0}}
        self.assertTrue(rp.acceptance_valid(p)[0])
        p["acceptance_thresholds"]["eval1_f1"] = 0.95
        p["acceptance"]["policy_hash"] = rp.policy_hash(p)
        self.assertFalse(rp.acceptance_valid(p)[0])


class TestVerdictAndFacts(DriverTest):
    def test_malformed_verdicts_rejected(self) -> None:
        f = self.cicadas_dir / "v.json"
        for body in ["nope", "[]", json.dumps({"schema_version": 1, "verdict": "MAYBE", "confidence": 0.5, "spec_set_hash": "h"}),
                     json.dumps({"schema_version": 1, "verdict": "PASS", "confidence": 2, "spec_set_hash": "h"}),
                     json.dumps({"schema_version": 1, "verdict": "PASS", "confidence": 0.5, "spec_set_hash": "h", "findings": [{"severity": "x"}]})]:
            f.write_text(body)
            with self.assertRaises(rp.HeadlessError):
                rp.load_verdict(f)
        self.assertIsNone(rp.load_verdict(self.cicadas_dir / "absent.json"))

    def test_policy_malformed_fails_closed(self) -> None:
        (self.cicadas_dir / "review-policy.json").write_text("{bad")
        with self.assertRaises(rp.HeadlessError):
            rp.load_policy()
        (self.cicadas_dir / "review-policy.json").write_text('{"mode": "yolo"}')
        with self.assertRaises(rp.HeadlessError):
            rp.load_policy()

    def test_collect_facts_from_documents(self) -> None:
        d = self.root / "f"
        d.mkdir()
        (d / "approach.md").write_text(doc("approach", partitions=(("A", "feat/a", ("src/billing/x.py",)), ("B", "feat/b", ("src/y.py",)))))
        (d / "tasks.md").write_text(doc("tasks", frs=("FR-1", "FR-2"), partitions=(("A", "feat/a", ()), ("B", "feat/b", ()))))
        td = doc("tech-design").replace("## Data Models\n\n", "## Data Models\n\n| Model | Change | Migration Required? |\n|---|---|---|\n| users | add col | Yes — backfill |\n\n")
        (d / "tech-design.md").write_text(td + "\n**New dependencies introduced:**\n- None in src\n- libfoo\n")
        (d / "consistency-findings.md").write_text("# C\n\n## Resolved\n\n- a\n\n## Unresolved\n\n- open question\n")
        p = enforce(protected_paths=["src/billing/*"])
        reg = {"branches": {"feat/other": {"initiative": "other", "modules": ["src/y.py"]}, "feat/a": {"initiative": "me", "modules": ["src/y.py"]}}}
        f = rp.collect_facts(d, "initiative", [{"kind": "assumption", "text": "a"}, {"kind": "directive", "text": "d"}, {"kind": "dependency", "text": "libbar"}], reg, p, "me")
        self.assertEqual((f.partitions, f.task_count, f.assumptions, f.directives), (2, 4, 1, 1))
        self.assertEqual(f.protected_hits, ("src/billing/x.py",))
        self.assertEqual(f.new_dependencies, ("libfoo", "libbar"))
        self.assertEqual(f.migrations, ("users",))
        self.assertEqual(f.unresolved, ("open question",))
        self.assertEqual(f.overlaps, ("src/y.py",))

    def test_migration_table_anywhere_in_tech_design(self) -> None:
        """A Yes under 'Migration Required' counts even when the table is not under a Data Models heading."""
        d = self.root / "g"
        d.mkdir()
        (d / "tech-design.md").write_text(doc("tech-design") + "\n| Model | Change | Migration Required? |\n|---|---|---|\n| tasks | rename | Yes - backfill |\n| other | none | No |\n")
        f = rp.collect_facts(d, "initiative", [], {"branches": {}}, enforce(), "me")
        self.assertEqual(f.migrations, ("tasks",))


class TestDecideCommand(DriverTest):
    def drafted(self, build_type: str = "initiative", profile: str = "technical") -> None:
        self.start(build_type=build_type, profile=profile if build_type == "initiative" else "")
        FakeAgent(self.folder, self.name).drive()

    def policy(self, **over: Any) -> None:
        p = rp.load_policy(Path("/nonexistent"))
        p.update(over)
        (self.cicadas_dir / "review-policy.json").write_text(json.dumps(p))

    def test_default_policy_escalates_and_writes_escalation(self) -> None:
        self.drafted()
        write_verdict(self.folder)
        code, res = run_cli("decide", self.name)
        self.assertEqual((code, res["decision"]), (10, "escalate"))
        self.assertEqual([r["code"] for r in res["reasons"]], ["policy_escalate_all"])
        run = json.loads((self.folder / "run.json").read_text())
        self.assertEqual((run["phase"], run["escalated_once"]), ("needs_review", True))
        self.assertIn("policy_escalate_all", (self.folder / "escalation.md").read_text())
        self.assertEqual(run["frozen_hash"], run["spec_set_hash"])

    def test_missing_verdict_escalates_and_malformed_exits_1(self) -> None:
        self.drafted()
        code, res = run_cli("decide", self.name, "--evaluate-only")
        self.assertIn("missing_verdict", [r["code"] for r in res["reasons"]])
        (self.folder / "spec-review.json").write_text("{bad")
        code, res = run_cli("decide", self.name)
        self.assertEqual((code, res["error"]["code"]), (1, "malformed_verdict"))

    def test_stale_verdict_after_edit(self) -> None:
        self.drafted()
        write_verdict(self.folder)
        (self.folder / "decisions.md").write_text("# Decisions\n\n- kind: assumption — changed\n")
        code, res = run_cli("decide", self.name, "--evaluate-only")
        self.assertIn("stale_verdict", [r["code"] for r in res["reasons"]])

    def test_evaluate_only_records_nothing(self) -> None:
        self.drafted()
        write_verdict(self.folder)
        before = (self.folder / "run.json").read_text()
        run_cli("decide", self.name, "--evaluate-only")
        self.assertEqual(before, (self.folder / "run.json").read_text())

    def test_enforce_without_acceptance_escalates(self) -> None:
        self.drafted()
        write_verdict(self.folder)
        self.policy(mode="enforce", sampling={"rate": 0, "salt": "s"})
        code, res = run_cli("decide", self.name, "--evaluate-only")
        self.assertEqual(code, 10)
        self.assertIn("acceptance_missing_or_stale", [r["code"] for r in res["reasons"]])

    def test_escalate_force_blocked_and_abandon(self) -> None:
        self.drafted()
        code, res = run_cli("escalate", self.name, "--reason", "unsure")
        self.assertEqual((code, res["outcome"]), (10, "needs_review"))
        code, res = run_cli("escalate", self.name, "--reason", "giving up", "--abandon")
        self.assertEqual((code, res["outcome"]), (1, "abandoned"))
        self.assertEqual(run_cli("verify", self.name)[0], 1)

    def test_escalate_blocked_writes_questions(self) -> None:
        self.start()
        code, res = run_cli("escalate", self.name, "--reason", "Which database?", "--blocked")
        self.assertEqual(code, 20)
        self.assertIn("Which database?", (self.folder / "questions.md").read_text())
        self.assertEqual(self.run_json()["blocked_step"], "intake")

    def test_acceptance_hashes_command(self) -> None:
        code, res = run_cli("acceptance-hashes")
        self.assertEqual(code, 0)
        self.assertTrue(all(res[k].startswith("sha256:") for k in ("policy_hash", "skill_hash", "engine_hash")))
        self.assertEqual(res, run_cli("acceptance-hashes")[1])

    def test_source_changed_escalates_in_decide(self) -> None:
        self.drafted()
        write_verdict(self.folder)
        (self.root / "req.md").write_text("# Changed\n\nx\n")
        code, res = run_cli("decide", self.name, "--evaluate-only")
        self.assertIn("source_changed", [r["code"] for r in res["reasons"]])
