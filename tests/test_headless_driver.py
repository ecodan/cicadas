# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

import json
import shutil
import subprocess
from pathlib import Path

import headless_config as hc
import rubric
import run_state as rs
import spec_hash
from base import CicadasTest
from headless_support import FakeAgent, doc, intake, run_cli


class DriverTest(CicadasTest):
    name: str = "demo"

    def setUp(self) -> None:
        super().setUp()
        self.folder: Path = self.cicadas_dir / "drafts" / self.name
        self.folder.mkdir()
        (self.root / "req.md").write_text("# Demo\n\nBuild a thing that does X. Done when X is observable in module m.\n")

    def configure(self, build_type: str = "initiative", profile: str = "technical", extra: tuple[str, ...] = ()) -> None:
        hc.write_presets(self.name, ["headless=true", f"build_type={build_type}", "requirements=req.md", *([f"initiative_profile={profile}"] if profile else []), *extra])

    def start(self, **kw: str) -> dict:
        self.configure(**kw)
        code, res = run_cli("start", self.name)
        self.assertEqual(code, 0, res)
        return res

    def run_json(self) -> dict:
        return json.loads((hc.spec_folder(self.name) / "run.json").read_text())


class TestStart(DriverTest):
    def test_intake_step_states_the_schema_check_accepts(self) -> None:
        """Found by the first real-agent pilot: the agent had to guess the intake.json layout."""
        self.start()
        code, nxt = run_cli("next", self.name)
        self.assertEqual(code, 0)
        schema = nxt["schema"]
        self.assertEqual(schema["source_hash"], nxt["source_sha256"])
        self.assertEqual([c["id"] for c in schema["criteria"]], nxt["checks"])
        filled = {**schema, "met": True, "criteria": [{"id": c["id"], "severity": "blocking", "pass": True, "note": "ok"} for c in schema["criteria"]]}
        (self.folder / "intake.json").write_text(json.dumps(filled))
        self.assertEqual(run_cli("check", self.name)[0], 0)

    def test_tweak_draft_step_warns_about_data_changes(self) -> None:
        """Found by the full Eval 1 run: a stored-field rename was kept as a tweak because it was a few lines."""
        self.start(build_type="tweak", profile="")
        run_cli("next", self.name)
        (self.folder / "intake.json").write_text(json.dumps(intake(json.loads((self.folder / "run.json").read_text())["source"]["sha256"])))
        self.assertEqual(run_cli("check", self.name)[0], 0)
        code, nxt = run_cli("next", self.name)
        self.assertIn("headless scope --type initiative", nxt["note"])

    def test_start_creates_run_and_first_step(self) -> None:
        res = self.start()
        self.assertEqual(res["step"]["step"], "intake")
        self.assertEqual(self.run_json()["phase"], "drafting")
        self.assertEqual(res["documents"], list(spec_hash.TECHNICAL_DOCS))

    def test_start_requires_presets(self) -> None:
        code, res = run_cli("start", self.name)
        self.assertEqual(code, 1)
        self.assertEqual(res["error"]["code"], "invalid_preset")

    def test_live_run_refused_and_restart_after_fail(self) -> None:
        self.start()
        code, res = run_cli("start", self.name)
        self.assertEqual((code, res["error"]["code"]), (1, "run_live"))
        run = rs.load(self.name)
        rs.transition(run, "fail")
        rs.save(run)
        code, res = run_cli("start", self.name)
        self.assertEqual(res["error"]["code"], "run_failed")
        code, _ = run_cli("start", self.name, "--restart")
        self.assertEqual(code, 0)
        self.assertTrue((self.folder / "run.failed.1.json").exists())

    def test_source_missing_empty_outside(self) -> None:
        hc.write_presets(self.name, ["headless=true", "build_type=bug", "requirements=nope.md"])
        self.assertEqual(run_cli("start", self.name)[1]["error"]["code"], "source_missing")
        (self.root / "empty.md").write_text("  \n")
        hc.write_presets(self.name, ["requirements=empty.md"])
        self.assertEqual(run_cli("start", self.name)[1]["error"]["code"], "source_empty")

    def test_corrupt_run_json_fails_closed(self) -> None:
        self.start()
        (self.folder / "run.json").write_text("{nope")
        for sub in ("next", "check", "verify"):
            code, res = run_cli(sub, self.name)
            self.assertEqual(code, 1, sub)
            self.assertEqual(res["error"]["code"], "state_unreadable")


