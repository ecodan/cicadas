# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

import install_skill as sk

REPO: Path = Path(__file__).resolve().parents[1]
CLI: Path = REPO / "src" / "cicadas" / "scripts" / "cicadas.py"


class InstallTest(unittest.TestCase):
    def setUp(self) -> None:
        self.home = Path(tempfile.mkdtemp(prefix="skill-home-"))
        self.cwd = Path(tempfile.mkdtemp(prefix="skill-cwd-"))
        self.env: dict[str, str] = {"HOME": str(self.home)}
        self.addCleanup(shutil.rmtree, self.home, True)
        self.addCleanup(shutil.rmtree, self.cwd, True)

    def run_cli(self, *argv: str) -> tuple[int, dict[str, Any]]:
        return sk.run(list(argv), self.env, self.cwd)

    def actions(self, out: dict[str, Any]) -> dict[str, str]:
        return {r["agent"]: r["action"] for r in out["results"]}

    @property
    def claude(self) -> Path:
        return self.home / ".claude" / "skills" / "cicadas"


class TestTargets(InstallTest):
    def test_default_destinations(self) -> None:
        code, out = self.run_cli("--agent", "claude-code,codex,antigravity,rovodev")
        self.assertEqual(code, 0)
        for rel in (".claude/skills/cicadas", ".codex/skills/cicadas", ".agents/skills/cicadas", ".rovodev/skills/cicadas"):
            d = self.home / rel
            for need in ("SKILL.md", "emergence", "rubrics", "headless", "templates", sk.STAMP_NAME):
                self.assertTrue((d / need).exists(), f"{rel}/{need}")

    def test_codex_home_override(self) -> None:
        self.env["CODEX_HOME"] = str(self.home / "elsewhere")
        self.run_cli("--agent", "codex")
        self.assertTrue((self.home / "elsewhere" / "skills" / "cicadas" / "SKILL.md").exists())
        self.assertFalse((self.home / ".codex").exists())

    def test_unknown_agent_exits_1_and_lists_supported(self) -> None:
        code, out = self.run_cli("--agent", "bogus")
        self.assertEqual(code, 1)
        self.assertIn("claude-code", out["error"])
        self.assertEqual(list(self.home.iterdir()), [])

    def test_validation_happens_before_any_write(self) -> None:
        code, _ = self.run_cli("--agent", "claude-code,bogus")
        self.assertEqual(code, 1)
        self.assertFalse(self.claude.exists())

    def test_cursor_needs_project(self) -> None:
        self.assertEqual(self.run_cli("--agent", "cursor")[0], 1)
        code, out = self.run_cli("--agent", "cursor", "--project")
        self.assertEqual(code, 0)
        rule = self.cwd / ".cursor" / "rules" / "cicadas.mdc"
        self.assertEqual(rule.read_text(), (sk.SOURCE_DIR / "SKILL.md").read_text())

    def test_all_skips_cursor_with_a_note(self) -> None:
        code, out = self.run_cli("--agent", "all")
        self.assertEqual(code, 0)
        self.assertNotIn("cursor", self.actions(out))
        self.assertTrue(any("cursor" in n for n in out["notes"]))

    def test_dest_needs_one_agent(self) -> None:
        self.assertEqual(self.run_cli("--agent", "codex,claude-code", "--dest", str(self.cwd))[0], 1)
        code, _ = self.run_cli("--agent", "codex", "--dest", str(self.cwd / "skills"))
        self.assertEqual(code, 0)
        self.assertTrue((self.cwd / "skills" / "cicadas" / "SKILL.md").exists())


