# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

import json
import subprocess
import sys
from pathlib import Path

from base import CicadasTest, SCRIPTS_DIR


CLI_PATH = SCRIPTS_DIR / "cicadas.py"


class TestCicadasCli(CicadasTest):
    def _run_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(CLI_PATH), *args],
            cwd=self.root,
            text=True,
            capture_output=True,
        )

    def test_top_level_help_lists_known_commands(self):
        result = self._run_cli("--help")

        self.assertEqual(result.returncode, 0)
        self.assertIn("status", result.stdout)
        self.assertIn("check", result.stdout)
        self.assertIn("kickoff", result.stdout)
        self.assertIn("create-lifecycle", result.stdout)
        self.assertNotIn("graph", result.stdout)
        self.assertNotIn("create_lifecycle", result.stdout)
        self.assertNotIn("open_pr", result.stdout)

    def test_status_dispatches_to_existing_script(self):
        self.init_git()

        result = self._run_cli("status")

        self.assertEqual(result.returncode, 0)
        self.assertIn("Project:", result.stdout)
        self.assertIn("Active Initiatives", result.stdout)

    def test_unknown_subcommand_returns_non_zero(self):
        result = self._run_cli("does-not-exist")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("usage:", result.stderr)

    def test_advanced_subcommand_help_is_available(self):
        for command in ("create-lifecycle", "validate-skill", "get-events", "report"):
            result = self._run_cli(command, "--help")
            self.assertEqual(result.returncode, 0, msg=f"{command} help should succeed")
            self.assertIn("usage:", result.stdout)

    def test_create_lifecycle_mutation_path_works_via_cli(self):
        self.init_git()
        draft_dir = self.cicadas_dir / "drafts" / "demo-cli"
        draft_dir.mkdir(parents=True)

        result = self._run_cli("create-lifecycle", "demo-cli", "--no-pr-features")

        self.assertEqual(result.returncode, 0)
        lifecycle_path = draft_dir / "lifecycle.json"
        self.assertTrue(lifecycle_path.exists())
        payload = json.loads(lifecycle_path.read_text())
        self.assertFalse(payload["pr_boundaries"]["features"])

    def test_create_lifecycle_feature_prs_are_opt_in_via_cli(self):
        """No flag means one final PR; --pr-features turns the feature boundary on."""
        self.init_git()
        for name, flags, expected in (("no-flag", [], False), ("with-flag", ["--pr-features"], True)):
            with self.subTest(name=name):
                result = self._run_cli("create-lifecycle", name, *flags)
                self.assertEqual(result.returncode, 0, msg=result.stderr)
                payload = json.loads((self.cicadas_dir / "drafts" / name / "lifecycle.json").read_text())
                steps = {s["id"]: s for s in payload["steps"]}
                self.assertEqual(payload["pr_boundaries"]["features"], expected)
                self.assertEqual(steps["complete_feature"].get("opens_pr", False), expected)
                self.assertTrue(payload["pr_boundaries"]["initiatives"])

    def test_update_index_forwards_option_style_args_via_cli(self):
        result = self._run_cli(
            "update-index",
            "--branch",
            "feat/cli",
            "--summary",
            "cli message",
            "--modules",
            "cli_mod",
        )

        self.assertEqual(result.returncode, 0)
        index_path = self.cicadas_dir / "index.json"
        payload = json.loads(index_path.read_text())
        self.assertEqual(payload["entries"][-1]["branch"], "feat/cli")
        self.assertEqual(payload["entries"][-1]["summary"], "cli message")
        self.assertEqual(payload["entries"][-1]["modules"], ["cli_mod"])