class TestIntake(DriverTest):
    def test_intake_pass_advances(self) -> None:
        self.start()
        src = self.run_json()["source"]["sha256"]
        (self.folder / "intake.json").write_text(json.dumps(intake(src)))
        code, res = run_cli("check", self.name)
        self.assertEqual(code, 0, res)
        self.assertEqual(res["next_step"], "draft:technical-brief.md")
        self.assertTrue(self.run_json()["intake"]["met"])

    def test_intake_fail_blocks_with_questions(self) -> None:
        self.start()
        src = self.run_json()["source"]["sha256"]
        (self.folder / "intake.json").write_text(json.dumps(intake(src, fail=("has-acceptance-signal",))))
        code, res = run_cli("check", self.name)
        self.assertEqual(code, 20, res)
        self.assertEqual(self.run_json()["phase"], "blocked")
        self.assertIn("Please clarify has-acceptance-signal", (self.folder / "questions.md").read_text())

    def test_intake_missing_or_malformed_retries(self) -> None:
        self.start()
        self.assertEqual(run_cli("check", self.name)[0], 3)
        (self.folder / "intake.json").write_text("not json")
        self.assertEqual(run_cli("check", self.name)[0], 3)
        (self.folder / "intake.json").write_text(json.dumps(intake("sha256:wrong")))
        code, res = run_cli("check", self.name)
        self.assertEqual(code, 10)  # third failed attempt escalates
        self.assertEqual(res["reasons"], ["check_retries_exhausted"])
        self.assertTrue((self.folder / "escalation.md").exists())