class TestDecisionTable(InstallTest):
    def test_absent_installs_and_second_run_is_unchanged(self) -> None:
        self.run_cli("--agent", "claude-code")
        stamp = self.claude / sk.STAMP_NAME
        before = (stamp.read_text(), stamp.stat().st_mtime_ns, (self.claude / "SKILL.md").stat().st_mtime_ns)
        code, out = self.run_cli("--agent", "claude-code")
        self.assertEqual((code, self.actions(out)["claude-code"]), (0, "unchanged"))
        self.assertEqual(before, (stamp.read_text(), stamp.stat().st_mtime_ns, (self.claude / "SKILL.md").stat().st_mtime_ns))

    def test_stamped_different_version_is_outdated_then_updated(self) -> None:
        self.run_cli("--agent", "claude-code")
        stamp = self.claude / sk.STAMP_NAME
        data = json.loads(stamp.read_text())
        data["version"] = "0.0.1"
        stamp.write_text(json.dumps(data))
        (self.claude / "SKILL.md").write_text("old")
        self.assertEqual(self.actions(self.run_cli("--agent", "claude-code")[1])["claude-code"], "outdated")
        self.assertEqual((self.claude / "SKILL.md").read_text(), "old")
        self.assertEqual(self.actions(self.run_cli("--agent", "claude-code", "--update")[1])["claude-code"], "updated")
        self.assertEqual((self.claude / "SKILL.md").read_text(), (sk.SOURCE_DIR / "SKILL.md").read_text())

    def test_foreign_directory_skipped_and_force_replaces(self) -> None:
        self.claude.mkdir(parents=True)
        (self.claude / "mine.txt").write_text("keep")
        for extra in ((), ("--update",)):
            self.assertEqual(self.actions(self.run_cli("--agent", "claude-code", *extra)[1])["claude-code"], "skipped")
        self.assertTrue((self.claude / "mine.txt").exists())
        self.assertEqual(self.actions(self.run_cli("--agent", "claude-code", "--force")[1])["claude-code"], "replaced")
        self.assertFalse((self.claude / "mine.txt").exists())

    def test_foreign_symlink_skipped_and_force_replaces(self) -> None:
        other = self.cwd / "other"
        other.mkdir()
        self.claude.parent.mkdir(parents=True)
        self.claude.symlink_to(other)
        self.assertEqual(self.actions(self.run_cli("--agent", "claude-code", "--update")[1])["claude-code"], "skipped")
        self.assertTrue(self.claude.is_symlink())
        self.run_cli("--agent", "claude-code", "--force")
        self.assertFalse(self.claude.is_symlink())
        self.assertTrue((self.claude / "SKILL.md").exists())

    def test_link_mode_and_copy_over_link(self) -> None:
        self.assertEqual(self.actions(self.run_cli("--agent", "claude-code", "--link")[1])["claude-code"], "installed")
        self.assertTrue(self.claude.is_symlink())
        self.assertEqual(self.actions(self.run_cli("--agent", "claude-code", "--link")[1])["claude-code"], "unchanged")
        self.assertEqual(self.actions(self.run_cli("--agent", "claude-code")[1])["claude-code"], "skipped")
        self.assertEqual(self.actions(self.run_cli("--agent", "claude-code", "--force")[1])["claude-code"], "replaced")
        self.assertFalse(self.claude.is_symlink())

    def test_edited_source_tree_counts_as_changed(self) -> None:
        self.run_cli("--agent", "claude-code")
        stamp = self.claude / sk.STAMP_NAME
        data = json.loads(stamp.read_text())
        data["tree_hash"] = "different"
        stamp.write_text(json.dumps(data))
        self.assertEqual(self.actions(self.run_cli("--agent", "claude-code")[1])["claude-code"], "outdated")


class TestOtherModes(InstallTest):
    def test_dry_run_writes_nothing(self) -> None:
        code, out = self.run_cli("--agent", "claude-code,codex", "--dry-run")
        self.assertEqual(code, 0)
        self.assertEqual(set(self.actions(out).values()), {"would-be-installed"})
        self.assertEqual(list(self.home.iterdir()), [])

    def test_uninstall_removes_only_owned(self) -> None:
        self.run_cli("--agent", "claude-code,codex")
        foreign = self.home / ".agents" / "skills" / "cicadas"
        foreign.mkdir(parents=True)
        (foreign / "x").write_text("x")
        code, out = self.run_cli("--agent", "claude-code,codex,antigravity,rovodev", "--uninstall")
        self.assertEqual(code, 0)
        acts = self.actions(out)
        self.assertEqual((acts["claude-code"], acts["codex"], acts["antigravity"], acts["rovodev"]), ("removed", "removed", "skipped", "absent"))
        self.assertFalse(self.claude.exists())
        self.assertTrue((foreign / "x").exists())

    def test_uninstall_removes_link_to_source(self) -> None:
        self.run_cli("--agent", "claude-code", "--link")
        self.assertEqual(self.actions(self.run_cli("--agent", "claude-code", "--uninstall")[1])["claude-code"], "removed")
        self.assertFalse(self.claude.is_symlink())

    def test_caches_are_not_copied(self) -> None:
        cache = sk.SOURCE_DIR / "scripts" / "__pycache__"
        cache.mkdir(exist_ok=True)
        self.run_cli("--agent", "claude-code")
        self.assertFalse((self.claude / "scripts" / "__pycache__").exists())

    def test_installed_copy_passes_validate_skill(self) -> None:
        self.run_cli("--agent", "claude-code")
        r = subprocess.run([sys.executable, str(CLI), "validate-skill", str(self.claude)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class TestSubprocess(InstallTest):
    def test_cli_json_and_idempotence(self) -> None:
        env = {**os.environ, "HOME": str(self.home)}
        for expected in ("installed", "unchanged"):
            r = subprocess.run([sys.executable, str(CLI), "install-skill", "--agent", "claude-code,codex", "--json"], capture_output=True, text=True, env=env)
            self.assertEqual(r.returncode, 0, r.stderr)
            out = json.loads(r.stdout)
            self.assertEqual({x["action"] for x in out["results"]}, {expected})
        r = subprocess.run([sys.executable, str(CLI), "install-skill", "--agent", "bogus"], capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 1)
        self.assertIn("claude-code", r.stderr)


if __name__ == "__main__":
    unittest.main()
