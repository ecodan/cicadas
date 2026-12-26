# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

import contextlib
import io
import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import amend
import amendments
import kickoff
import prune
from amendments import AmendError, Change, add, compare, parse, problems, read, save_originals
from base import SCRIPTS_DIR, CicadasTest

DOC: str = """---
summary: "a"
---

# PRD

## Goals

First paragraph of the goal,
on two lines.

Second paragraph.

| Name | Value |
|---|---|
| a | 1 |
| b | 2 |

```python
x = 1

y = 2
```

- one
- two
  - nested
  - deeper
- three

### FR-4 Export
Export finishes within 5 seconds.

### FR-5 Import
Import works.

Repeated.

Repeated.
"""


def change(**kw: object) -> Change:
    base: dict = {
        "now": "Something else.", "why": "a reason", "by": "builder agent (m1)", "approved_by": "separate agent, fresh context (m2)",
        "effect": "loosens", "stage": "2026-12-26, on feat/x at abc1234",
    }
    return Change(**{**base, **kw})


class TestAdd(unittest.TestCase):
    def assert_clean(self, text: str) -> None:
        self.assertEqual([str(p) for p in compare("prd.md", DOC, text)], [])

    def wrapped(self, text: str, number: int = 1) -> str:
        return read(text).originals[number]

    def test_wraps_every_kind_of_block(self) -> None:
        cases: dict[str, tuple[Change, str]] = {
            "line": (change(text="Second paragraph."), "Second paragraph."),
            "part of a paragraph": (change(text="on two lines."), "on two lines."),
            "paragraphs": (change(text="on two lines.\n\nSecond paragraph.\n"), "on two lines.\n\nSecond paragraph."),
            "table row takes the table": (change(text="| b | 2 |"), "| Name | Value |\n|---|---|\n| a | 1 |\n| b | 2 |"),
            "code line takes the fence": (change(text="y = 2"), "```python\nx = 1\n\ny = 2\n```"),
            "list item": (change(text="- one"), "- one"),
            "nested item takes its parent": (change(text="  - nested"), "- two\n  - nested\n  - deeper"),
            "parent takes its children": (change(text="- two"), "- two\n  - nested\n  - deeper"),
            "section": (change(section="### FR-4 Export"), "### FR-4 Export\nExport finishes within 5 seconds."),
            "last section": (change(section="FR-5 Import"), "### FR-5 Import\nImport works.\n\nRepeated.\n\nRepeated."),
        }
        for name, (item, original) in cases.items():
            with self.subTest(name):
                text, number = add(DOC, item)
                self.assertEqual(number, "A1")
                self.assertEqual(self.wrapped(text), original)
                self.assert_clean(text)

    def test_blocks_that_are_easy_to_miss_stay_whole(self) -> None:
        cases: dict[str, tuple[str, str, str]] = {
            "indented code": ("Text.\n\n    x = 1\n\n    y = 2\n\nEnd.\n", "    y = 2", "    x = 1\n\n    y = 2"),
            "table without outer pipes": ("Text.\n\nName | Value\n--- | ---\na | 1\nb | 2\n", "a | 1", "Name | Value\n--- | ---\na | 1\nb | 2"),
            "fence opened by a list item": ("- ```sh\n  one\n\n  two\n  ```\n- next\n\nEnd.\n", "  two", "- ```sh\n  one\n\n  two\n  ```"),
            "text after such a fence": ("10. ```\n    one\n    ```\n\nEnd.\n", "End.", "End."),
            "item that ends its open fence": ("- ```\n  one\n\nEnd.\n", "End.", "End."),
            "heading after such a table": ("a | b\n- | -\n1 | 2\n# Next\n", "1 | 2", "a | b\n- | -\n1 | 2"),
            "fence in a quote": ("> ```\n> x = 1\n> y = 2\n> ```\n\nEnd.\n", "> y = 2", "> ```\n> x = 1\n> y = 2\n> ```"),
            "fence deep in a list": (
                "- one\n  - two\n    ```\n    x = 1\n\n    y = 2\n    ```\n- three\n",
                "    y = 2",
                "- one\n  - two\n    ```\n    x = 1\n\n    y = 2\n    ```",
            ),
        }
        for name, (doc, text, original) in cases.items():
            with self.subTest(name):
                self.assertEqual(self.wrapped(add(doc, change(text=text))[0]), original)

    def test_refuses_what_it_could_not_read_back(self) -> None:
        with self.assertRaisesRegex(AmendError, "could not be read back"):
            add("Text.\n\n```\nnever closed\n", change(text="Text."))

    def test_marks_are_written_as_documented(self) -> None:
        text, _ = add(DOC, change(section="FR-4 Export"))
        block: str = "### FR-4 Export\nExport finishes within 5 seconds."
        self.assertIn(f"<!-- amended: A1 -->\n{block}\n<!-- /amended: A1 -->\n> Amended: see [A1](#a1)\n\n### FR-5", text)
        self.assertTrue(
            text.endswith(
                '<!-- amendments:start -->\n## Amendments\n\n<a id="a1"></a>\n### A1\n- Changes: FR-4 Export\n'
                "- Date and stage: 2026-12-26, on feat/x at abc1234\n- Now: Something else.\n- Why: a reason\n- By: builder agent (m1)\n"
                "- Approved by: separate agent, fresh context (m2)\n- Effect: loosens\n- Replaces: none\n<!-- amendments:end -->\n"
            )
        )

    def test_replacing_lists_both_and_keeps_the_original(self) -> None:
        text, _ = add(DOC, change(section="FR-4 Export"))
        text, number = add(text, change(replaces=1, now="Third version."))
        self.assertEqual(number, "A2")
        self.assertIn("<!-- amended: A1, A2 -->\n### FR-4 Export", text)
        self.assertIn("<!-- /amended: A1, A2 -->\n> Amended: see [A1](#a1), [A2](#a2)", text)
        second = parse(text)[1]
        self.assertEqual((second.replaces, second.fields["Changes"]), (1, "FR-4 Export"))
        self.assert_clean(text)
        with self.assertRaisesRegex(AmendError, "already replaced by A2"):
            add(text, change(replaces=1))
        with self.assertRaisesRegex(AmendError, "no A9"):
            add(text, change(replaces=9))

    def test_addition_has_no_tags_and_can_be_replaced(self) -> None:
        text, _ = add(DOC, change(new=True, effect="adds", title="FR-6 Audit log"))
        self.assertNotIn("<!-- amended:", text)
        self.assert_clean(text)
        text, _ = add(text, change(replaces=1, effect="removes"))
        self.assertNotIn("<!-- amended:", text)
        self.assert_clean(text)

    def test_values_of_several_lines_survive(self) -> None:
        now: str = "```json\n{\n  \"a\": 1\n}\n```\n\nThen this.\n- Why: not a label"
        text, _ = add(DOC, change(text="Second paragraph.", now=now, why="line one\nline two"))
        entry = parse(text)[0]
        self.assertEqual(entry.fields["Now"], now)
        self.assertEqual(entry.fields["Why"], "line one\nline two")
        text, _ = add(text, change(text="- one"))
        self.assertEqual(len(parse(text)), 2)
        self.assert_clean(text)

    def test_refusals(self) -> None:
        amended, _ = add(DOC, change(section="FR-4 Export"))
        cases: list[tuple[str, Change, str]] = [
            (DOC, change(text="Export finishes"), "not found"),
            (DOC, change(text='summary: "a"'), "not found"),
            (DOC, change(text="Repeated."), "more than once"),
            (DOC, change(text=" \n "), "empty"),
            (DOC, change(section="FR-9"), "no heading"),
            (DOC + "\n## Goals\n", change(section="Goals"), "more than one heading"),
            (amended, change(text="Export finishes within 5 seconds."), "--replaces A1"),
            (amended, change(section="Goals"), "--replaces A1"),
            (amended, change(text="- Why: a reason"), "not found"),
            (DOC, change(), "exactly one"),
            (DOC, change(text="- one", new=True), "exactly one"),
            (DOC, change(text="- one", effect="adds"), "--new goes with"),
            (DOC, change(new=True, title="x"), "--new goes with"),
            (DOC, change(new=True, effect="adds"), "--title"),
            (DOC, change(text="- one", effect="shrinks"), "effect must be"),
            (DOC, change(text="- one", now=" "), "must not be empty"),
            (DOC, change(text="- one", now="a\n<!-- amendments:end -->"), "marker"),
            (amended.replace("### A1", "### A7"), change(text="- one"), "fix the existing"),
        ]
        for text, item, message in cases:
            with self.subTest(message), self.assertRaisesRegex(AmendError, message):
                add(text, item)