class TestDrafting(DriverTest):
    def test_full_technical_run_reaches_drafted(self) -> None:
        self.start()
        code, res = FakeAgent(self.folder, self.name).drive()
        self.assertEqual((code, res["step"]), (0, "drafting_complete"))
        run = self.run_json()
        self.assertEqual(run["phase"], "drafted")
        self.assertEqual(run["spec_set_hash"], spec_hash.compute(self.folder, "initiative", "technical"))

    def test_each_build_type_reaches_drafted(self) -> None:
        for bt, profile in [("initiative", "product"), ("initiative", "mixed"), ("tweak", ""), ("bug", "")]:
            with self.subTest(bt=bt, profile=profile):
                name = f"{bt}-{profile or 'x'}"
                (self.cicadas_dir / "drafts" / name).mkdir()
                hc.write_presets(name, ["headless=true", f"build_type={bt}", "requirements=req.md"] + ([f"initiative_profile={profile}"] if profile else []))
                self.assertEqual(run_cli("start", name)[0], 0)
                code, res = FakeAgent(self.cicadas_dir / "drafts" / name, name).drive()
                self.assertEqual((code, res["step"]), (0, "drafting_complete"))

    def test_check_failure_cites_criterion_and_exit_3(self) -> None:
        self.start()
        FakeAgent(self.folder, self.name).write_step({"step": "intake"})
        self.assertEqual(run_cli("check", self.name)[0], 0)
        (self.folder / "technical-brief.md").write_text(doc("technical-brief").replace("Content for Problem Statement.", "TBD"))
        code, res = run_cli("check", self.name)
        self.assertEqual(code, 3)
        self.assertIn("technical-brief.no-placeholders", [f["rule"] for f in res["failures"]])

    def test_draft_with_an_old_progress_section_still_passes(self) -> None:
        self.start()
        FakeAgent(self.folder, self.name).write_step({"step": "intake"})
        self.assertEqual(run_cli("check", self.name)[0], 0)
        old: str = doc("technical-brief").replace("## Problem Statement", "## Progress\n\n- [ ] Problem Statement\n\n## Problem Statement", 1)
        (self.folder / "technical-brief.md").write_text(old)
        (self.folder / "decisions.md").write_text(doc("decisions"))
        self.assertEqual(run_cli("check", self.name)[0], 0)

    def test_retries_exhausted_escalates_exit_10(self) -> None:
        self.start(extra=("max_check_attempts=2",))
        FakeAgent(self.folder, self.name).write_step({"step": "intake"})
        run_cli("check", self.name)
        self.assertEqual(run_cli("check", self.name)[0], 3)
        code, res = run_cli("check", self.name)
        self.assertEqual((code, res["reasons"]), (10, ["check_retries_exhausted"]))
        self.assertEqual(self.run_json()["phase"], "needs_review")

    def test_decisions_required_and_validated(self) -> None:
        self.start(build_type="bug", profile="")
        FakeAgent(self.folder, self.name).write_step({"step": "intake"})
        run_cli("check", self.name)
        (self.folder / "buglet.md").write_text(doc("buglet"))
        code, res = run_cli("check", self.name)
        self.assertEqual(code, 3)
        self.assertIn("decisions.valid", [f["rule"] for f in res["failures"]])
        (self.folder / "decisions.md").write_text("# Decisions\n\n- kind: wrong — x\n")
        self.assertEqual(run_cli("check", self.name)[0], 3)
        (self.folder / "decisions.md").write_text("# Decisions\n\n- kind: assumption — the input is utf-8\n")
        self.assertEqual(run_cli("check", self.name)[0], 0)

    def test_source_change_fails_check(self) -> None:
        self.start()
        (self.root / "req.md").write_text("# Changed\n\nSomething else.\n")
        code, res = run_cli("check", self.name)
        self.assertEqual(code, 3)
        self.assertIn("source_changed", [f["rule"] for f in res["failures"]])

    def test_next_reviewer_payload(self) -> None:
        self.start()
        FakeAgent(self.folder, self.name).drive()
        code, res = run_cli("next", self.name, "--role", "reviewer")
        self.assertEqual(code, 0)
        self.assertEqual(res["spec_set_hash"], self.run_json()["spec_set_hash"])
        self.assertIn(".cicadas/drafts/demo/tech-design.md", res["files"])


class TestScope(DriverTest):
    def test_auto_scope_to_tweak_and_complete(self) -> None:
        self.start(build_type="auto", profile="")
        FakeAgent(self.folder, self.name).write_step({"step": "intake"})
        self.assertEqual(run_cli("check", self.name)[1]["next_step"], "scope")
        code, res = run_cli("scope", self.name, "--type", "tweak", "--reason", "one label")
        self.assertEqual((code, res["restarted"]), (0, False))
        code, res = FakeAgent(self.folder, self.name).drive()
        self.assertEqual((code, res["step"]), (0, "drafting_complete"))

    def test_tweak_escalates_to_initiative_restart(self) -> None:
        self.start(build_type="tweak", profile="")
        FakeAgent(self.folder, self.name).write_step({"step": "intake"})
        run_cli("check", self.name)
        code, res = run_cli("scope", self.name, "--type", "initiative", "--reason", "needs migration")
        self.assertEqual((code, res["restarted"]), (0, True))
        self.assertEqual(self.run_json()["build_type"], "initiative")
        self.assertEqual(self.run_json()["plan"][:3], ["intake", "scope", "draft:prd.md"])

    def test_scope_invalid(self) -> None:
        self.start()
        self.assertEqual(run_cli("scope", self.name, "--type", "tweak", "--reason", "x")[1]["error"]["code"], "scope_invalid")


