# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "src" / "cicadas" / "templates"


def procedure_text() -> str:
    """The whole agent procedure: the core SKILL.md plus every operations and reference file."""
    base = ROOT / "src" / "cicadas"
    parts = [(base / "SKILL.md").read_text(encoding="utf-8")]
    parts += [p.read_text(encoding="utf-8") for p in sorted((base / "operations").glob("*.md"))]
    parts.append((base / "reference" / "cli.md").read_text(encoding="utf-8"))
    return "\n".join(parts)


def completion_text() -> str:
    return (ROOT / "src" / "cicadas" / "operations" / "completion.md").read_text(encoding="utf-8")


def _frontmatter_block(path: Path) -> str:
    text = path.read_text()
    lines = text.splitlines()

    while lines and not lines[0].strip():
        lines.pop(0)

    if len(lines) < 3 or lines[0] != "---":
        raise AssertionError(f"{path.name} is missing opening front matter delimiter")

    try:
        end = lines.index("---", 1)
    except ValueError as exc:
        raise AssertionError(f"{path.name} is missing closing front matter delimiter") from exc

    return "\n".join(lines[1:end])


class TestSpecTemplates(unittest.TestCase):
    def test_core_spec_templates_include_context_frontmatter(self):
        expected_keys = [
            "summary:",
            "phase:",
            "when_to_load:",
            "depends_on:",
            "modules:",
            "index:",
            "next_section:",
        ]
        template_names = [
            "prd.md",
            "ux.md",
            "tech-design.md",
            "approach.md",
            "tasks.md",
        ]

        for name in template_names:
            frontmatter = _frontmatter_block(TEMPLATES / name)
            for key in expected_keys:
                self.assertIn(key, frontmatter, msg=f"{name} should include {key}")

    def test_tasks_template_matches_partition_workflow(self):
        text = (TEMPLATES / "tasks.md").read_text()

        self.assertIn("## Partition: feat/{branch-name-1}", text)
        self.assertIn("## Initiative Boundary", text)
        self.assertIn("Open PR: initiative/{initiative-name} -> main", text)
        self.assertNotIn(
            "Open PR: feat/{branch-name-1} -> initiative/{initiative-name}",
            text,
        )

    def test_canon_summary_includes_branch_start_routing_hint(self):
        text = (TEMPLATES / "canon-summary.md").read_text()

        self.assertIn("Branch-start rule:", text)
        self.assertIn("active spec front matter", text)
        self.assertIn("repo-context.md", text)

    def test_adaptive_canon_templates_exist(self):
        for name in [
            "routing-guide.md",
            "slice-summary.md",
            "slice-boundaries.md",
            "slice-architecture.md",
            "slice-invariants.md",
            "slice-change-guide.md",
        ]:
            self.assertTrue((TEMPLATES / name).exists(), msg=f"{name} should exist")

    def test_clarify_module_uses_current_frontmatter_contract(self):
        text = (ROOT / "src" / "cicadas" / "emergence" / "clarify.md").read_text()

        self.assertNotIn("steps_completed", text)
        self.assertIn("refresh front matter", text)
        self.assertIn("summary", text)
        self.assertIn("next_section", text)

    def test_legacy_skill_authoring_docs_are_marked_deprecated(self):
        skill = procedure_text()
        start_flow = (ROOT / "src" / "cicadas" / "emergence" / "start-flow.md").read_text()
        skill_create = (ROOT / "src" / "cicadas" / "emergence" / "skill-create.md").read_text()
        skill_edit = (ROOT / "src" / "cicadas" / "emergence" / "skill-edit.md").read_text()
        skill_template = (TEMPLATES / "skill-SKILL.md").read_text()

        self.assertNotIn('"create a skill"', skill)
        self.assertNotIn('"build a skill"', skill)
        self.assertNotIn('"edit skill"', skill)
        self.assertNotIn("### Deprecated: Skill Authoring", skill)
        self.assertIn("Deprecated for skill authoring", start_flow)
        self.assertIn("> Deprecated:", skill_create)
        self.assertIn("> Deprecated:", skill_edit)
        self.assertIn("> Deprecated:", skill_template)

    def test_task_templates_ask_for_one_gate_per_line(self):
        for name in ["tasks.md", "tweaklet.md", "buglet.md"]:
            text = (TEMPLATES / name).read_text()
            self.assertIn("give each gate its own task line, starting with the action", text.lower(), msg=name)

    def test_no_instruction_syncs_specs_to_finished_code(self):
        """Specs travel one way: the old Reflect rule must not come back in any file agents or people read."""
        old = re.compile(
            r"Reflect Gap|\bcode reality\b|specs? (?:stay |are kept )?current (?:during|via|as)|updated by Reflect"
            r"|without running Reflect|Reflect Before|Reflect completeness|(?:active )?specs (?:must )?match (?:the )?code"
            r"|specs[^.\n]{0,20} in sync with",
            re.IGNORECASE,
        )
        for wording in ("Update active specs to match code reality.", "keeps active specs in sync with code", "active specs must match code"):
            self.assertRegex(wording, old)
        files = [*(ROOT / "src" / "cicadas").rglob("*.md"), *(ROOT / "docs").glob("*.md"), *TEMPLATES.glob("*.json")]
        files += [ROOT / name for name in ("README.md", "CLAUDE.md", "agents.md")]
        files += (ROOT / "src" / "cicadas").rglob("*.py")
        self.assertGreater(len(files), 40)
        for path in files:
            with self.subTest(path.name):
                self.assertIsNone(old.search(path.read_text(encoding="utf-8")))

    def test_final_check_and_amend_are_part_of_completion(self):
        skill = procedure_text()
        steps = completion_text()[completion_text().index("### Complete an Initiative") :]
        self.assertLess(steps.index("emergence/final-check.md"), steps.index("Reconcile canon"))
        self.assertLess(steps.index("report {name} --changes"), steps.index("**Step 4"))
        self.assertIn("Do not put it in the PR description", steps)
        self.assertIn("saves the approved documents in `original/`; commit them with the specs", skill)
        self.assertIn("cicadas.py amend {name} --check", skill)
        headless = (ROOT / "src" / "cicadas" / "headless" / "HEADLESS.md").read_text()
        for text in ("Commit `original/`", "emergence/final-check.md", "--approved-by same"):
            self.assertIn(text, headless)
        prep = (ROOT / "src" / "cicadas" / "companions" / "cicadas-pr-prep" / "SKILL.md").read_text()
        self.assertNotIn("add the output of `cicadas report NAME --changes`", prep)
        self.assertIn("Do not put the comparison with the request in the description", prep)

    def test_canon_prompt_lets_the_code_win(self):
        prompt = (TEMPLATES / "synthesis-prompt.md").read_text()
        self.assertIn("The code wins", prompt)
        self.assertIn("latest amendment", prompt)

    def test_completion_steps_generate_the_report_between_archive_and_commit(self):
        skill = procedure_text()
        completion = completion_text()
        initiative = completion[completion.index("### Complete an Initiative"):]
        tweak = (ROOT / "src" / "cicadas" / "operations" / "tweak-fix.md").read_text()
        lightweight = tweak[tweak.index("### Lightweight Paths"):]
        for section in (initiative, lightweight):
            archive = section.index("cicadas.py archive")
            report = section.index("cicadas.py report", archive)
            self.assertLess(section.index("cicadas.py update-index", archive), report)
            self.assertLess(report, section.index("git commit", archive))
            self.assertIn("--output", section)
        self.assertIn("skipped: reason", skill)

    def test_reviews_go_to_separate_agents(self):
        builder = (ROOT / "src" / "cicadas" / "operations" / "review.md").read_text()
        for wanted in (
            "to its own new agent",
            "Do not wait for the Builder to ask",
            "--by self",
            "Which model",
            "at least as capable",
            "code|security",
            "handoff.md",
            "`initiative/`",
            "Commit first",
            "Never commit `review.md` or `security-review.md`",
        ):
            self.assertIn(wanted, builder)
        guide = (ROOT / "src" / "cicadas" / "emergence" / "code-review.md").read_text()
        for wanted in ("## Security Review", "original/", "handoff.md"):
            self.assertIn(wanted, guide)
        for tool in ("`Task` tool", "`Agent` tool", "Claude", "Codex", "Opus", "Sonnet", "GPT"):
            self.assertNotIn(tool, builder + guide)

    def test_other_instructions_point_to_the_review_rules(self):
        base = ROOT / "src" / "cicadas"
        for name in ("SKILL.md", "implementation.md", "headless/HEADLESS.md", "templates/tasks.md"):
            self.assertIn("operations/review.md", (base / name).read_text(), name)
        skill = (base / "SKILL.md").read_text()
        self.assertNotIn("not written to disk", procedure_text())
        self.assertLessEqual(len(skill), 12000, "the core is read on every turn; keep it small")

    def test_the_command_is_the_default_way_to_review(self):
        base = ROOT / "src" / "cicadas"
        rules = (base / "operations" / "review.md").read_text()
        commands: tuple[str, ...] = ("cicadas.py review code", "cicadas.py review security", "--builder-model")
        for wanted in (*commands, "in the background", "If the command cannot run", "`review_model`"):
            self.assertIn(wanted, rules)
        flow = (base / "emergence" / "start-flow.md").read_text()
        for wanted in ("[Builder gate: review-model]", "init --review-model"):
            self.assertIn(wanted, flow)
        self.assertIn("| `review-model` |", (base / "headless" / "HEADLESS.md").read_text())

    def test_spec_templates_have_no_progress_checklist_or_classification(self) -> None:
        base: Path = ROOT / "src" / "cicadas"
        for name in ("prd", "ux", "tech-design", "technical-brief", "operator-experience"):
            with self.subTest(name=name):
                self.assertNotIn("## Progress", (TEMPLATES / f"{name}.md").read_text())
                self.assertNotIn("progress", (base / "rubrics" / f"{name}.md").read_text().lower())
        for path in (TEMPLATES / "prd.md", base / "emergence" / "clarify.md"):
            self.assertNotIn("classification", path.read_text().lower())
        for name in ("clarify", "ux", "tech-design"):
            module: str = (base / "emergence" / f"{name}.md").read_text()
            self.assertNotIn("**Progress", module)
            self.assertIn('`"done"` after the last', module)

    def test_spec_template_index_points_at_real_headings(self) -> None:
        for name in ("prd", "ux", "tech-design", "technical-brief", "operator-experience"):
            text: str = (TEMPLATES / f"{name}.md").read_text()
            headings: list[str] = re.findall(r'^  \w+: "(## .+)"$', _frontmatter_block(TEMPLATES / f"{name}.md"), re.MULTILINE)
            self.assertTrue(headings)
            for heading in headings:
                with self.subTest(name=name, heading=heading):
                    self.assertRegex(text, rf"(?m)^{re.escape(heading)}")

    def test_drafting_modules_ask_for_plain_writing_that_keeps_requirements(self) -> None:
        for name in ("clarify", "ux", "tech-design", "approach", "tasks"):
            with self.subTest(name=name):
                text: str = (ROOT / "src" / "cicadas" / "emergence" / f"{name}.md").read_text()
                self.assertIn("Write plainly and directly", text)
                self.assertIn("Never drop, merge or blur a requirement, acceptance criterion or \"must not\" to save words", text)


if __name__ == "__main__":
    unittest.main()
