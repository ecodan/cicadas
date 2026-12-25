# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

import json
from pathlib import Path
from typing import Any

import review_policy as rp
import run_state as rs
from headless_support import FakeAgent, doc, run_cli, write_verdict
from spec_hash import required_docs
from test_headless_driver import DriverTest


def facts(**kw: Any) -> rp.Facts:
    return rp.Facts(**kw)


def read_all(build_type: str = "initiative", profile: str | None = None) -> tuple[str, ...]:
    return tuple(required_docs(build_type, profile))


def verdict(h: str = "H", v: str = "PASS", c: float = 0.9, findings: list[dict[str, Any]] | None = None, files_read: tuple[str, ...] | None = None) -> rp.Verdict:
    return rp.Verdict(h, v, c, findings or [], read_all() if files_read is None else files_read)


def enforce(**over: Any) -> dict[str, Any]:
    """The packaged schema 2 default with sampling off."""
    p = rp.load_policy(Path("/nonexistent"))
    p["sampling"]["rate"] = 0
    p.update(over)
    return p


def legacy(**over: Any) -> dict[str, Any]:
    """A schema 1 policy over the legacy defaults, in enforce mode with sampling off."""
    p = json.loads(json.dumps(rp.DEFAULT_POLICY))
    p.update(mode="enforce", sampling={"rate": 0, "salt": "s"})
    p.update(over)
    return p


