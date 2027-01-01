"""Contract for the short review and tweak/fix instructions: size caps, one reader per file, and commands that run."""

import io
import re
import subprocess
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import open_pr
from base import CicadasTest

SHIPPED: Path = Path(__file__).resolve().parent.parent / "src" / "cicadas"
CAPS: dict[str, int] = {
    "operations/review.md": 4_000,
    "emergence/code-review.md": 14_500,
    "operations/tweak-fix.md": 6_500,
    "emergence/tweak.md": 1_500,
    "emergence/bug-fix.md": 1_500,
}


def read(name: str) -> str:
    return (SHIPPED / name).read_text(encoding="utf-8")


class TestLeanPaths(unittest.TestCase):
    def test_files_stay_under_their_caps(self) -> None:
        for name, cap in CAPS.items():
            with self.subTest(name):
                self.assertLessEqual(len(read(name)), cap)

    def test_the_tweak_path_does_not_pull_in_the_long_files(self) -> None:
        path: str = read("operations/tweak-fix.md")
        for long_file in ("emergence/start-flow.md", "operations/feature.md", "emergence/code-review.md", "{cicadas-dir}/implementation.md"):
            self.assertNotIn(long_file, path)

    def test_the_tweak_path_keeps_the_stops_it_shares_with_implementation_rules(self) -> None:
        path: str = read("operations/tweak-fix.md")
        rules: str = read("implementation.md")
        for text in ("Waiting for merge approval before continuing.",):
            self.assertIn(text, path)
            self.assertIn(text, rules)
        for text in ("declared modules, **stop**", "stop for the Builder's approval", "must both pass"):
            self.assertIn(text, path)

    def test_the_reviewer_guide_keeps_every_check(self) -> None:
        guide: str = read("emergence/code-review.md")
        checks: dict[str, str] = {
            "a": "Task Completeness",
            "b": "Acceptance Criteria",
            "c": "Architectural Conformance",
            "d": "Module Scope",
            "e": "Spec Amendments",
            "f": "Security Scan",
            "g": "Correctness Scan",
            "h": "Code Quality",
        }
        for letter, title in checks.items():
            self.assertIn(f"**{letter}. {title}**", guide)
        for text in ("Run checks **a through f**", "## Security Review", "## Output Format", "False-positive discipline", "**Verdict: BLOCK**"):
            self.assertIn(text, guide)
        self.assertNotIn("HEAD master", guide)

    def test_tweak_gate_markers_are_present(self) -> None:
        markers: set[str] = set(re.findall(r"\[Builder gate: ([a-z-]+)\]", read("operations/tweak-fix.md")))
        self.assertEqual(markers, {"scope-gate", "start-name", "start-pr", "start-lifecycle-rebuild", "review-model", "no-proceed-without-approval"})


class TestTweakCommandsRun(CicadasTest):
    def run_ok(self, command: str) -> str:
        result: subprocess.CompletedProcess[str] = subprocess.run(command, shell=True, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, f"{command}\n{result.stdout}\n{result.stderr}")
        return result.stdout

    def test_the_documented_commands_go_from_kickoff_to_archive(self) -> None:
        """Reviews recorded before the archive must still count for `open-pr` after it."""
        self.init_git()
        subprocess.run(["git", "add", "-A"], check=True, capture_output=True)
        subprocess.run(["git", "commit", "-qm", "state", "--allow-empty"], check=True, capture_output=True)
        draft: Path = Path(".cicadas/drafts/demo")
        draft.mkdir(parents=True)
        (draft / "tweaklet.md").write_text("# t\n", encoding="utf-8")
        blocks: list[str] = re.findall(r"```\n(.*?)```", read("operations/tweak-fix.md"), re.S)
        commands: list[str] = [line for block in blocks for line in block.splitlines()]
        self.assertGreaterEqual(len(commands), 6)
        for command in commands:
            filled: str = command.replace("{cicadas-dir}", str(SHIPPED)).replace("{name}", "demo").replace("{fix|tweak}", "tweak")
            filled = filled.replace("python ", f"{sys.executable} ", 1)
            self.run_ok(filled)
            if " branch tweak/demo" in filled:
                for kind in ("code", "security"):
                    record: str = f"{sys.executable} {SHIPPED}/scripts/cicadas.py record review demo --kind {kind}"
                    self.run_ok(f"{record} --verdict pass --by separate --model m --builder-model m")
        self.assertFalse(Path(".cicadas/active/demo").exists())
        out: io.StringIO = io.StringIO()
        with redirect_stdout(out):
            code: int = open_pr._check_review_verdict(Path.cwd(), "tweak/demo")
        self.assertEqual(code, 0, out.getvalue())
        self.assertNotIn("[WARN]", out.getvalue())


if __name__ == "__main__":
    unittest.main()
