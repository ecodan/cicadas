# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

import re
import shutil
import subprocess
import unittest
from pathlib import Path

import rubric
import validate_skill as vs
from base import CicadasTest

REPO: Path = Path(__file__).parent.parent
SKILL: Path = REPO / "src" / "cicadas"
MARKER: re.Pattern[str] = re.compile(r"\s*\[Builder gate: [a-z0-9-]+\]")


class TestSkillValidation(CicadasTest):
    def copy_skill(self) -> Path:
        dest = self.root / "cicadas"
        shutil.copytree(SKILL, dest, ignore=shutil.ignore_patterns("__pycache__"))
        return dest

    def test_shipped_skill_passes(self) -> None:
        self.assertEqual(vs.validate_headless(SKILL), [])
        self.assertEqual(vs.validate(str(SKILL)), [])

    def test_unmapped_marker_fails(self) -> None:
        d = self.copy_skill()
        f = d / "emergence" / "tweak.md"
        f.write_text(f.read_text() + "\nSomething new. [Builder gate: brand-new-gate]\n")
        self.assertIn("gate marker brand-new-gate has no mapping in HEADLESS.md", vs.validate_headless(d))

    def test_stale_map_row_fails(self) -> None:
        d = self.copy_skill()
        f = d / "headless" / "HEADLESS.md"
        f.write_text(f.read_text().replace("| `bug-repro` |", "| `bug-repro` |", 1) + "\n| `ghost-gate` | nothing |\n")
        self.assertIn("HEADLESS.md maps gate ghost-gate but no module uses it", vs.validate_headless(d))

    def test_missing_headless_md_fails(self) -> None:
        d = self.copy_skill()
        (d / "headless" / "HEADLESS.md").unlink()
        self.assertTrue(any("HEADLESS.md is missing" in e for e in vs.validate_headless(d)))

    def test_malformed_and_missing_rubric_fail(self) -> None:
        d = self.copy_skill()
        (d / "rubrics" / "tasks.md").write_text("no block")
        self.assertTrue(any("tasks.md" in e for e in vs.validate_headless(d)))
        (d / "rubrics" / "tasks.md").unlink()
        self.assertTrue(any("rubric missing" in e for e in vs.validate_headless(d)))

    def test_skill_without_headless_is_unaffected(self) -> None:
        plain = self.root / "plain"
        plain.mkdir()
        (plain / "SKILL.md").write_text("---\nname: plain\ndescription: x\n---\n")
        self.assertEqual(vs.validate_headless(plain), [])


class TestInteractiveTextUnchanged(unittest.TestCase):
    """Emergence modules and SKILL.md differ from the base branch only by gate markers."""

    def base_text(self, rel: str) -> str | None:
        for ref in ("master", "origin/master"):
            r = subprocess.run(["git", "show", f"{ref}:{rel}"], cwd=REPO, capture_output=True, text=True)
            if r.returncode == 0:
                return r.stdout
        return None

    def test_only_markers_added(self) -> None:
        paths = [p for p in sorted((SKILL / "emergence").glob("*.md")) if p.name != "spec-review.md"] + [SKILL / "SKILL.md"]
        checked = 0
        for p in paths:
            rel = str(p.relative_to(REPO))
            old = self.base_text(rel)
            if old is None:
                continue
            checked += 1
            new = p.read_text()
            old_lines = {MARKER.sub("", ln).strip() for ln in old.splitlines() if ln.strip()}  # baseline may already carry markers once merged
            new_stripped = [(MARKER.sub("", ln).strip(), bool(MARKER.search(ln))) for ln in new.splitlines() if ln.strip()]
            for text, had_marker in new_stripped:
                if text and text not in old_lines and not text.startswith(("| **Headless** |", "> **If the `cicadas` command is on your PATH**")):  # documentation rows, not instructions
                    self.assertTrue(had_marker, f"{rel}: unexpected change: {text[:80]}")
            kept = {t for t, _ in new_stripped}
            for ln in old_lines:
                self.assertIn(ln, kept, f"{rel}: line removed: {ln[:80]}")
        if not checked:
            self.skipTest("no base ref available")


class TestRubricFiles(unittest.TestCase):
    def test_every_doc_type_has_valid_rubric_with_both_kinds(self) -> None:
        for t in rubric.DOC_TYPES:
            crit = rubric.load(t)
            self.assertTrue(any(c.kind == "judged" for c in crit), t)
            self.assertTrue(any(c.kind == "deterministic" for c in crit) or t == "requirements-intake", t)