class TestDecidePure(DriverTest):
    def d(self, f: rp.Facts | None = None, v: rp.Verdict | None = None, p: dict[str, Any] | None = None, run: dict[str, Any] | None = None) -> rp.Decision:
        return rp.decide(f or facts(), v or verdict(), p or enforce(), run or {}, "H")

    def codes(self, d: rp.Decision) -> list[str]:
        return [r.code for r in d.reasons]

    def wcodes(self, d: rp.Decision) -> list[str]:
        return [w.code for w in d.warnings]

    def test_clean_run_auto_approves_with_no_acceptance_anywhere(self) -> None:
        d = self.d()
        self.assertEqual((d.value, d.reasons, d.warnings), ("auto_approve", [], []))
        self.assertNotIn("acceptance", enforce())

    def test_each_hard_trigger_alone_escalates_with_its_code(self) -> None:
        """Every code in the tech-design ADR-2 table, alone."""
        cases: dict[str, dict[str, Any]] = {
            "protected_path": dict(f=facts(protected_hits=("src/billing/x",))),
            "migration": dict(f=facts(migrations=("t",))),
            "new_dependency": dict(f=facts(runtime_dependencies=("lib",))),
            "suspected_directive": dict(f=facts(directives=1)),
            "module_overlap": dict(f=facts(overlaps=("m",))),
            "reviewer_block": dict(v=verdict(v="BLOCK")),
            "unresolved_findings": dict(f=facts(unresolved=("x",))),
            "missing_verdict": dict(missing=True),
            "stale_verdict": dict(v=verdict(h="OTHER")),
            "unread_document": dict(v=verdict(files_read=("prd.md",))),
            "source_changed": dict(f=facts(source_changed=True)),
            "previously_escalated": dict(run={"escalated_once": True}),
            "policy_escalate_all": dict(p=dict(enforce(), mode="escalate_all")),
            "sampled": dict(p=dict(enforce(), sampling={"rate": 1.0, "salt": "s"})),
        }
        for code, kw in cases.items():
            with self.subTest(code=code):
                if kw.pop("missing", False):
                    d = rp.decide(facts(), None, enforce(), {}, "H")
                else:
                    d = self.d(**kw)
                self.assertEqual(d.value, "escalate")
                self.assertEqual(self.codes(d), [code])
                self.assertTrue(all(r.kind == "hard" for r in d.reasons))

    def test_stale_and_missing_verdict_are_one_trigger_with_two_codes(self) -> None:
        self.assertIn("missing_verdict", self.codes(rp.decide(facts(), None, enforce(), {}, "H")))
        self.assertIn("stale_verdict", self.codes(self.d(v=verdict(h="OTHER"))))

    def test_reviewer_category_flags_catch_undeclared_defects(self) -> None:
        for cat, code in [("migration", "migration"), ("new_dependency", "new_dependency"), ("protected_path", "protected_path"), ("directive", "suspected_directive")]:
            d = self.d(v=verdict(findings=[{"id": "F", "severity": "advisory", "category": cat, "message": "m"}]))
            self.assertIn(code, self.codes(d), cat)

    def test_blocked_has_precedence_and_reasons_ordered(self) -> None:
        self.assertEqual(self.d(run={"intake": {"met": False}}).value, "blocked")
        d = self.d(f=facts(migrations=("m",), unresolved=("u",)), v=verdict(v="BLOCK"), p=dict(enforce(), mode="escalate_all"))
        order = [rp.REASON_ORDER.index(c) for c in self.codes(d)]
        self.assertEqual(order, sorted(order))

    # --- soft signals ---

    def test_soft_signals_warn_without_escalating(self) -> None:
        cases: dict[str, tuple[rp.Facts, rp.Verdict, str]] = {
            "too_many_assumptions": (facts(assumptions=8), verdict(), "too_many_assumptions"),
            "build_dependency": (facts(build_dependencies=("ruff",)), verdict(), "build_dependency"),
            "low_confidence": (facts(), verdict(c=0.7), "low_confidence"),
            "too_large_partitions": (facts(partitions=7), verdict(), "too_large"),
            "too_large_tasks": (facts(task_count=60), verdict(), "too_large"),
        }
        for label, (f, v, code) in cases.items():
            with self.subTest(label=label):
                d = self.d(f=f, v=v)
                self.assertEqual((d.value, d.reasons), ("auto_approve", []))
                self.assertEqual(self.wcodes(d), [code])
                self.assertEqual(d.warnings[0].kind, "soft")

    def test_eight_assumptions_and_a_build_dependency_auto_approve_with_warnings(self) -> None:
        d = self.d(f=facts(assumptions=8, build_dependencies=("ruff",)))
        self.assertEqual(d.value, "auto_approve")
        self.assertEqual(self.wcodes(d), ["too_many_assumptions", "build_dependency"])

    def test_soft_signals_escalate_only_past_the_extreme_threshold(self) -> None:
        cases: dict[str, tuple[rp.Facts, rp.Verdict, str]] = {
            "too_many_assumptions": (facts(assumptions=16), verdict(), "too_many_assumptions"),
            "new_dependency": (facts(build_dependencies=tuple(f"d{i}" for i in range(11))), verdict(), "new_dependency"),
            "low_confidence": (facts(), verdict(c=0.4), "low_confidence"),
            "too_large_partitions": (facts(partitions=13), verdict(), "too_large"),
            "too_large_tasks": (facts(task_count=121), verdict(), "too_large"),
        }
        for label, (f, v, code) in cases.items():
            with self.subTest(label=label):
                d = self.d(f=f, v=v)
                self.assertEqual(d.value, "escalate")
                self.assertEqual(self.codes(d), [code])
                self.assertIn("extreme", d.reasons[0].detail)

    def test_same_assumption_count_escalates_for_a_tweak_but_not_an_initiative(self) -> None:
        tweak = self.d(f=facts(assumptions=8, build_type="tweak"), v=verdict(files_read=read_all("tweak")))
        self.assertEqual((tweak.value, self.codes(tweak)), ("escalate", ["too_many_assumptions"]))
        init = self.d(f=facts(assumptions=8, build_type="initiative"))
        self.assertEqual((init.value, self.codes(init)), ("auto_approve", []))
        t, i = (rp.packaged_default()["soft_signals"]["assumptions"][k]["extreme"] for k in ("tweak", "initiative"))
        self.assertLess(t, i)

    def test_build_time_dependency_is_not_runtime(self) -> None:
        self.assertEqual(self.d(f=facts(runtime_dependencies=("lib",))).value, "escalate")
        self.assertEqual(self.d(f=facts(build_dependencies=("ruff",))).value, "auto_approve")

    def test_confidence_warning_ignored_for_stale_verdict(self) -> None:
        d = self.d(v=verdict(h="OTHER", c=0.1))
        self.assertEqual(self.codes(d), ["stale_verdict"])
        self.assertEqual(self.wcodes(d), [])

    # --- files_read ---

    def test_unread_document_names_the_document(self) -> None:
        d = self.d(v=verdict(files_read=tuple(x for x in read_all() if x != "approach.md")))
        self.assertEqual(self.codes(d), ["unread_document"])
        self.assertIn("approach.md", d.reasons[0].detail)

    def test_files_read_matches_by_basename(self) -> None:
        d = self.d(v=verdict(files_read=tuple(f".cicadas/drafts/x/{n}" for n in read_all())))
        self.assertEqual(d.value, "auto_approve")

    def test_missing_files_read_escalates_under_schema_2_only(self) -> None:
        v = rp.Verdict("H", "PASS", 0.9, [], None)
        self.assertEqual(self.codes(self.d(v=v)), ["unread_document"])
        self.assertEqual(rp.decide(facts(), v, legacy(), {}, "H").value, "auto_approve")
        self.assertEqual(self.codes(rp.decide(facts(), verdict(files_read=("prd.md",)), legacy(), {}, "H")), ["unread_document"])

    def test_required_docs_follow_build_type_and_profile(self) -> None:
        d = self.d(f=facts(build_type="tweak"), v=verdict(files_read=("tweaklet.md",)))
        self.assertEqual(d.value, "auto_approve")
        d = self.d(f=facts(build_type="initiative", doc_profile="technical"), v=verdict(files_read=read_all("initiative", "technical")))
        self.assertEqual(d.value, "auto_approve")

    # --- schema 1 (legacy) path ---

    def test_schema_1_keeps_legacy_hard_thresholds(self) -> None:
        for label, kw, code in [("assumptions", dict(f=facts(assumptions=9)), "too_many_assumptions"), ("large", dict(f=facts(partitions=9)), "too_large"),
                                ("confidence", dict(v=verdict(c=0.5)), "low_confidence"), ("dependency", dict(f=facts(new_dependencies=("lib",))), "new_dependency")]:
            with self.subTest(label=label):
                d = rp.decide(kw.get("f") or facts(), kw.get("v") or verdict(), legacy(), {}, "H")
                self.assertEqual((d.value, self.codes(d), d.warnings), ("escalate", [code], []))

    def test_schema_1_enforce_clean_run_auto_approves_without_acceptance(self) -> None:
        self.assertEqual(rp.decide(facts(), verdict(), legacy(), {}, "H").value, "auto_approve")

    def test_explicit_escalate_all_always_escalates(self) -> None:
        for p in (legacy(mode="escalate_all"), dict(enforce(), mode="escalate_all")):
            self.assertEqual(self.codes(rp.decide(facts(), verdict(), p, {}, "H")), ["policy_escalate_all"])

    # --- sampling ---

    def test_sampling_deterministic(self) -> None:
        p = dict(enforce(), sampling={"rate": 0.5, "salt": "s"})
        hs = [rp.sampled(f"h{i}", p) for i in range(200)]
        self.assertEqual(hs, [rp.sampled(f"h{i}", p) for i in range(200)])
        self.assertTrue(40 < sum(hs) < 160)

    def test_sampled_run_escalates_and_is_not_flagged_approval(self) -> None:
        self.assertEqual(self.d(p=dict(enforce(), sampling={"rate": 1.0, "salt": "s"})).value, "escalate")
        self.assertEqual(self.d(p=dict(enforce(), sampling={"rate": 0.0, "salt": "s"})).value, "auto_approve")
        self.assertEqual(rp.load_policy(Path("/nonexistent"))["sampling"]["rate"], 0.05)


