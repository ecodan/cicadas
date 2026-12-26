# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

"""Tests for `cicadas.py record` and what the report says about its records."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

import build_record as br
import report_evidence as ev
import report_view as rv
from base import CicadasTest
from utils import create_worktree, remove_worktree

SCRIPTS_DIR: Path = Path(__file__).resolve().parent.parent / "src" / "cicadas" / "scripts"
JUNIT: str = (
    '<testsuite><testcase classname="a" name="ok"/><testcase classname="a" name="bad"><failure/></testcase>'
    '<testcase name="s"><skipped/></testcase></testsuite>'
)


class RecordCase(CicadasTest):
    def setUp(self) -> None:
        super().setUp()
        self.init_git()
        self.folder: Path = self.cicadas_dir / "active" / "n"
        self.folder.mkdir(parents=True)
        (self.folder / "tasks.md").write_text("## Partition: feat/a\n- [x] Run the full suite\n")
        (self.root / "app.py").write_text("a = 1\n")
        (self.root / ".gitignore").write_text("*.xml\n*.info\n")
        self.git("add", "app.py", ".gitignore")
        self.git("commit", "-q", "-m", "base")
        self.git("branch", "-M", "main")
        self.git("checkout", "-q", "-b", "initiative/n")

    def git(self, *args: str) -> str:
        return subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True, text=True).stdout.strip()

    def record(self, *args: str) -> "subprocess.CompletedProcess[str]":
        return subprocess.run([sys.executable, str(SCRIPTS_DIR / "cicadas.py"), "record", *args], cwd=self.root, capture_output=True, text=True)

    def view(self) -> rv.View:
        build = ev.load("n", self.root)
        assert build is not None
        return rv.make_view(build, ev.evaluate_gates(build), [], self.root)

    def rows(self) -> dict[str, rv.Check]:
        return {c.label: c for c in self.view().checks}

    def writes(self, name: str, text: str, code: int = 0) -> list[str]:
        script: str = f"import pathlib,sys; pathlib.Path({name!r}).write_text({text!r}); sys.exit({code})"
        return ["--", sys.executable, "-c", script]


class TestRuns(RecordCase):
    def test_ticked_task_is_not_a_result(self):
        self.assertEqual(self.rows()["Tests pass"].status, rv.UNRECORDED)

    def test_failure_is_recorded_and_blocks(self):
        result = self.record("tests", "n", "--junit", "r.xml", *self.writes("r.xml", JUNIT, 1))
        self.assertEqual(result.returncode, 1)
        row = self.rows()["Tests pass"]
        self.assertEqual((row.status, row.headline, row.more), (rv.FAILED, "1 of 3 passed", "a.bad"))
        self.assertFalse(self.view().ready)

    def test_leftover_result_file_is_not_read(self):
        (self.root / "r.xml").write_text(JUNIT)
        import os

        os.utime(self.root / "r.xml", (1, 1))
        result = self.record("tests", "n", "--junit", "r.xml", "--", sys.executable, "-c", "pass")
        self.assertIn("was not written by this run", result.stdout)
        self.assertNotIn("tests", br.read_lines(self.folder / br.CHECKS_FILE)[-1])

    def test_result_from_older_code_is_out_of_date(self):
        self.record("tests", "n", "--", sys.executable, "-c", "pass")
        self.assertEqual(self.rows()["Tests pass"].status, rv.PASSED)
        (self.root / "app.py").write_text("a = 2\n")
        self.git("commit", "-q", "-am", "change")
        self.assertEqual(self.rows()["Tests pass"].status, rv.STALE)

    def test_coverage_of_new_lines_from_lcov(self):
        (self.root / "app.py").write_text("a = 1\nb = 2\nc = 3\n")
        self.git("commit", "-q", "-am", "more")
        lcov: str = "SF:app.py\nDA:1,1\nDA:2,1\nDA:3,0\nend_of_record\n"
        self.record("tests", "n", "--coverage", "c.info", *self.writes("c.info", lcov))
        rows = self.rows()
        self.assertEqual(rows["New code covered"].headline, "50%")
        self.assertEqual(rows["New code covered"].more, "app.py: 3")
        self.assertEqual(rows["All code covered"].headline, "67%")

    def test_cobertura_paths_relative_to_a_source_folder(self):
        (self.root / "src").mkdir()
        (self.root / "src" / "m.py").write_text("x = 1\n")
        self.git("add", "src")
        self.git("commit", "-q", "-m", "m")
        source: str = f"<sources><source>{self.root / 'src'}</source></sources>"
        xml: str = f'<coverage>{source}<class filename="m.py"><line number="1" hits="0"/></class></coverage>'
        self.record("tests", "n", "--coverage", "c.xml", *self.writes("c.xml", xml))
        self.assertEqual(self.rows()["New code covered"].more, "src/m.py: 1")

    def test_skip_shows_its_reason(self):
        self.record("skip", "n", "--kind", "qa", "--reason", "no interface to drive")
        row = self.rows()["Functional (QA) test"]
        self.assertEqual((row.status, row.detail), (rv.NOT_RUN, "no interface to drive"))

    def test_unknown_build_records_nothing(self):
        self.assertEqual(self.record("skip", "nope", "--kind", "qa", "--reason", "x").returncode, 1)


class TestAfterMerge(RecordCase):
    def test_merged_build_is_not_asked_to_decide_on_merging(self):
        self.record("skip", "n", "--kind", "security", "--reason", "not needed")
        (self.root / "f.md").write_text("- a note")
        self.record("review", "n", "--kind", "code", "--verdict", "notes", "--by", "self", "--model", "m", "--findings", "f.md")
        build = ev.load("n", self.root)
        assert build is not None
        gates = [ev.Result("Final PR", ev.DONE, (), "final-pr")]
        view = rv.make_view(build, gates, [], self.root)
        todo: str = " ".join(view.todo)
        self.assertEqual((view.verdict, view.ready), ("merged", False))
        self.assertNotIn("whether to merge", todo)
        self.assertNotIn("decide whether to accept", todo)
        self.assertIn("Merged without these checks:", todo)
        self.assertIn("Merged with review notes to read: Code review.", todo)


class TestReviews(RecordCase):
    def test_skipped_review_never_reads_as_ready(self):
        for kind in ("tests", "qa", "code", "security", "requirements"):
            self.record("skip", "n", "--kind", kind, "--reason", "not needed")
        view = self.view()
        self.assertFalse(view.ready)
        self.assertTrue(any("Code review" in item for item in view.todo))

    def test_reviewer_model_and_findings_are_shown(self):
        (self.root / "f.md").write_text("- a note")
        self.record("review", "n", "--kind", "code", "--verdict", "notes", "--by", "self", "--model", "m-1", "--findings", "f.md")
        row = self.rows()["Code review"]
        self.assertEqual((row.status, row.more), (rv.NOTES, "- a note"))
        self.assertIn("Self-review", row.detail)
        self.assertIn("m-1", row.detail)

    def test_unmet_requirement_is_not_a_pass(self):
        self.record("review", "n", "--kind", "requirements", "--verdict", "pass", "--by", "separate", "--model", "m", "--met", "5", "--of", "6")
        row = self.rows()["Meets requirements"]
        self.assertEqual((row.status, row.headline), (rv.NOTES, "5 of 6 met"))

    def test_pr_address_must_be_https(self):
        self.assertEqual(self.record("pr", "n", "javascript:alert(1)").returncode, 1)
        self.assertEqual(self.record("pr", "n", "https://example.com/pull/1").returncode, 0)
        self.assertEqual(self.view().pr_url, "https://example.com/pull/1")


class TestWorktrees(RecordCase):
    def note(self) -> str:
        return self.view().branches[0].worktree

    def test_present_removed_and_gone(self):
        self.git("branch", "feat/a")
        self.assertEqual(self.note(), "worktree not recorded")
        target: Path = self.root.parent / f"{self.root.name}-wt"
        create_worktree(self.root, "feat/a", target)
        (target / "new.txt").write_text("x")
        self.assertEqual(self.note(), "worktree still there, 1 uncommitted file")
        remove_worktree(self.root, target, force=True)
        self.assertEqual(self.note(), "worktree removed")
        create_worktree(self.root, "feat/a", target)
        self.git("worktree", "remove", str(target))
        self.assertEqual(self.note(), "worktree gone, not removed by Cicadas")
        self.assertEqual(self.git("status", "--porcelain", "--", ".cicadas/worktrees"), "")


class TestSpecText(RecordCase):
    def test_description_and_flow_come_from_the_specs(self):
        (self.folder / "requirements.md").write_text("# T\n\n## Why\nPeople need **exports** (FR-1).\n")
        (self.folder / "ux.md").write_text("## Key User Flows\n### Flow 1: Export\n1. Open a list\n2. Choose export\n## Copy\n1. not a step\n")
        view = self.view()
        self.assertEqual(view.description, "People need exports.")
        self.assertEqual(view.flow, ["Open a list", "Choose export"])

    def test_source_line_is_skipped_and_named_section_preferred(self):
        (self.folder / "requirements.md").write_text("# T\n\nSource: a list.\n\n## Problem\nHard.\n\n## Goal\nOne page.\n")
        (self.folder / "ux.md").write_text("## User flow\n1. Run `report {name}`. Then wait.\n")
        view = self.view()
        self.assertEqual((view.description, view.flow), ("One page.", ["Run report {name}."]))

    def test_template_placeholders_are_not_content(self):
        (self.folder / "ux.md").write_text("## User flow\n1. {what the user does first}\n")
        (self.folder / "prd.md").write_text('---\nsummary: "{one line}"\n---\n')
        view = self.view()
        self.assertEqual((view.flow, view.description), ([], ""))

    def test_hostile_values_are_escaped_on_the_page(self):
        record: dict = {"type": "review", "kind": "code", "verdict": "pass", "model": "<script>x</script>", "findings": "<img>"}
        (self.folder / "checks.jsonl").write_text(json.dumps(record) + "\n[1]\nbad\n")
        from report import page

        build = ev.load("n", self.root)
        assert build is not None
        text: str = page(build, self.folder / "report.html", self.root)
        self.assertNotIn("<script", text)
        self.assertNotIn("<img", text)


if __name__ == "__main__":
    unittest.main()