class TestCompare(unittest.TestCase):
    def messages(self, current: str, original: str = DOC, name: str = "prd.md") -> str:
        return "\n".join(str(p) for p in compare(name, original, current))

    def test_formatting_differences_are_fine(self) -> None:
        self.assertEqual(self.messages(DOC.replace('"a"', '"b"').replace("\n\n", "\n\n\n").replace("- one", "- one  ")), "")

    def test_silent_edits_are_found(self) -> None:
        self.assertIn("prd.md line 32: the original wording was changed", self.messages(DOC.replace("5 seconds", "9 seconds")))
        self.assertIn("removed without an amendment", self.messages(DOC.removesuffix("\nRepeated.\n")))
        self.assertIn("text was added without an amendment", self.messages(DOC + "\nNew requirement.\n"))
        amended, _ = add(DOC, change(section="FR-4 Export"))
        self.assertIn("within 5 seconds", self.messages(amended.replace("within 5 seconds", "within 9 seconds")))

    def test_nothing_hides_in_or_near_the_marks(self) -> None:
        amended, _ = add(DOC, change(section="FR-4 Export"))
        untagged: str = amended.replace("<!-- amended: A1 -->\n", "").replace("<!-- /amended: A1 -->\n> Amended: see [A1](#a1)\n", "")
        cases: dict[str, tuple[str, str]] = {
            "prose in the section": (amended.replace("## Amendments\n", "## Amendments\nThe export may fail.\n"), "not part of an entry"),
            "prose after an entry": (amended.replace("- Replaces: none\n", "- Replaces: none\nMore.\n"), "not part of an entry"),
            "text after the section": (amended + "\nMore.\n", "must be the last thing"),
            "unclosed section": (amended.replace("<!-- amendments:end -->\n", ""), "not closed"),
            "text on the link line": (amended.replace("(#a1)\n", "(#a1) and more\n"), "changed without an amendment"),
            "text on the tag line": (amended.replace("<!-- amended: A1 -->", "<!-- amended: A1 --> more"), "changed without an amendment"),
            "unclosed tag": (amended.replace("<!-- /amended: A1 -->\n", ""), "not closed"),
            "nested tag": (amended.replace("### FR-4 Export\n", "<!-- amended: A2 -->\n### FR-4 Export\n", 1), "starts inside another"),
            "missing entry": (amended[: amended.index("<!-- amendments:start")], "there is no entry A1"),
            "missing tags": (untagged, "tags for A1 are missing"),
            "missing label": (amended.replace("- Why: a reason\n", ""), "incomplete: no Why"),
            "labels out of order": (amended.replace("- Why: a reason\n", "").replace("- Effect:", "- Why: a reason\n- Effect:"), "out of order"),
            "bad effect": (amended.replace("Effect: loosens", "Effect: nothing"), "no valid effect"),
            "bad replaces": (amended.replace("Replaces: none", "Replaces: A8"), "replaces A8"),
        }
        for name, (text, message) in cases.items():
            with self.subTest(name):
                self.assertIn(message, self.messages(text))

    def test_repeated_numbers_fail(self) -> None:
        amended, _ = add(DOC, change(new=True, effect="adds", title="x"))
        entry: str = amended[amended.index('<a id="a1">') : amended.index("<!-- amendments:end")]
        self.assertIn("used by more than one entry", self.messages(amended.replace(entry, entry + entry)))
        tagged, _ = add(DOC, change(text="- one"))
        twice: str = tagged.replace("Second paragraph.", "<!-- amended: A1 -->\nSecond paragraph.\n<!-- /amended: A1 -->\n> Amended: see [A1](#a1)")
        self.assertIn("tags more than one block", self.messages(twice))

    def test_examples_in_code_are_ordinary_text(self) -> None:
        example: str = "<!-- amended: A1 -->\nx\n<!-- /amended: A1 -->\n<!-- amendments:start -->\n### A1\n<!-- amendments:end -->\n"
        indented: str = "".join(f"    {line}\n" for line in example.splitlines())
        document: str = f"# D\n\n```\n{example}```\n\n~~~~md\n```\n{example}~~~~\n\n{indented}\nText.\n"
        self.assertEqual(self.messages(document, document), "")
        self.assertIn("line 5", self.messages(document.replace("\nx\n", "\ny\n", 1), document))
        text, _ = add(document, change(text="Text."))
        self.assertEqual(self.messages(text, document), "")

    def test_section_inside_a_tag_is_an_error(self) -> None:
        amended, _ = add(DOC, change(text="- one"))
        self.assertIn("inside an amended block", self.messages(amended.replace("<!-- /amended: A1 -->\n> Amended: see [A1](#a1)\n", "")))

    def test_frozen_document_allows_nothing(self) -> None:
        amended, _ = add(DOC, change(text="- one"))
        self.assertIn("this document is frozen", self.messages(amended, name="requirements.md"))
        self.assertIn("line 2", self.messages(DOC.replace('"a"', '"b"'), name="requirements.md"))
        self.assertEqual(self.messages(DOC + "\n", name="requirements.md"), "")