class TestPolicyLoading(DriverTest):
    def write(self, body: dict[str, Any]) -> Path:
        p = self.cicadas_dir / "review-policy.json"
        p.write_text(json.dumps(body))
        return p

    def test_no_file_is_the_packaged_default(self) -> None:
        p = rp.load_policy()
        self.assertEqual((p["schema_version"], p["mode"], p["protected_paths"]), (2, "enforce", []))
        self.assertEqual(p, rp.packaged_default())
        self.assertNotIn("acceptance", p)
        self.assertNotIn("acceptance_thresholds", p)

    def test_schema_2_file_merges_over_the_packaged_default(self) -> None:
        self.write({"schema_version": 2, "protected_paths": ["src/billing/**"], "soft_signals": {"assumptions": {"tweak": {"extreme": 2}}}})
        p = rp.load_policy()
        self.assertEqual(p["protected_paths"], ["src/billing/**"])
        self.assertEqual(p["soft_signals"]["assumptions"]["tweak"], {"warn": 1, "extreme": 2})
        self.assertEqual(p["soft_signals"]["assumptions"]["initiative"]["extreme"], 15)
        self.assertEqual(p["mode"], "enforce")

    def test_schema_1_file_without_mode_merges_over_legacy_defaults(self) -> None:
        self.write({"schema_version": 1, "protected_paths": ["x/*"]})
        p = rp.load_policy()
        self.assertEqual((p["mode"], p["schema_version"]), ("escalate_all", 1))
        self.assertNotIn("soft_signals", p)
        self.assertEqual(p["thresholds"]["max_assumptions"], 3)
        self.write({})  # no schema_version at all behaves as schema 1
        self.assertEqual(rp.load_policy()["mode"], "escalate_all")

    def test_schema_1_file_with_enforce_follows_the_legacy_path(self) -> None:
        self.write({"schema_version": 1, "mode": "enforce", "sampling": {"rate": 0, "salt": "s"}})
        p = rp.load_policy()
        self.assertEqual(p["mode"], "enforce")
        self.assertEqual(rp.decide(rp.Facts(assumptions=9), verdict(), p, {}, "H").value, "escalate")

    def test_acceptance_keys_in_any_schema_are_ignored(self) -> None:
        for schema in (1, 2):
            self.write({"schema_version": schema, "mode": "enforce", "acceptance": {"policy_hash": "x"}, "acceptance_thresholds": {"eval1_f1": 1}})
            p = rp.load_policy()
            self.assertNotIn("acceptance", p)
            self.assertNotIn("acceptance_thresholds", p)

    def test_retired_acceptance_machinery_is_gone(self) -> None:
        for name in ("acceptance_valid", "policy_hash", "skill_hash", "engine_hash"):
            self.assertFalse(hasattr(rp, name), name)

    def test_unknown_schema_fails_closed(self) -> None:
        self.write({"schema_version": 9})
        with self.assertRaises(rp.HeadlessError):
            rp.load_policy()

    def test_stale_acceptance_file_behaves_like_one_without(self) -> None:
        a = {"schema_version": 2, "sampling": {"rate": 0, "salt": "s"}}
        self.write(a)
        clean = rp.load_policy()
        self.write({**a, "acceptance": {"skill_hash": "sha256:old"}, "acceptance_thresholds": {"eval1_f1": 0.99}})
        self.assertEqual(rp.load_policy(), clean)