class TestFreezeAndVerify(DriverTest):
    def drafted(self) -> None:
        self.start()
        FakeAgent(self.folder, self.name).drive()

    def test_frozen_specs_detected(self) -> None:
        self.drafted()
        run = rs.load(self.name)
        import headless_driver as drv
        drv.escalate_run(run, [{"code": "policy_escalate_all", "detail": "x"}])
        rs.save(run)
        self.assertEqual(run_cli("check", self.name)[0], 10)
        (self.folder / "tasks.md").write_text(doc("tasks") + "\nextra\n")
        for sub in ("check", "next"):
            code, res = run_cli(sub, self.name)
            self.assertEqual((code, res["error"]["code"]), (1, "spec_frozen_modified"))

    def test_verify_by_phase(self) -> None:
        self.drafted()
        code, res = run_cli("verify", self.name)
        self.assertEqual((code, res["error"]["code"]), (1, "run_incomplete"))
        for phase, want in [("needs_review", 10), ("blocked", 20), ("failed", 1)]:
            run = rs.load(self.name)
            run.data["phase"] = phase
            rs.save(run)
            self.assertEqual(run_cli("verify", self.name)[0], want, phase)

    def test_verify_kicked_off_checks_hash_and_docs(self) -> None:
        self.drafted()
        run = rs.load(self.name)
        run.data["phase"] = "kicked_off"
        run.data["approval"] = {"path": "auto", "hash": rs.current_hash(run)}
        rs.save(run)
        self.assertEqual(run_cli("verify", self.name)[0], 0)
        (self.folder / "approach.md").write_text(doc("approach") + "\nedited\n")
        code, res = run_cli("verify", self.name)
        self.assertEqual(code, 1)
        self.assertEqual(res["outcome"], "failed_verification")

    def test_commit_per_step_only_run_folder(self) -> None:
        self.init_git()
        workspace = self.root.parent / f"{self.root.name}-initiative-{self.name}"
        self.addCleanup(shutil.rmtree, workspace, True)
        self.start()
        log = subprocess.check_output(["git", "log", "--format=%s", f"initiative/{self.name}"], cwd=self.root).decode()
        self.assertIn("headless(demo): start", log)
        (self.root / "req.md").write_text("# Demo\n\nBuild a thing that does X. Done when X is observable in module m.\n")
        subprocess.run(["git", "add", "req.md"], cwd=self.root, check=True)  # staged here does not concern the run
        folder = workspace / ".cicadas" / "drafts" / self.name
        FakeAgent(folder, self.name).write_step({"step": "intake"})
        (workspace / "req.md").write_text("staged in the workspace")
        subprocess.run(["git", "add", "req.md"], cwd=workspace, check=True)
        code, res = run_cli("check", self.name)
        self.assertEqual((code, res["error"]["code"]), (1, "git_dirty"))
        subprocess.run(["git", "reset", "-q"], cwd=workspace, check=True)
        self.assertEqual(run_cli("check", self.name)[0], 0)
        files = subprocess.check_output(["git", "show", "--name-only", "--format=%s", f"initiative/{self.name}"], cwd=self.root).decode()
        self.assertIn("headless(demo): intake:ok", files)
        self.assertNotIn("req.md", files)


