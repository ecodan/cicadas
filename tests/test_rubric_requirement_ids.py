# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

from pathlib import Path

import rubric
from base import CicadasTest


class TestRequirementIdParsing(CicadasTest):
    def _misses(self, folder: Path, tasks_text: str) -> list[str]:
        tasks: Path = folder / "tasks.md"
        tasks.write_text(tasks_text)
        return [f.message for f in rubric.run_deterministic(tasks, "tasks", folder) if f.criterion == "tasks.cover-requirements"]

    def test_titled_bold_id_is_a_requirement(self) -> None:
        d = self.root / "titled"
        d.mkdir()
        (d / "prd.md").write_text("## Functional Requirements\n\n**FR-2.1:** Export.\n\n**FR-2.3 (Complexity Upgrade):** Upgrade.\n")
        misses = self._misses(d, "## Partition: feat/a\n\n- [ ] Implement FR-2.1 <!-- id: 1 -->\n")
        self.assertEqual(misses, ["requirement FR-2.3 is not referenced by any task"])

    def test_ids_in_fenced_code_blocks_are_not_requirements(self) -> None:
        d = self.root / "fenced-prd"
        d.mkdir()
        (d / "prd.md").write_text("**FR-1.1:** Export.\n\n```markdown\n**FR-9.9:** Example only.\n```\n")
        misses = self._misses(d, "## Partition: feat/a\n\n- [ ] Implement FR-1.1 <!-- id: 1 -->\n")
        self.assertEqual(misses, [])

    def test_fenced_reference_does_not_cover_a_requirement(self) -> None:
        d = self.root / "fenced-tasks"
        d.mkdir()
        (d / "prd.md").write_text("**FR-1.1:** Export.\n")
        misses = self._misses(d, "## Partition: feat/a\n\n```\n- [ ] Implement FR-1.1\n```\n\n- [ ] Do other work <!-- id: 1 -->\n")
        self.assertEqual(misses, ["requirement FR-1.1 is not referenced by any task"])

    def test_hyphenated_heading_id_is_read_whole(self) -> None:
        d = self.root / "hyphen-heading"
        d.mkdir()
        (d / "technical-brief.md").write_text("## Requirements\n\n### FR-auth-login Sign in\n\n- Acceptance: signs in.\n")
        misses = self._misses(d, "## Partition: feat/a\n\n- [ ] Implement FR-auth-login <!-- id: 1 -->\n")
        self.assertEqual(misses, [])

    def test_hyphenated_bold_id_is_read_whole(self) -> None:
        d = self.root / "hyphen-bold"
        d.mkdir()
        (d / "prd.md").write_text("**FR-auth-login:** Sign in.\n")
        misses = self._misses(d, "## Partition: feat/a\n\n- [ ] Implement FR-auth-login <!-- id: 1 -->\n")
        self.assertEqual(misses, [])
        misses = self._misses(d, "## Partition: feat/a\n\n- [ ] Implement FR-auth <!-- id: 1 -->\n")
        self.assertEqual(misses, ["requirement FR-auth-login is not referenced by any task"])

    def test_hyphenated_suffix_is_not_a_reference_to_its_prefix(self) -> None:
        d = self.root / "hyphen-suffix"
        d.mkdir()
        (d / "prd.md").write_text("**FR-1.1:** Export.\n")
        misses = self._misses(d, "## Partition: feat/a\n\n- [ ] Implement FR-1.1-retry <!-- id: 1 -->\n")
        self.assertEqual(misses, ["requirement FR-1.1 is not referenced by any task"])

    def test_uppercase_words_are_not_requirement_ids(self) -> None:
        d = self.root / "uppercase-words"
        d.mkdir()
        (d / "technical-brief.md").write_text("## Design\n\n### FRONTEND setup\n\n- Acceptance: builds.\n")
        (d / "prd.md").write_text("**FRAMEWORK NOTES:** Background only.\n")
        misses = self._misses(d, "## Partition: feat/a\n\n- [ ] Set up the build <!-- id: 1 -->\n")
        self.assertEqual(misses, [])

    def test_tilde_fenced_ids_are_not_requirements(self) -> None:
        d = self.root / "tilde-fence"
        d.mkdir()
        (d / "prd.md").write_text("**FR-1.1:** Export.\n\n~~~markdown\n**FR-9.9:** Example only.\n~~~\n")
        misses = self._misses(d, "## Partition: feat/a\n\n- [ ] Implement FR-1.1 <!-- id: 1 -->\n")
        self.assertEqual(misses, [])

    def test_stray_fence_marker_mid_line_does_not_hide_a_later_block(self) -> None:
        d = self.root / "stray-fence"
        d.mkdir()
        (d / "prd.md").write_text("**FR-1.1:** Export.\n\n**FR-2.2:** Import.\n")
        misses = self._misses(d, "## Partition: feat/a\n\n- [ ] Do FR-1.1 ``` note <!-- id: 1 -->\n\n```bash\nFR-2.2\n```\n")
        self.assertEqual(misses, ["requirement FR-2.2 is not referenced by any task"])

    def test_longer_outer_fence_keeps_inner_examples_hidden(self) -> None:
        d = self.root / "nested-fence"
        d.mkdir()
        (d / "prd.md").write_text("````markdown\n```\n**FR-9.9:** example\n```\n````\n\n**FR-1.1:** Export.\n")
        misses = self._misses(d, "## Partition: feat/a\n\n- [ ] Implement FR-1.1 <!-- id: 1 -->\n")
        self.assertEqual(misses, [])

    def test_info_string_line_does_not_close_a_fence(self) -> None:
        d = self.root / "info-close"
        d.mkdir()
        (d / "prd.md").write_text("```bash\n```python\n**FR-9.9:** example\n```\n```\n\n**FR-1.1:** Export.\n")
        misses = self._misses(d, "## Partition: feat/a\n\n- [ ] Implement FR-1.1 <!-- id: 1 -->\n")
        self.assertEqual(misses, [])

    def test_inline_backtick_span_at_line_start_is_not_a_fence(self) -> None:
        d = self.root / "inline-span"
        d.mkdir()
        (d / "prd.md").write_text("```npm test``` runs the suite.\n\n**FR-1.1:** Export.\n\n```bash\n**FR-2.2:** Import.\n```\n")
        misses = self._misses(d, "## Partition: feat/a\n\n- [ ] Implement FR-1.1 <!-- id: 1 -->\n")
        self.assertEqual(misses, [])

    def test_unclosed_fence_does_not_hide_requirements(self) -> None:
        d = self.root / "unclosed"
        d.mkdir()
        (d / "prd.md").write_text("**FR-1.1:** Export.\n\n```\n**FR-9.9:** Still a requirement.\n")
        misses = self._misses(d, "## Partition: feat/a\n\n- [ ] Implement FR-1.1 <!-- id: 1 -->\n")
        self.assertEqual(misses, ["requirement FR-9.9 is not referenced by any task"])

    def test_html_comment_does_not_cite_a_requirement(self) -> None:
        d = self.root / "comment-cite"
        d.mkdir()
        (d / "prd.md").write_text("**FR-1.1:** Export.\n")
        tasks = (
            "## Partition: feat/a\n\n<!-- Cite every requirement ID (e.g. FR-1.1 from prd.md) in the task. -->\n"
            "- [ ] Set up the build <!-- id: 1 -->\n"
        )
        misses = self._misses(d, tasks)
        self.assertEqual(misses, ["requirement FR-1.1 is not referenced by any task"])

    def test_unicode_line_separator_does_not_open_a_fence(self) -> None:
        d = self.root / "u2028"
        d.mkdir()
        (d / "prd.md").write_text("**FR-1.1:** Export.\n\u2028```\n**FR-9.9:** Visible requirement.\n```\n")
        misses = self._misses(d, "## Partition: feat/a\n\n- [ ] Implement FR-1.1 <!-- id: 1 -->\n")
        self.assertEqual(misses, ["requirement FR-9.9 is not referenced by any task"])

    def test_indented_four_or_more_is_not_a_fence(self) -> None:
        d = self.root / "indented"
        d.mkdir()
        (d / "prd.md").write_text("**FR-1.1:** Export.\n\n      ```\n**FR-9.9:** Visible requirement.\n      ```\n")
        misses = self._misses(d, "## Partition: feat/a\n\n- [ ] Implement FR-1.1 <!-- id: 1 -->\n")
        self.assertEqual(misses, ["requirement FR-9.9 is not referenced by any task"])

    def test_hyphenated_range_cites_both_ends(self) -> None:
        d = self.root / "range"
        d.mkdir()
        (d / "prd.md").write_text("**FR-1.1:** Export.\n\n**FR-1.3:** Import.\n")
        misses = self._misses(d, "## Partition: feat/a\n\n- [ ] Build the pair (FR-1.1-FR-1.3) <!-- id: 1 -->\n")
        self.assertEqual(misses, [])

    def test_carriage_return_only_line_endings_split_lines(self) -> None:
        ids = rubric._requirement_ids("Intro.\r**FR-1.1:** Export.\r```\r**FR-9.9:** Example.\r```\r**FR-2.2:** Import.\r")
        self.assertEqual(ids, {"FR-1.1", "FR-2.2"})

    def test_indented_heading_is_a_requirement(self) -> None:
        d = self.root / "indented-heading"
        d.mkdir()
        (d / "technical-brief.md").write_text("## Design\n\n  ### FR-1 Export\n\n- Acceptance: exports.\n")
        misses = self._misses(d, "## Partition: feat/a\n\n- [ ] Implement FR-2 <!-- id: 1 -->\n")
        self.assertEqual(misses, ["requirement FR-1 is not referenced by any task"])

    def test_fence_inside_html_comment_does_not_hide_later_text(self) -> None:
        d = self.root / "comment-fence"
        d.mkdir()
        (d / "prd.md").write_text("<!--\n```\n-->\n**FR-2.1:** Visible.\n```\nnotes\n```\n")
        misses = self._misses(d, "## Partition: feat/a\n\n- [ ] Do other work <!-- id: 1 -->\n")
        self.assertEqual(misses, ["requirement FR-2.1 is not referenced by any task"])

    def test_fenced_citation_inside_blockquote_does_not_count(self) -> None:
        d = self.root / "quote-fence"
        d.mkdir()
        (d / "prd.md").write_text("**FR-1.1:** Export.\n")
        misses = self._misses(d, "## Partition: feat/a\n\n> ```\n> FR-1.1\n> ```\n\n- [ ] Do other work <!-- id: 1 -->\n")
        self.assertEqual(misses, ["requirement FR-1.1 is not referenced by any task"])

    def test_comment_marker_in_code_span_does_not_hide_a_heading(self) -> None:
        d = self.root / "span-comment"
        d.mkdir()
        (d / "technical-brief.md").write_text(
            "Use `<!--` to open a comment.\n\n### FR-7 Visible\n\n- Acceptance: visible.\n\nClose with `-->` here.\n"
        )
        misses = self._misses(d, "## Partition: feat/a\n\n- [ ] Do other work <!-- id: 1 -->\n")
        self.assertEqual(misses, ["requirement FR-7 is not referenced by any task"])

    def test_empty_comment_marker_does_not_hide_the_rest(self) -> None:
        d = self.root / "empty-comment"
        d.mkdir()
        (d / "technical-brief.md").write_text("<!-->\n### FR-1 Visible\n\n- Acceptance: visible.\n")
        misses = self._misses(d, "## Partition: feat/a\n\n- [ ] Do other work <!-- id: 1 -->\n")
        self.assertEqual(misses, ["requirement FR-1 is not referenced by any task"])

    def test_empty_comment_then_bold_requirement_is_visible(self) -> None:
        d = self.root / "empty-then-bold"
        d.mkdir()
        (d / "prd.md").write_text("<!--->\n\n**FR-6:** Title\n\n<!-- later -->\n")
        misses = self._misses(d, "## Partition: feat/a\n\n- [ ] Do other work <!-- id: 1 -->\n")
        self.assertEqual(misses, ["requirement FR-6 is not referenced by any task"])