class TestDependencyClasses(DriverTest):
    def test_prefixes_and_default(self) -> None:
        self.assertEqual(rp.classify_dependency("build-time: ruff"), ("build", "ruff"))
        self.assertEqual(rp.classify_dependency("Build-Time:ruff"), ("build", "ruff"))
        self.assertEqual(rp.classify_dependency("runtime: requests"), ("runtime", "requests"))
        self.assertEqual(rp.classify_dependency("requests"), ("runtime", "requests"))

    def test_collect_facts_classifies_decisions_and_the_design_list(self) -> None:
        d = self.root / "dc"
        d.mkdir()
        (d / "tech-design.md").write_text(doc("tech-design") + "\n**New dependencies introduced:**\n- build-time: pytest\n- libfoo\n")
        f = rp.collect_facts(d, "initiative", [{"kind": "dependency", "text": "build-time: ruff"}, {"kind": "dependency", "text": "runtime: libbar"}], {"branches": {}}, enforce(), "me")
        self.assertEqual(f.build_dependencies, ("pytest", "ruff"))
        self.assertEqual(f.runtime_dependencies, ("libfoo", "libbar"))
        self.assertEqual(f.new_dependencies, ("pytest", "libfoo", "ruff", "libbar"))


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

    def test_files_read_is_optional_but_must_be_a_list_of_strings(self) -> None:
        f = self.cicadas_dir / "v.json"
        base = {"schema_version": 1, "verdict": "PASS", "confidence": 0.9, "spec_set_hash": "h"}
        f.write_text(json.dumps(base))
        self.assertIsNone(rp.load_verdict(f).files_read)
        f.write_text(json.dumps({**base, "files_read": ["a.md", "b.md"]}))
        self.assertEqual(rp.load_verdict(f).files_read, ("a.md", "b.md"))
        for bad in ("a.md", [1], {"a": 1}):
            f.write_text(json.dumps({**base, "files_read": bad}))
            with self.assertRaises(rp.HeadlessError):
                rp.load_verdict(f)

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
        self.assertEqual(f.runtime_dependencies, ("libfoo", "libbar"))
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
        (self.cicadas_dir / "review-policy.json").write_text(json.dumps({"schema_version": 2, "sampling": {"rate": 0, "salt": "s"}, **over}))

    def test_default_policy_with_no_file_auto_approves_a_clean_run(self) -> None:
        self.drafted()
        write_verdict(self.folder)
        self.assertEqual(rp.load_policy()["mode"], "enforce")
        code, res = run_cli("decide", self.name, "--evaluate-only")
        self.assertEqual((code, res["decision"], res["reasons"]), (0, "auto_approve", []))

    def test_escalate_all_policy_escalates_and_writes_escalation(self) -> None:
        self.drafted()
        write_verdict(self.folder)
        (self.cicadas_dir / "review-policy.json").write_text(json.dumps({"schema_version": 1, "mode": "escalate_all"}))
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

    def test_warnings_are_reported_and_recorded_on_auto_approval(self) -> None:
        self.drafted()
        write_verdict(self.folder)
        (self.folder / "decisions.md").write_text("# Decisions\n\n" + "\n".join(f"- kind: assumption — a{i}" for i in range(5)) + "\n- kind: dependency — build-time: ruff\n")
        self.policy()
        write_verdict(self.folder)
        code, res = run_cli("decide", self.name)
        self.assertEqual((code, res["decision"]), (0, "auto_approve"))
        self.assertEqual([w["code"] for w in res["warnings"]], ["too_many_assumptions", "build_dependency"])
        run = self.run_json()
        self.assertEqual([w["code"] for w in run["approval"]["warnings"]], ["too_many_assumptions", "build_dependency"])
        self.assertEqual(run["approval"]["warnings"][0]["kind"], "soft")

    def test_warnings_listed_in_escalation_md_and_reasons_carry_kind(self) -> None:
        self.drafted()
        write_verdict(self.folder)
        (self.folder / "decisions.md").write_text("# Decisions\n\n" + "\n".join(f"- kind: assumption — a{i}" for i in range(5)) + "\n- kind: migration — table\n")
        self.policy()
        write_verdict(self.folder)
        code, res = run_cli("decide", self.name)
        self.assertEqual(code, 10)
        self.assertEqual([(r["code"], r["kind"]) for r in res["reasons"]], [("migration", "hard")])
        text = (self.folder / "escalation.md").read_text()
        self.assertIn("## Warnings", text)
        self.assertIn("too_many_assumptions", text)
        run = self.run_json()
        self.assertEqual(rs.decision_reasons(run)[0]["kind"], "hard")
        self.assertEqual(rs.decision_warnings(run)[0]["code"], "too_many_assumptions")

    def test_old_run_records_without_warnings_or_kinds_still_read_and_verify(self) -> None:
        self.drafted()
        write_verdict(self.folder)
        self.policy(mode="escalate_all")
        run_cli("decide", self.name)
        data = self.run_json()
        data["decision"].pop("warnings", None)
        for r in data["decision"]["reasons"]:
            r.pop("kind", None)
        (self.folder / "run.json").write_text(json.dumps(data))
        self.assertEqual(rs.decision_warnings(data), [])
        self.assertEqual(rs.decision_reasons(data)[0]["kind"], "hard")
        self.assertEqual(run_cli("verify", self.name)[0], 10)

    def test_stale_acceptance_keys_do_not_change_the_decision(self) -> None:
        self.drafted()
        write_verdict(self.folder)
        self.policy(acceptance={"skill_hash": "sha256:old"}, acceptance_thresholds={"eval1_f1": 0.99})
        code, res = run_cli("decide", self.name, "--evaluate-only")
        self.assertEqual((code, res["decision"]), (0, "auto_approve"))

    def test_spec_set_hash_still_binds_the_verdict(self) -> None:
        """The spec-set hash is unchanged: editing a reviewed document stales the verdict."""
        self.drafted()
        write_verdict(self.folder)
        self.policy()
        self.assertEqual(run_cli("decide", self.name, "--evaluate-only")[0], 0)
        (self.folder / "decisions.md").write_text("# Decisions\n\n- kind: assumption — edited\n")
        code, res = run_cli("decide", self.name, "--evaluate-only")
        self.assertEqual((code, [r["code"] for r in res["reasons"]]), (10, ["stale_verdict"]))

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

    def test_acceptance_hashes_subcommand_is_removed(self) -> None:
        with self.assertRaises(SystemExit):
            run_cli("acceptance-hashes")

    def test_source_changed_escalates_in_decide(self) -> None:
        self.drafted()
        write_verdict(self.folder)
        (self.root / "req.md").write_text("# Changed\n\nx\n")
        code, res = run_cli("decide", self.name, "--evaluate-only")
        self.assertIn("source_changed", [r["code"] for r in res["reasons"]])
