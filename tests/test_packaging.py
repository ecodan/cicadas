# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

"""Wheel contents and a clean-virtualenv smoke test of the installed `cicadas` command (real build, real venv)."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

REPO: Path = Path(__file__).resolve().parents[1]
CLI: Path = REPO / "src" / "cicadas" / "scripts" / "cicadas.py"
PYPI: str = "https://pypi.org/simple"


def build_wheel(out: Path) -> Path | None:
    """Build the wheel with uv; None when the backend cannot be fetched (offline)."""
    if shutil.which("uv") is None:
        return None
    r = subprocess.run(["uv", "build", "--wheel", "--index-url", PYPI, "-o", str(out)], cwd=REPO, capture_output=True, text=True)
    wheels = sorted(out.glob("cicadas-*.whl"))
    return wheels[0] if r.returncode == 0 and wheels else None


class TestVersionFlag(unittest.TestCase):
    def test_version_flag_from_checkout(self) -> None:
        r = subprocess.run([sys.executable, str(CLI), "--version"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0)
        pyproject = (REPO / "pyproject.toml").read_text()
        self.assertIn(f'version = "{r.stdout.strip()}"', pyproject)


class TestWheel(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = Path(tempfile.mkdtemp(prefix="cicadas-wheel-"))
        cls.wheel = build_wheel(cls.tmp / "dist")

    @classmethod
    def tearDownClass(cls) -> None:
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def setUp(self) -> None:
        if self.wheel is None:
            self.skipTest("wheel could not be built (uv missing or build backend unavailable offline)")

    def test_wheel_contains_whole_skill_and_nothing_else(self) -> None:
        names = zipfile.ZipFile(self.wheel).namelist()
        for required in ("SKILL.md", "implementation.md", "emergence/clarify.md", "templates/prd.md", "rubrics/prd.md", "headless/HEADLESS.md",
                         "scripts/cicadas.py", "scripts/hooks/pre-commit", "_cli.py", "__init__.py",
                         "companions/cicadas-pr-prep/SKILL.md", "companions/cicadas-pr-prep/scripts/pr_prep.py",
                         "operations/feature.md", "reference/cli.md"):
            self.assertIn(f"cicadas/{required}", names)
        for n in names:
            self.assertTrue(n.startswith(("cicadas/", "cicadas-")), n)
            self.assertNotIn("__pycache__", n)
            self.assertFalse(n.startswith(("tests/", "evals/", ".cicadas/")), n)

    def test_installed_command_works_in_clean_venv(self) -> None:
        venv = self.tmp / "venv"
        subprocess.run(["uv", "venv", "--python", sys.executable, str(venv)], check=True, capture_output=True)
        py = venv / "bin" / "python"
        r = subprocess.run(["uv", "pip", "install", "--python", str(py), "--index-url", PYPI, str(self.wheel)], capture_output=True, text=True)
        if r.returncode != 0:
            self.skipTest(f"cannot install dependencies offline: {r.stderr[-200:]}")
        cicadas = str(venv / "bin" / "cicadas")
        env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}  # the repo scripts dir would shadow the package
        v = subprocess.run([cicadas, "--version"], capture_output=True, text=True, env=env)
        self.assertEqual(v.returncode, 0, v.stderr)
        self.assertIn(f'version = "{v.stdout.strip()}"', (REPO / "pyproject.toml").read_text())
        proj = self.tmp / "proj"
        proj.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=proj, check=True)
        self.assertEqual(subprocess.run([cicadas, "init", "--no-tutorial"], cwd=proj, capture_output=True, text=True, env=env).returncode, 0)
        (proj / ".cicadas" / "drafts" / "x").mkdir(parents=True)
        (proj / ".cicadas" / "drafts" / "x" / "requirements.md").write_text("# R\n")
        for argv in (["status"], ["headless", "configure", "x", "headless=true", "build_type=initiative", "initiative_profile=technical", "requirements=requirements.md", "--json"]):
            p = subprocess.run([cicadas, *argv], cwd=proj, capture_output=True, text=True, env=env)
            self.assertEqual(p.returncode, 0, f"{argv}: {p.stdout[-300:]} {p.stderr[-300:]}")
        self.assertTrue((proj / ".cicadas" / "registry.json").exists())


if __name__ == "__main__":
    unittest.main()
