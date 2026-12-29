# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

import os
import shlex
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent.parent
INSTALL_SCRIPT = REPO_ROOT / "install.sh"


class TestInstallScript(unittest.TestCase):
    def setUp(self):
        self.test_dir = Path(tempfile.mkdtemp())
        self.repo_dir = self.test_dir / "repo"
        self.repo_dir.mkdir()
        self.install_dir = self.repo_dir / ".cicadas-skill" / "cicadas"
        self.install_dir.mkdir(parents=True)
        (self.install_dir / "SKILL.md").write_text("---\nname: cicadas\ndescription: Test skill.\n---\n")
        self.home_dir = self.test_dir / "home"
        self.home_dir.mkdir()

    def tearDown(self):
        shutil.rmtree(self.test_dir)

    def _run_setup_agents(self, agents: str, extra_env: dict | None = None) -> subprocess.CompletedProcess:
        env = os.environ.copy()
        env["HOME"] = str(self.home_dir)
        if extra_env:
            env.update(extra_env)
        command = (
            f"source {shlex.quote(str(INSTALL_SCRIPT))}; "
            f"setup_agents {shlex.quote(str(self.install_dir))} {shlex.quote(agents)}"
        )
        return subprocess.run(
            ["bash", "-lc", command],
            cwd=self.repo_dir,
            env=env,
            text=True,
            capture_output=True,
            check=False,
        )

    def test_cursor_gets_one_combined_rule_with_every_operation_file(self):
        (self.install_dir / "operations").mkdir()
        (self.install_dir / "reference").mkdir()
        (self.install_dir / "operations" / "feature.md").write_text(
            "---\nsummary: \"Feature: moved.\"\nread_when: \"Read when.\"\n---\n\n### Feature procedure\nStep one.\n"
        )
        (self.install_dir / "reference" / "cli.md").write_text("---\nsummary: \"CLI.\"\nread_when: \"Read.\"\n---\n\n## CLI\n")
        result = self._run_setup_agents("cursor")

        self.assertEqual(result.returncode, 0, result.stderr)
        rule = (self.repo_dir / ".cursor" / "rules" / "cicadas.mdc").read_text()
        self.assertTrue(rule.startswith("---\nname: cicadas\n"))
        self.assertIn("### Feature procedure\nStep one.", rule)
        self.assertIn("## CLI", rule)
        self.assertNotIn("read_when:", rule)
        self.assertLess(rule.index("name: cicadas"), rule.index("### Feature procedure"))
        self.assertLess(rule.index("### Feature procedure"), rule.index("## CLI"))

    def test_codex_agent_accepted_with_custom_codex_home(self):
        codex_home = self.test_dir / "custom-codex-home"
        result = self._run_setup_agents("codex", {"CODEX_HOME": str(codex_home)})

        self.assertEqual(result.returncode, 0, result.stderr)
        dest = codex_home / "skills" / "cicadas"
        self.assertTrue(dest.is_symlink())
        self.assertEqual(dest.resolve(), self.install_dir.resolve())
        self.assertIn("Restart Codex to pick up the new skill.", result.stdout)

    def test_codex_uses_home_default_when_codex_home_unset(self):
        result = self._run_setup_agents("codex")

        self.assertEqual(result.returncode, 0, result.stderr)
        dest = self.home_dir / ".codex" / "skills" / "cicadas"
        self.assertTrue(dest.is_symlink())
        self.assertEqual(dest.resolve(), self.install_dir.resolve())

    def test_codex_symlink_target_is_absolute(self):
        result = self._run_setup_agents("codex")

        self.assertEqual(result.returncode, 0, result.stderr)
        dest = self.home_dir / ".codex" / "skills" / "cicadas"
        self.assertTrue(dest.is_symlink())
        self.assertTrue(os.path.isabs(os.readlink(dest)))

    def test_multiple_agents_keep_existing_integrations_working(self):
        result = self._run_setup_agents("claude-code,codex")

        self.assertEqual(result.returncode, 0, result.stderr)
        claude_dest = self.repo_dir / ".claude" / "skills" / "cicadas"
        codex_dest = self.home_dir / ".codex" / "skills" / "cicadas"
        self.assertTrue(claude_dest.is_symlink())
        self.assertTrue(codex_dest.is_symlink())
        self.assertEqual(codex_dest.resolve(), self.install_dir.resolve())

    def add_companion(self) -> Path:
        source = self.install_dir / "companions" / "cicadas-pr-prep"
        source.mkdir(parents=True)
        (source / "SKILL.md").write_text("---\nname: cicadas-pr-prep\ndescription: Test.\n---\n")
        return source.resolve()

    def shell(self, command: str) -> subprocess.CompletedProcess:
        """Run install.sh functions with the relative install folder the installer uses by default."""
        env = {**os.environ, "HOME": str(self.home_dir)}
        env.pop("CODEX_HOME", None)
        command = f"source {shlex.quote(str(INSTALL_SCRIPT))}; {command}"
        result = subprocess.run(["bash", "-c", command], cwd=self.repo_dir, env=env, text=True, capture_output=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def skill_folders(self) -> list[Path]:
        project = [self.repo_dir / d / "skills" for d in (".claude", ".agents", ".rovodev")]
        return [*project, self.home_dir / ".codex" / "skills"]

    SETUP = "setup_agents .cicadas-skill/cicadas claude-code,antigravity,rovodev,codex"
    REFRESH = "refresh_companion_links .cicadas-skill/cicadas"

    def test_companions_are_linked_beside_the_main_skill(self):
        source = self.add_companion()
        for _ in range(2):  # a second run changes nothing
            self.shell(self.SETUP)
            for folder in self.skill_folders():
                self.assertEqual((folder / "cicadas").resolve(), self.install_dir.resolve())
                self.assertTrue((folder / "cicadas-pr-prep").is_symlink())
                self.assertEqual((folder / "cicadas-pr-prep").resolve(), source)

    def test_update_links_companions_only_where_the_main_link_is_ours(self):
        self.shell(self.SETUP)
        elsewhere = self.test_dir / "elsewhere"
        elsewhere.mkdir()
        other = self.repo_dir / ".rovodev" / "skills" / "cicadas"
        other.unlink()
        other.symlink_to(elsewhere)
        source = self.add_companion()
        self.shell(self.REFRESH)
        found = {f.parent.name: (f / "cicadas-pr-prep") for f in self.skill_folders()}
        self.assertFalse(os.path.lexists(found.pop(".rovodev")))
        for link in found.values():
            self.assertEqual(link.resolve(), source)

    def test_a_folder_or_link_the_installer_did_not_create_stays(self):
        self.add_companion()
        self.shell(self.SETUP)
        mine = self.test_dir / "mine"
        mine.mkdir()
        folders = [f / "cicadas-pr-prep" for f in self.skill_folders()]
        for dest in folders:
            dest.unlink()
        folders[0].mkdir()
        (folders[0] / "mine.txt").write_text("keep")
        folders[1].symlink_to(mine)
        folders[2].symlink_to(self.test_dir / "gone")  # dangling, but still not ours
        folders[3].symlink_to(mine)
        for command in (self.SETUP, self.REFRESH):
            out = self.shell(command).stdout
            self.assertEqual(out.count("not created by this installer"), 4, out)
            self.assertEqual([p.name for p in folders[0].iterdir()], ["mine.txt"])
            self.assertEqual([os.readlink(f) for f in folders[1:]], [str(mine), str(self.test_dir / "gone"), str(mine)])
        self.assertEqual(list(mine.iterdir()), [])

    def test_installer_runs_from_stdin_with_nounset_enabled(self):
        fake_bin = self.test_dir / "bin"
        fake_bin.mkdir()

        fake_curl = fake_bin / "curl"
        fake_curl.write_text(
            "#!/usr/bin/env bash\n"
            "set -euo pipefail\n"
            "output=''\n"
            "while [[ $# -gt 0 ]]; do\n"
            "  case \"$1\" in\n"
            "    -o) output=\"$2\"; shift 2 ;;\n"
            "    *) shift ;;\n"
            "  esac\n"
            "done\n"
            "touch \"$output\"\n"
        )

        fake_unzip = fake_bin / "unzip"
        fake_unzip.write_text(
            "#!/usr/bin/env bash\n"
            "set -euo pipefail\n"
            "dest=''\n"
            "while [[ $# -gt 0 ]]; do\n"
            "  case \"$1\" in\n"
            "    -d) dest=\"$2\"; shift 2 ;;\n"
            "    *) shift ;;\n"
            "  esac\n"
            "done\n"
            "mkdir -p \"$dest/cicadas-master/src/cicadas/scripts\"\n"
            "printf '%s\\n' '---' 'name: cicadas' 'description: Test skill.' '---' > \"$dest/cicadas-master/src/cicadas/SKILL.md\"\n"
            "printf '%s\\n' 'print(\"initialized\")' > \"$dest/cicadas-master/src/cicadas/scripts/init.py\"\n"
            "mkdir -p \"$dest/cicadas-master/src/cicadas/companions/cicadas-pr-prep\"\n"
            "touch \"$dest/cicadas-master/src/cicadas/companions/cicadas-pr-prep/SKILL.md\"\n"
        )

        fake_curl.chmod(0o755)
        fake_unzip.chmod(0o755)

        env = os.environ.copy()
        env["HOME"] = str(self.home_dir)
        env["PATH"] = f"{fake_bin}{os.pathsep}{env['PATH']}"
        env.pop("CODEX_HOME", None)

        subprocess.run(["git", "init"], cwd=self.repo_dir, check=True, capture_output=True, text=True)
        result = subprocess.run(
            ["bash", "-s", "--", "--agent", "codex"],
            input=INSTALL_SCRIPT.read_text(),
            cwd=self.repo_dir,
            env=env,
            text=True,
            capture_output=True,
            check=False,
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Installation complete", result.stdout)
        self.assertTrue((self.home_dir / ".codex" / "skills" / "cicadas").is_symlink())
        companion = self.home_dir / ".codex" / "skills" / "cicadas-pr-prep"
        self.assertTrue((companion / "SKILL.md").exists())

        companion.unlink()
        update = ["bash", "-s", "--", "--update"]
        result = subprocess.run(update, input=INSTALL_SCRIPT.read_text(), cwd=self.repo_dir, env=env, text=True, capture_output=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((companion / "SKILL.md").exists())


if __name__ == "__main__":
    unittest.main()