class TestBuild(CicadasTest):
    """The check against a real build folder and real git history."""

    def setUp(self) -> None:
        super().setUp()
        self.init_git()
        self.draft(DOC)
        self.kick()
        self.commit("kickoff")

    @property
    def folder(self) -> Path:
        return self.cicadas_dir / "active" / "demo"

    def draft(self, text: str) -> None:
        folder: Path = self.cicadas_dir / "drafts" / "demo"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "prd.md").write_text(text)
        (folder / "requirements.md").write_text("Export quickly.\n")
        (folder / "tasks.md").write_text("- [ ] x\n")

    def kick(self) -> None:
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertTrue(kickoff.kickoff("demo", "x", branch_ready=True))

    def commit(self, message: str) -> None:
        subprocess.run(["git", "add", "-A"], check=True)
        subprocess.run(["git", "commit", "-qm", message], check=True)

    def git(self, *args: str) -> None:
        subprocess.run(["git", *args], check=True, capture_output=True)

    def failures(self) -> str:
        return "\n".join(map(str, problems(self.folder, self.root)[0]))

    def remarks(self) -> str:
        return "\n".join(problems(self.folder, self.root)[1])

    def amend(self, **kw: object) -> None:
        path: Path = self.folder / "prd.md"
        path.write_text(add(path.read_text(), change(**kw))[0])

    def test_kickoff_saves_the_approved_documents_only(self) -> None:
        saved: Path = self.folder / "original"
        self.assertEqual(sorted(p.name for p in saved.iterdir()), ["prd.md", "requirements.md"])
        self.assertEqual((saved / "prd.md").read_bytes(), (self.folder / "prd.md").read_bytes())
        self.assertEqual(problems(self.folder, self.root), ([], []))

    def test_recorded_change_passes_and_silent_edit_fails(self) -> None:
        self.amend(section="FR-4 Export")
        self.commit("amend")
        self.assertEqual(self.failures(), "")
        (self.folder / "requirements.md").write_text("Export.\n")
        self.assertIn("requirements.md line 1: this document is frozen", self.failures())

    def test_changed_copy_fails(self) -> None:
        for path in (self.folder / "prd.md", self.folder / "original" / "prd.md"):
            path.write_text(DOC.replace("5 seconds", "9 seconds"))
        self.assertIn("saved original was changed", self.failures())
        self.commit("tamper")
        self.assertIn("saved original was changed", self.failures())
        self.assertIn("It was: Export finishes within 5 seconds.", self.failures())

    def test_deleting_and_adding_a_copy_does_not_reset_it(self) -> None:
        copy: Path = self.folder / "original" / "prd.md"
        copy.unlink()
        self.assertIn("saved original was removed", self.failures())
        self.commit("remove")
        self.assertIn("saved original was removed", self.failures())
        for path in (self.folder / "prd.md", copy):
            path.write_text(DOC.replace("5 seconds", "9 seconds"))
        self.commit("add again")
        self.assertIn("saved original was changed", self.failures())

    def test_removing_the_folder_or_a_document_fails(self) -> None:
        shutil.rmtree(self.folder / "original")
        self.commit("remove")
        self.assertEqual(self.failures().count("saved original was removed"), 2)
        self.git("revert", "--no-edit", "HEAD")
        (self.folder / "prd.md").unlink()
        self.assertIn("document was removed after kickoff", self.failures())

    def test_archive_edit_and_unarchive_does_not_reset(self) -> None:
        archived: Path = self.cicadas_dir / "archive" / "20261226-101010-demo"
        shutil.move(self.folder, archived)
        self.commit("archive")
        self.assertEqual(problems(archived, self.root), ([], []))
        for path in (archived / "prd.md", archived / "original" / "prd.md"):
            path.write_text(DOC.replace("5 seconds", "9 seconds"))
        self.assertIn("saved original was changed", "\n".join(map(str, problems(archived, self.root)[0])))
        self.commit("edit")
        shutil.move(archived, self.folder)
        self.commit("unarchive")
        self.assertIn("saved original was changed", self.failures())

    def test_reused_name_starts_again(self) -> None:
        self.amend(text="- one")
        self.commit("amend")
        shutil.move(self.folder, self.cicadas_dir / "archive" / "20261226-101010-demo")
        self.commit("archive")
        (self.cicadas_dir / "registry.json").write_text('{"initiatives": {}, "branches": {}}')
        self.draft("# Another\n\nThing.\n")
        self.kick()
        self.commit("second kickoff")
        self.assertEqual(problems(self.folder, self.root), ([], []))

    def test_prune_then_kickoff_starts_again_and_says_so(self) -> None:
        self.git("checkout", "-qb", "initiative/demo")  # the kickoff above is on the default branch
        with contextlib.redirect_stdout(io.StringIO()):
            prune.prune("demo", "initiative")
        draft: Path = self.cicadas_dir / "drafts" / "demo"
        self.assertFalse((draft / "original").exists())
        (draft / "prd.md").write_text(DOC.replace("5 seconds", "6 seconds"))
        self.commit("back to drafts")
        self.kick()
        self.commit("kickoff again")
        self.assertEqual(self.failures(), "")
        self.assertIn("replaced an earlier saved original", self.remarks())

    def test_committed_entries_cannot_change_or_go(self) -> None:
        self.amend(new=True, effect="adds", title="FR-6")
        self.assertEqual(self.failures(), "")
        self.commit("amend")
        path: Path = self.folder / "prd.md"
        amended: str = path.read_text()
        path.write_text(amended.replace("a reason", "a better reason"))
        self.assertIn("amendment A1 was changed or removed", self.failures())
        path.write_text(DOC)
        self.assertIn("amendment A1 was changed or removed", self.failures())

    def test_what_a_committed_entry_is_attached_to_cannot_change(self) -> None:
        self.amend(text="- one")
        self.amend(replaces=1, now="Third.")
        self.amend(text="Import works.")
        self.commit("amend")
        path: Path = self.folder / "prd.md"
        good: str = path.read_text()
        for old, new, message in (
            ("- Replaces: none", "- Replaces: whatever we like", "entry A1 must say `Replaces: none`"),
            ("- Replaces: none", "- Replaces: none\n  FR-2 is dropped.", "entry A1 must say `Replaces: none`"),
            ("- Replaces: A1", "- Replaces: A3", "the Replaces line of A2 was changed"),
            ("- Replaces: A1", "- Replaces: none", "the Replaces line of A2 was changed"),
        ):
            with self.subTest(new):
                path.write_text(good.replace(old, new, 1))
                self.assertIn(message, self.failures())
        block: str = "<!-- amended: A3 -->\nImport works.\n<!-- /amended: A3 -->\n> Amended: see [A3](#a3)\n"
        self.assertIn(block, good)
        moved: str = good.replace(block, "Import works.\n").replace("Second paragraph.\n", block.replace("Import works.", "Second paragraph."))
        path.write_text(moved)
        self.assertIn("the tags of A3 were moved", self.failures())
        path.write_text(good)
        self.assertEqual(self.failures(), "")

    def test_two_blocks_amended_in_the_same_words(self) -> None:
        self.amend(text="- one", title="Same")
        self.amend(text="Import works.", title="Same")
        self.commit("amend")
        self.assertEqual(self.failures(), "")
        path: Path = self.folder / "prd.md"
        text: str = path.read_text()
        path.write_text(text[: text.index('\n<a id="a2">')] + "\n<!-- amendments:end -->\n")
        self.assertIn("amendment A1 was changed or removed", self.failures())

    def test_renumbering_a_replacement_after_a_merge_is_fine(self) -> None:
        path: Path = self.folder / "prd.md"
        self.git("checkout", "-qb", "feat/a")
        self.amend(text="- one", now="From a.")
        self.commit("a")
        ours: str = path.read_text()
        self.git("checkout", "-qb", "feat/b", "main")
        self.amend(text="Import works.", now="From b.")
        self.amend(replaces=1, now="From b again.")
        self.commit("b")
        subprocess.run(["git", "merge", "feat/a"], capture_output=True)
        merged: str = add(ours, change(text="Import works.", now="From b."))[0]
        path.write_text(add(merged, change(replaces=2, now="From b again."))[0])
        self.git("add", "-A")
        self.git("commit", "-qm", "merge")
        self.assertEqual(self.failures(), "")

    def test_renumbering_after_a_merge_is_fine(self) -> None:
        path: Path = self.folder / "prd.md"
        self.git("checkout", "-qb", "feat/a")
        self.amend(text="- one", now="From a.")
        self.commit("a")
        ours: str = path.read_text()
        self.git("checkout", "-qb", "feat/b", "main")
        self.amend(text="Import works.", now="From b.")
        self.commit("b")
        subprocess.run(["git", "merge", "feat/a"], capture_output=True)
        path.write_text(add(ours, change(text="Import works.", now="From b."))[0])
        self.git("add", "-A")
        self.git("commit", "-qm", "merge")
        self.assertEqual(self.failures(), "")

    def test_remarks(self) -> None:
        (self.folder / "ux.md").write_text("# UX\n")
        self.assertIn("ux.md was added after kickoff", self.remarks())
        shutil.copy(self.folder / "ux.md", self.folder / "original" / "ux.md")
        self.assertIn("saved original of ux.md is not committed yet", self.remarks())
        shutil.rmtree(self.root / ".git")
        self.assertIn("git history is not available", self.remarks())
        shutil.rmtree(self.folder / "original")
        self.assertEqual(problems(self.folder, self.root), ([], ["original not saved, so changes to the specs cannot be checked"]))

    def test_copy_failure_leaves_drafts_alone(self) -> None:
        folder: Path = self.cicadas_dir / "drafts" / "other"
        folder.mkdir()
        (folder / "prd.md").write_text(DOC)
        with patch.object(amendments.shutil, "copyfile", side_effect=OSError("disk full")), contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertFalse(kickoff.kickoff("other", "x", branch_ready=True))
        self.assertIn("disk full", out.getvalue())
        self.assertEqual([p.name for p in folder.iterdir()], ["prd.md"])
        self.assertNotIn("other", json.loads((self.cicadas_dir / "registry.json").read_text())["initiatives"])

    def test_tweak_saves_nothing(self) -> None:
        folder: Path = self.cicadas_dir / "drafts" / "small"
        folder.mkdir()
        (folder / "tweaklet.md").write_text("# T\n")
        (folder / "requirements.md").write_text("x\n")
        self.assertEqual(save_originals(folder), [])
        self.assertFalse((folder / "original").exists())

    # ── The command ──────────────────────────────────────────────────────────

    def run_cli(self, *args: str) -> tuple[int, str]:
        done = subprocess.run([sys.executable, str(SCRIPTS_DIR / "cicadas.py"), "amend", "demo", *args], capture_output=True, text=True)
        return done.returncode, done.stdout + done.stderr

    BASE: tuple[str, ...] = ("--doc", "prd.md", "--now", "n", "--why", "w", "--effect", "loosens", "--by", "agent", "--model", "m1")

    def test_command_records_checks_and_emits(self) -> None:
        code, out = self.run_cli(*self.BASE, "--section", "FR-4 Export", "--approved-by", "separate", "--approver-model", "m2")
        self.assertEqual((code, out), (0, "[OK]   prd.md: A1 recorded\n"))
        entry = parse((self.folder / "prd.md").read_text())[0]
        self.assertRegex(entry.fields["Date and stage"], r"^\d{4}-\d\d-\d\d, on main at [0-9a-f]{7,}$")
        self.assertEqual(entry.fields["Approved by"], "separate agent, fresh context (m2)")
        self.assertIn('"spec.amended"', (self.folder / "events.jsonl").read_text())
        self.assertEqual(self.run_cli("--check")[0], 0)
        (self.root / "old.txt").write_text("- one\n")
        code, _ = self.run_cli(*self.BASE, "--text-file", "old.txt", "--approved-by", "same", "--stage", "during partition 2")
        self.assertEqual(code, 0)
        entry = parse((self.folder / "prd.md").read_text())[1]
        self.assertTrue(entry.fields["Date and stage"].endswith(", during partition 2"))
        self.assertEqual(entry.fields["Approved by"], "same agent that built it (m1)")
        code, _ = self.run_cli(*self.BASE, "--replaces", "a2", "--approved-by", "human")
        self.assertEqual(code, 0)

    def test_check_output(self) -> None:
        (self.folder / "prd.md").write_text(DOC.replace("5 seconds", "9 seconds"))
        code, out = self.run_cli("--check")
        self.assertEqual(code, 1)
        self.assertIn("[ERR]  prd.md line 32: the original wording was changed", out)
        code, out = self.run_cli("--check", "--json")
        self.assertEqual((code, json.loads(out)["problems"][0]["line"]), (1, 32))
        shutil.rmtree(self.folder / "original")
        shutil.rmtree(self.root / ".git")
        code, out = self.run_cli("--check")
        self.assertEqual((code, out), (0, "[INFO] Original not saved, so changes to the specs cannot be checked.\n"))

    def test_command_refusals_write_nothing(self) -> None:
        ok: tuple[str, ...] = ("--section", "FR-4 Export", "--approved-by", "human")
        (self.cicadas_dir / "active" / "small").mkdir()
        (self.cicadas_dir / "active" / "small" / "tweaklet.md").write_text("x")
        cases: list[tuple[tuple[str, ...], str]] = [
            ((*self.BASE, *ok, "--doc", "requirements.md"), "frozen"),
            ((*self.BASE, *ok, "--doc", "tasks.md"), "takes no amendments"),
            ((*self.BASE, *ok, "--doc", "ux.md"), "no ux.md"),
            ((*self.BASE, "--section", "FR-4 Export"), "--approved-by is required"),
            ((*self.BASE, "--section", "FR-4 Export", "--approved-by", "separate"), "--approver-model"),
            ((*self.BASE, *ok, "--by", "human", "--approved-by", "same"), "--approved-by same"),
            ((*self.BASE, *ok, "--model", ""), "needs --model"),
            ((*self.BASE, "--replaces", "x", "--approved-by", "human"), "a number such as|amendment number"),
            ((*self.BASE, "--text-file", "gone.txt", "--approved-by", "human"), "[Cc]ould not read"),
            (("--doc", "prd.md", "--why", "w", "--effect", "loosens", "--by", "human", *ok), "--now"),
        ]
        before: str = (self.folder / "prd.md").read_text()
        for args, message in cases:
            with self.subTest(message):
                code, out = self.run_cli(*args)
                self.assertEqual(code, 1)
                self.assertRegex(out, message)
        self.assertEqual((self.folder / "prd.md").read_text(), before)

    def test_refuses_drafts_tweaks_and_unknown_names(self) -> None:
        def run(name: str, *args: str) -> tuple[int, str]:
            out = io.StringIO()
            with patch.object(sys, "argv", ["amend.py", name, *args]), contextlib.redirect_stdout(out):
                return amend.main(), out.getvalue()

        (self.cicadas_dir / "active" / "small").mkdir()
        (self.cicadas_dir / "active" / "small" / "tweaklet.md").write_text("x")
        (self.cicadas_dir / "drafts" / "later").mkdir()
        rest: tuple[str, ...] = (*self.BASE, "--section", "x", "--approved-by", "human")
        self.assertIn("edit the document directly", run("small", *rest)[1])
        self.assertIn("not kicked off", run("later", *rest)[1])
        code, out = run("nobody", "--check")
        self.assertEqual((code, "nobody" in out), (1, True))
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            run("demo")


if __name__ == "__main__":
    unittest.main()