class TestRubrics(CicadasTest):
    def test_all_rubrics_load(self) -> None:
        for t in rubric.DOC_TYPES:
            self.assertTrue(rubric.load(t), t)

    def test_malformed_rubric_rejected(self) -> None:
        d = self.root / "rubrics"
        d.mkdir()
        (d / "prd.md").write_text("no block here")
        with self.assertRaises(rubric.RubricError):
            rubric.load("prd", d)
        (d / "prd.md").write_text('```json rubric\n{"type": "prd", "criteria": [{"id": "prd.x", "severity": "blocking", "kind": "deterministic", "statement": "s", "check": "nope"}]}\n```')
        with self.assertRaises(rubric.RubricError):
            rubric.load("prd", d)

    def test_partition_fallback_parses_heading_format(self) -> None:
        parts = rubric.parse_partitions(doc("approach", partitions=(("A", "feat/a", ("m/a.py", "m/b.py")), ("B", "feat/b", ("m/c.py",)))))
        self.assertEqual([(p["branch"], p["modules"]) for p in parts], [("feat/a", ["m/a.py", "m/b.py"]), ("feat/b", ["m/c.py"])])

    def test_checks_catch_defects(self) -> None:
        d = self.root / "d"
        d.mkdir()
        cases = {
            "tech-design": (doc("tech-design").replace("## Security & Performance\n\nContent for Security & Performance.", "## Security & Performance\n\n"), "tech-design.sections-present"),
            "prd": (doc("prd") + "\n{Initiative Name}\n", "prd.no-placeholders"),
            "approach": (doc("approach", partitions=(("A", "feat/a", ()),)), "approach.partitions-have-modules"),
            "technical-brief": (doc("technical-brief").replace("  - it works.", "  - n/a").replace("- **Acceptance criteria:**", "- **Other:**"), "technical-brief.frs-have-acceptance"),
        }
        for t, (text, rid) in cases.items():
            (d / f"{t}.md").write_text(text)
            self.assertIn(rid, [f.criterion for f in rubric.run_deterministic(d / f"{t}.md", t, d)], t)

    def test_tasks_checks(self) -> None:
        d = self.root / "d"
        d.mkdir()
        (d / "approach.md").write_text(doc("approach", partitions=(("A", "feat/a", ("x",)), ("B", "feat/b", ("y",)))))
        (d / "technical-brief.md").write_text(doc("technical-brief", frs=("FR-1", "FR-2")))
        (d / "tasks.md").write_text(doc("tasks", frs=("FR-1",), partitions=(("A", "feat/a", ()),)))
        ids = [f.criterion for f in rubric.run_deterministic(d / "tasks.md", "tasks", d)]
        self.assertIn("tasks.map-to-partitions", ids)
        self.assertIn("tasks.cover-requirements", ids)

    def test_tasks_cover_prd_bold_requirement_ids(self) -> None:
        d = self.root / "prd-fr"
        d.mkdir()
        (d / "prd.md").write_text("# PRD\n\n## Functional Requirements\n\n**FR-1.1:** Export.\n- detail\n\n**FR-1.2:** Import.\n- detail\n")
        (d / "tasks.md").write_text("## Partition: feat/a\n\n- [ ] Implement FR-1.1 <!-- id: 1 -->\n- [ ] Implement FR-1.2 <!-- id: 2 -->\n")
        self.assertEqual([f.message for f in rubric.run_deterministic(d / "tasks.md", "tasks", d) if f.criterion == "tasks.cover-requirements"], [])

        (d / "tasks.md").write_text("## Partition: feat/a\n\n- [ ] Implement FR-1.1 <!-- id: 1 -->\n")
        misses = [f.message for f in rubric.run_deterministic(d / "tasks.md", "tasks", d) if f.criterion == "tasks.cover-requirements"]
        self.assertEqual(misses, ["requirement FR-1.2 is not referenced by any task"])

    def test_parent_id_is_not_covered_by_child_reference(self) -> None:
        d = self.root / "prd-child"
        d.mkdir()
        (d / "prd.md").write_text("**FR-1.1:** Export.\n")
        (d / "tasks.md").write_text("## Partition: feat/a\n\n- [ ] Implement FR-1.10 <!-- id: 1 -->\n")
        misses = [f.message for f in rubric.run_deterministic(d / "tasks.md", "tasks", d) if f.criterion == "tasks.cover-requirements"]
        self.assertEqual(misses, ["requirement FR-1.1 is not referenced by any task"])
        (d / "prd.md").write_text("**FR-1:** Export.\n")
        (d / "tasks.md").write_text("## Partition: feat/a\n\n- [ ] Implement FR-1.1 <!-- id: 1 -->\n")
        misses = [f.message for f in rubric.run_deterministic(d / "tasks.md", "tasks", d) if f.criterion == "tasks.cover-requirements"]
        self.assertEqual(misses, ["requirement FR-1 is not referenced by any task"])
