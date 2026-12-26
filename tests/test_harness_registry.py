# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

import datetime
import unittest

import harness_registry as hr


class TestRegistryConsistency(unittest.TestCase):
    def test_names_and_aliases_are_unique(self) -> None:
        seen: list[str] = []
        for h in hr.REGISTRY:
            seen.append(h.name)
            seen.extend(h.aliases)
        self.assertEqual(len(seen), len(set(seen)), "duplicate name or alias")

    def test_no_name_or_alias_is_a_selector(self) -> None:
        for h in hr.REGISTRY:
            for n in (h.name, *h.aliases):
                self.assertNotIn(n, hr.SELECTORS)

    def test_status_values(self) -> None:
        for h in hr.REGISTRY:
            self.assertIn(h.status, (hr.SUPPORTED, hr.EXPERIMENTAL), h.name)

    def test_supported_entries_cite_source_and_iso_date(self) -> None:
        for h in hr.supported():
            self.assertTrue(h.source_url.startswith("https://"), h.name)
            datetime.date.fromisoformat(h.verified)

    def test_every_entry_has_a_user_or_project_dir(self) -> None:
        for h in hr.REGISTRY:
            self.assertTrue(h.user_dir or h.project_dir, h.name)

    def test_paths_are_relative_and_clean(self) -> None:
        for h in hr.REGISTRY:
            for p in (h.user_dir, h.project_dir, *h.reads_user, *h.reads_project, *h.legacy_user_dirs, *h.legacy_rule_files):
                if p is not None:
                    self.assertFalse(p.startswith("/") or ".." in p.split("/") or p.endswith("/"), f"{h.name}: {p}")

    def test_user_base_values(self) -> None:
        for h in hr.REGISTRY:
            self.assertIn(h.user_base, ("home", "xdg"), h.name)


class TestKnownEntries(unittest.TestCase):
    def test_codex_uses_shared_path_and_keeps_old_one_as_legacy(self) -> None:
        h = hr.find("codex")
        assert h is not None
        self.assertEqual(h.user_dir, ".agents/skills")
        self.assertEqual(h.project_dir, ".agents/skills")
        self.assertIn(".codex/skills", h.legacy_user_dirs)

    def test_cursor_is_native_skills_with_legacy_rule(self) -> None:
        h = hr.find("cursor")
        assert h is not None
        self.assertEqual((h.user_dir, h.project_dir), (".cursor/skills", ".cursor/skills"))
        self.assertIn(".cursor/rules/cicadas.mdc", h.legacy_rule_files)

    def test_cursor_is_experimental_until_docs_are_readable(self) -> None:
        h = hr.find("cursor")
        assert h is not None
        self.assertFalse(h.is_supported)

    def test_antigravity_uses_documented_config_path(self) -> None:
        h = hr.find("antigravity")
        assert h is not None
        self.assertEqual(h.user_dir, ".gemini/config/skills")
        self.assertEqual(h.project_dir, ".agents/skills")

    def test_opencode_uses_xdg_base(self) -> None:
        h = hr.find("opencode")
        assert h is not None
        self.assertEqual(h.user_base, "xdg")

    def test_rovodev_has_no_project_dir(self) -> None:
        h = hr.find("rovodev")
        assert h is not None
        self.assertIsNone(h.project_dir)

    def test_original_five_agents_are_registered(self) -> None:
        for n in ("claude-code", "codex", "antigravity", "rovodev", "cursor"):
            self.assertIsNotNone(hr.find(n), n)

    def test_shared_target_exists(self) -> None:
        h = hr.find(hr.SHARED_NAME)
        assert h is not None
        self.assertTrue(h.is_supported)
        self.assertEqual(h.user_dir, ".agents/skills")


class TestLookup(unittest.TestCase):
    def test_find_by_alias(self) -> None:
        self.assertEqual(hr.find("gemini").name, "gemini-cli")  # type: ignore[union-attr]
        self.assertEqual(hr.find("claude").name, "claude-code")  # type: ignore[union-attr]

    def test_find_unknown_is_none(self) -> None:
        self.assertIsNone(hr.find("nope"))

    def test_resolve_selection_dedupes_and_reports_unknown(self) -> None:
        got, unknown = hr.resolve_selection(["gemini", "gemini-cli", "codex", "bogus", "all"])
        self.assertEqual([h.name for h in got], ["gemini-cli", "codex"])
        self.assertEqual(unknown, ["bogus", "all"])

    def test_supported_subset_excludes_experimental(self) -> None:
        names = hr.supported_names()
        self.assertIn("claude-code", names)
        self.assertNotIn("cursor", names)
        self.assertNotIn("rovodev", names)
        self.assertEqual(set(names) | {h.name for h in hr.REGISTRY if not h.is_supported}, set(hr.all_names()))


if __name__ == "__main__":
    unittest.main()
