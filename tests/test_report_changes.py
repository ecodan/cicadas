# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

"""The final check: recording it, showing it in the report, and what `open-pr` does with it."""

import contextlib
import io
import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

import build_record as br
import kickoff
import open_pr
import report
import report_changes as rc
import report_evidence as ev
import report_view as rv
from amendments import Change, add
from base import CicadasTest

BRIEF: str = """# Brief

### FR-1 Export
Export finishes within 5 seconds.

### FR-2 Filter
Users can filter by date.

### FR-3 Import
Import | works.
"""
DESIGN: str = "# Design\n\nStore data in files.\n"


def met(*results: str) -> list[dict]:
    return [{"id": f"FR-{i}", "result": r, "evidence": f"test_{i}"} for i, r in enumerate(results, 1)]


class ChangesCase(CicadasTest):
    def setUp(self) -> None:
        super().setUp()
        self.init_git()
        draft: Path = self.cicadas_dir / "drafts" / "n"
        draft.mkdir()
        (draft / "technical-brief.md").write_text(BRIEF)
        (draft / "tech-design.md").write_text(DESIGN)
        (draft / "tasks.md").write_text("## Partition: feat/a\n- [x] Run the full suite\n")
        with contextlib.redirect_stdout(io.StringIO()):
            kickoff.kickoff("n", "x", branch_ready=True)
        self.git("checkout", "-q", "-b", "initiative/n")
        self.commit("kickoff")

    @property
    def folder(self) -> Path:
        return self.cicadas_dir / "active" / "n"

    def git(self, *args: str) -> str:
        return subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True, text=True).stdout.strip()

    def commit(self, message: str) -> None:
        self.git("add", "-A")
        self.git("commit", "-qm", message)

    def amend(self, doc: str = "technical-brief.md", **kw: object) -> None:
        base: dict = {
            "now": "Runs in the background.", "why": "the source is slow", "by": "builder agent (m1)", "effect": "loosens", "stage": "today",
            "approved_by": "separate agent, fresh context (m2)",
        }
        path: Path = self.folder / doc
        path.write_text(add(path.read_text(), Change(**{**base, **kw}))[0])

    def record(self, *args: str) -> tuple[int, str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code: int = br.main(["review", "n", "--kind", "requirements", *args])
        return code, out.getvalue()

    def check(self, data: object, verdict: str = "notes", by: str = "separate", builder: str = "m1") -> tuple[int, str]:
        (self.root / "c.json").write_text(json.dumps(data))
        result = self.record("--verdict", verdict, "--by", by, "--model", "m2", "--changes", "c.json", "--builder-model", builder)
        (self.root / "c.json").unlink()
        return result

    def changes(self) -> rc.Changes:
        build = ev.load("n", self.root)
        assert build is not None
        changes = rv.make_view(build, ev.evaluate_gates(build), [], self.root).changes
        assert changes is not None
        return changes

    def page(self) -> str:
        build = ev.load("n", self.root)
        assert build is not None
        return report.page(build, self.root / "r.html", self.root)

    def pr(self, branch: str = "initiative/n") -> tuple[int, str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code: int = open_pr._check_changes(self.root, branch)
        return code, out.getvalue()


class TestRecord(ChangesCase):
    def test_counts_come_from_the_list(self) -> None:
        self.assertEqual(self.check({"requirements": met("met", "amended", "not met")}), (0, "Recorded review\n"))
        record: dict = br.read_lines(self.folder / "checks.jsonl")[-1]
        self.assertEqual((record["met"], record["of"], record["builder_model"], record["amendments"]), (2, 3, "m1", []))

    def test_bad_files_record_nothing(self) -> None:
        good: dict = {"requirements": met("met")}
        judged: dict = {"amendment": "prd.md A1", "view": "reasonable", "effect": "loosens"}
        cases: list[tuple[object, str]] = [
            ([], "one JSON object"),
            ({}, "must list every requirement"),
            ({**good, "extra": []}, "unknown part 'extra'"),
            ({"requirements": "x"}, "'requirements' must be a list"),
            ({"requirements": [1]}, "'requirements' must be a list"),
            ({"requirements": [{"id": "FR-1", "result": "met"}]}, "requirement 1 needs 'evidence'"),
            ({"requirements": [{"id": "FR-1", "result": "met", "evidence": " "}]}, "requirement 1 needs 'evidence'"),
            ({"requirements": met("done")}, "'result' = 'done'"),
            ({"requirements": met("met") * 2}, "listed twice"),
            ({**good, "amendments": [{**judged, "view": "fine"}]}, "'view' = 'fine'"),
            ({**good, "amendments": [{**judged, "effect": "breaks"}]}, "'effect' = 'breaks'"),
            ({**good, "amendments": [{**judged, "note": 3}]}, "amendment 1 needs 'note'"),
            ({**good, "differences": [{"original": "a", "view": "reasonable"}]}, "difference 1 needs 'built'"),
            ({**good, "differences": [{"original": "a", "built": "b", "view": "reasonable", "scope": "all"}]}, "'scope' = 'all'"),
        ]
        for data, message in cases:
            with self.subTest(message):
                code, out = self.check(data)
                self.assertEqual(code, 1)
                self.assertIn(message, out)
        self.assertFalse((self.folder / "checks.jsonl").exists())

    def test_contradictory_options_record_nothing(self) -> None:
        (self.root / "c.json").write_text(json.dumps({"requirements": met("not met")}))
        base: tuple[str, ...] = ("--by", "self", "--model", "m", "--changes", "c.json")
        for args, message in (
            ((*base, "--verdict", "notes"), "--builder-model"),
            ((*base, "--verdict", "pass", "--builder-model", "m"), "cannot be pass"),
            ((*base, "--verdict", "notes", "--builder-model", "m", "--met", "1", "--of", "1"), "leave out --met"),
            ((*base, "--verdict", "notes", "--builder-model", "m", "--kind", "code"), "--kind requirements"),
            (("--by", "self", "--model", "m", "--changes", "gone.json", "--verdict", "notes", "--builder-model", "m"), "could not read"),
        ):
            with self.subTest(message):
                code, out = self.record(*args)
                self.assertEqual(code, 1)
                self.assertIn(message, out)
        self.assertFalse((self.folder / "checks.jsonl").exists())


class TestJoin(ChangesCase):
    def test_built_as_requested_needs_everything(self) -> None:
        self.assertEqual(self.changes().headline, "Not checked")
        self.check({"requirements": met("met", "met", "met")}, "pass")
        changes = self.changes()
        self.assertEqual((changes.headline, changes.as_requested), ("Built as requested", True))
        (self.root / "app.py").write_text("x = 1\n")
        self.commit("later")
        changes = self.changes()
        self.assertFalse(changes.as_requested)
        self.assertTrue(changes.headline.startswith("Out of date"))
        self.check({"requirements": met("met", "met", "met")}, "pass")
        (self.folder / "technical-brief.md").write_text(BRIEF.replace("5 seconds", "9 seconds"))
        changes = self.changes()
        self.assertEqual((changes.headline, changes.as_requested), ("3 requirements: 3 met as written", False))
        self.assertIn("It was: Export finishes within 5 seconds.", changes.silent_edits[0])

    def test_without_a_saved_original(self) -> None:
        self.git("checkout", "-q", "--orphan", "other")
        shutil.rmtree(self.folder / "original")
        self.commit("older build")
        self.check({"requirements": met("met")}, "pass")
        changes = self.changes()
        self.assertFalse(changes.as_requested)
        self.assertEqual(changes.remarks, [rc.NOT_SAVED])

    def test_order_and_lists(self) -> None:
        self.amend(section="FR-3 Import", effect="tightens", now="Import is checked.")
        self.amend(section="FR-1 Export")
        alone: str = "same agent that built it (m1)"
        self.amend("tech-design.md", text="Store data in files.", effect="replaces", now="Store data in SQLite.", approved_by=alone)
        self.check({
            "requirements": met("amended", "not met", "amended"),
            "amendments": [{"amendment": "technical-brief.md A1", "view": "reasonable", "effect": "tightens", "note": "fine"}],
            "differences": [
                {"original": "Users can filter by date.", "built": "No filter.", "view": "questionable"},
                {"original": "One module.", "built": "Two modules.", "why": "size", "view": "reasonable", "scope": "design"},
            ],
        })
        changes = self.changes()
        self.assertEqual(changes.headline, "3 requirements: 0 met as written, 2 met as amended, 1 not met")
        self.assertEqual([r.source for r in changes.rows], ["Found in review", "technical brief A2", "technical brief A1"])
        self.assertEqual([r.view for r in changes.rows], ["questionable", "not reviewed", "reasonable"])
        self.assertEqual([r.doubtful for r in changes.rows], [True, True, False])
        self.assertEqual(changes.rows[0].source_notes, [("Not recorded by the builder", True)])
        self.assertEqual([w for _, w in changes.rows[1].source_notes], [True, False])
        self.assertEqual(changes.rows[0].why, "Not explained")
        self.assertEqual(changes.rows[1].original, "FR-1 Export\nExport finishes within 5 seconds.")
        self.assertEqual([r.source for r in changes.design], ["Found in review", "tech design A1"])
        self.assertEqual(changes.design[1].source_notes[1], ("Approved by: same agent that built it (m1)", True))
        self.assertEqual(changes.unmet, ["FR-2: test_2"])

    def test_disputed_effect_counts_as_looser(self) -> None:
        self.amend(section="FR-1 Export", effect="tightens")
        self.amend(new=True, title="FR-4 Log", effect="adds", now="Log it.")
        self.check({
            "requirements": met("amended"),
            "amendments": [
                {"amendment": "technical-brief.md A1", "view": "written after the code", "effect": "loosens"},
                {"amendment": "technical-brief.md A7", "view": "reasonable", "effect": "adds"},
            ],
        })
        changes = self.changes()
        self.assertEqual([r.looser for r in changes.rows], [True, False])
        self.assertIn("The reviewer says it loosens the original; it was recorded as tightens.", changes.rows[0].note)
        self.assertEqual(changes.rows[1].original, "Not in the original")
        self.assertEqual(changes.remarks, ["The final check names an amendment that does not exist: technical-brief.md A7."])

    def test_only_the_latest_of_a_chain_is_listed(self) -> None:
        self.amend(section="FR-1 Export")
        self.amend(replaces=1, now="Third.", effect="removes")
        (row,) = self.changes().rows
        self.assertEqual((row.source, row.built, row.anchor), ("technical brief A2 (replaces A1)", "Third.", "a2"))
        self.assertIn("Export finishes within 5 seconds.", row.original)

    def test_a_replaced_amendment_keeps_its_warnings(self) -> None:
        self.amend(section="FR-1 Export", approved_by="same agent that built it (m1)")
        self.amend(replaces=1, now="Third.", effect="tightens")
        judged: list[dict] = [{"amendment": "technical-brief.md A1", "view": "questionable", "effect": "removes"}]
        self.check({"requirements": met("amended"), "amendments": judged})
        (row,) = self.changes().rows
        self.assertTrue(row.looser)
        self.assertEqual(row.source_notes[0], ("Tightens the original", False))
        self.assertEqual(row.source_notes[2], (
            "Before that, A1: loosens, the reviewer says removes; approved by same agent that built it (m1); reviewer: questionable", True,
        ))
        self.assertIn("Loosened requirement: FR-1 Export", self.pr()[1])

    def test_which_record_counts(self) -> None:
        skip: dict = {"type": "skip", "kind": "requirements", "reason": "no time"}
        bare: dict = {"type": "review", "kind": "requirements", "met": 3, "of": 3, "by": "self", "model": "m"}
        full: dict = {**bare, "requirements": met("not met")}
        code: dict = {"type": "review", "kind": "code"}
        self.assertIsNone(rc.final_check([code]))
        self.assertIs(rc.final_check([skip, bare, code]), bare)
        self.assertIs(rc.final_check([bare, skip]), skip)
        self.assertIs(rc.final_check([full, bare, skip]), full)
        (self.folder / "checks.jsonl").write_text(json.dumps(skip) + "\n")
        self.assertEqual(self.changes().headline, "Not checked: no time")
        (self.folder / "checks.jsonl").write_text(json.dumps(bare) + "\n")
        self.assertIn("3 of 3 requirements met. No list of differences was saved", self.changes().headline)

    def test_independence_lines(self) -> None:
        for by, builder, words, separate in (
            ("separate", "a", "Checked by a different model with a fresh context", True),
            ("separate", "B ", "Checked by a separate agent with a fresh context, using the same model", True),
            ("separate", None, "Checked by a separate agent with a fresh context", True),
            ("self", "a", "Checked by the same agent that built it", False),
        ):
            with self.subTest(words):
                self.assertEqual(rc.independence({"by": by, "model": "b", "builder_model": builder}), (words, separate))


class TestOutput(ChangesCase):
    def test_page_section(self) -> None:
        self.amend(section="FR-1 Export", now="<script>x</script>", approved_by="same agent that built it (m1)")
        self.check({
            "requirements": met("amended", "not met"),
            "differences": [{"original": "Filter <b>", "built": "None", "view": "questionable"}],
        }, by="self")
        page: str = self.page()
        self.assertLess(page.index("What was built"), page.index("What changed from the original request"))
        self.assertLess(page.index("What changed from the original request"), page.index("Build map"))
        for text in ("&lt;script&gt;", "Filter &lt;b&gt;", "technical-brief.md#a1", "Approved by: same agent that built it (m1)",
                     "! Checked by the same agent that built it", "builder m1, reviewer m2", "Not met:", "FR-2: test_2",
                     "Fix or accept what failed: Meets requirements (1 of 2 met).",
                     "Decide whether to accept a difference the builder did not record: Filter &lt;b&gt;.",
                     "Decide whether to accept a loosened requirement: FR-1 Export."):
            with self.subTest(text):
                self.assertIn(text, page)
        self.assertNotIn("<script", page)

    def test_design_list_and_silent_edit_on_the_page(self) -> None:
        self.amend("tech-design.md", text="Store data in files.", effect="replaces")
        (self.folder / "technical-brief.md").write_text(BRIEF.replace("5 seconds", "9 seconds"))
        page: str = self.page()
        self.assertIn("Design decisions that changed", page)
        self.assertIn("The original wording was changed without an amendment", page)
        self.assertIn("Restore the approved wording", page)

    def test_tweaks_and_drafts_have_no_section(self) -> None:
        for place, doc in (("active/small", "tweaklet.md"), ("drafts/later", "tasks.md")):
            folder: Path = self.cicadas_dir / place
            folder.mkdir(parents=True)
            (folder / doc).write_text("- [ ] x\n")
            build = ev.load(folder.name, self.root)
            assert build is not None
            self.assertNotIn("What changed from", report.page(build, self.root / "r.html", self.root))

    def cli(self, *args: str) -> "subprocess.CompletedProcess[str]":
        script: Path = Path(report.__file__).parent / "cicadas.py"
        return subprocess.run([sys.executable, str(script), "report", *args], cwd=self.root, capture_output=True, text=True)

    def test_markdown(self) -> None:
        self.amend(section="FR-3 Import", now="```\nimport | <b>\n```\nping @someone")
        self.amend("tech-design.md", text="Store data in files.", effect="replaces")
        self.check({"requirements": met("not met")}, by="self")
        done = self.cli("n", "--changes")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertTrue(done.stdout.startswith("## What changed from the original request\n\n**1 requirement: 0 met as written, 1 not met**\n"))
        self.assertIn("⚠ Checked by the same agent that built it. Models, as reported by the agent: builder m1, reviewer m2.", done.stdout)
        self.assertIn("| FR-3 Import Import \\| works. | import \\| &lt;b&gt; ping @\u200bsomeone |", done.stdout)
        self.assertIn("### Design decisions that changed", done.stdout)
        self.assertIn("- FR-1: test_1", done.stdout)
        self.assertFalse((self.folder / "report.html").exists())
        (self.folder / "technical-brief.md").write_text(BRIEF.replace("5 seconds", "9 seconds"))
        self.assertIn("changed without an amendment", self.cli("n", "--changes").stdout)
        self.assertEqual(self.cli("nobody", "--changes").returncode, 1)
        (self.cicadas_dir / "active" / "small").mkdir()
        (self.cicadas_dir / "active" / "small" / "tweaklet.md").write_text("x")
        self.assertIn("no list of changes", self.cli("small", "--changes").stdout)


class TestOpenPr(ChangesCase):
    def test_silent_edit_is_refused_on_any_branch(self) -> None:
        registry: dict = json.loads((self.cicadas_dir / "registry.json").read_text())
        registry["branches"]["feat/a"] = {"initiative": "n"}
        (self.cicadas_dir / "registry.json").write_text(json.dumps(registry))
        self.assertEqual(self.pr("feat/a"), (0, ""))
        (self.folder / "technical-brief.md").write_text(BRIEF.replace("5 seconds", "9 seconds"))
        for branch in ("feat/a", "initiative/n"):
            code, out = self.pr(branch)
            self.assertEqual(code, 1)
            self.assertIn("[BLOCK] Approved specs of 'n' were changed", out)
        self.assertEqual(self.pr("other"), (0, ""))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(open_pr.open_pr(base_branch="main"), 1)
        self.assertIn('"pr.blocked"', (self.folder / "events.jsonl").read_text())

    def test_unmet_requirement_is_refused_active_and_archived(self) -> None:
        self.check({"requirements": met("not met")})
        self.record("--verdict", "pass", "--by", "self", "--model", "m", "--met", "1", "--of", "1")
        self.assertEqual(self.pr("feat/unregistered"), (0, ""))
        code, out = self.pr()
        self.assertEqual(code, 1)
        self.assertIn("FR-1: test_1", out)
        shutil.move(self.folder, self.cicadas_dir / "archive" / "20261226-101010-n")
        (self.cicadas_dir / "registry.json").write_text('{"initiatives": {}, "branches": {}}')
        self.assertEqual(self.pr()[0], 1)

    def test_warnings_do_not_refuse(self) -> None:
        self.assertIn("No final check", self.pr()[1])
        self.amend(section="FR-1 Export")
        self.check({"requirements": met("amended"), "differences": [{"original": "A\nb", "built": "c", "view": "reasonable"}]}, by="self")
        (self.root / "app.py").write_text("x = 1\n")
        self.commit("later")
        shutil.copy(self.folder / "tasks.md", self.folder / "ux.md")
        code, out = self.pr()
        self.assertEqual(code, 0)
        for text in ("code changed after the final check", "Checked by the same agent", "did not record this difference: A b",
                     "Loosened requirement: FR-1 Export (technical brief A1)", "ux.md was added after kickoff"):
            self.assertIn(text, out)

    def test_saved_commit_is_never_passed_to_git_as_an_option(self) -> None:
        """checks.jsonl arrives with a branch, so its values must not reach git unchecked."""
        self.check({"requirements": met("met")})
        target: Path = self.root / "written.txt"
        path: Path = self.folder / "checks.jsonl"
        record: dict = json.loads(path.read_text().splitlines()[-1])
        for value in (f"--output={target}", None, "HEAD"):
            with self.subTest(value):
                path.write_text(json.dumps({**record, "commit": value}) + "\n")
                code, out = self.pr()
                self.assertEqual(code, 0)
                self.assertIn("code changed after the final check", out)
                self.assertFalse(target.exists())

    def test_design_changes_and_self_approval_are_warnings(self) -> None:
        self.amend("tech-design.md", text="Store data in files.", approved_by="same agent that built it (m1)")
        found: dict = {"original": "One module.", "built": "Two", "view": "reasonable", "scope": "design"}
        self.check({"requirements": met("met"), "differences": [found]})
        code, out = self.pr()
        self.assertEqual(code, 0)
        for text in ("Approved by the same agent that built it: Store data", "Loosened design decision: Store data", "difference: One module."):
            self.assertIn(text, out)

    def test_bare_count_is_a_warning(self) -> None:
        self.record("--verdict", "notes", "--by", "separate", "--model", "m", "--met", "1", "--of", "2")
        code, out = self.pr()
        self.assertEqual(code, 0)
        self.assertIn("1 of 2 requirements met", out)

    def test_tweak_is_left_alone(self) -> None:
        shutil.rmtree(self.folder)
        self.folder.mkdir()
        (self.folder / "tweaklet.md").write_text("x")
        self.assertEqual(self.pr(), (0, ""))


if __name__ == "__main__":
    unittest.main()
