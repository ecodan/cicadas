# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

import re
import tomllib
import unittest
from pathlib import Path

REPO: Path = Path(__file__).resolve().parents[1]


class TestVersionConsistency(unittest.TestCase):
    def test_pyproject_readme_and_release_notes_agree(self) -> None:
        version = tomllib.loads((REPO / "pyproject.toml").read_text())["project"]["version"]
        self.assertIn(f"**Version {version}**", (REPO / "README.md").read_text())
        self.assertRegex((REPO / "release-notes.md").read_text(), rf"^## v{re.escape(version)}$".replace("^", "(?m)^", 1))

    def test_path_notes_and_quick_start_placement(self) -> None:
        for rel in ("src/cicadas/SKILL.md", "src/cicadas/headless/HEADLESS.md"):
            head = "\n".join((REPO / rel).read_text().splitlines()[:25])
            self.assertIn("`cicadas` command is on your PATH", head, rel)
        readme = (REPO / "README.md").read_text()
        self.assertLess(readme.index("## Quick Start (first project)"), readme.index("### Installation"))
        for needle in ("pipx install", "install-skill", "cicadas init", "start an initiative", "Headless mode"):
            self.assertIn(needle, readme)


if __name__ == "__main__":
    unittest.main()
