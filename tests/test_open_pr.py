# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

import io
import json
import os
import runpy
import subprocess
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import open_pr
from base import CicadasTest


class TestOpenPr(CicadasTest):
    def test_open_pr_not_git_prints_message(self):
        """Without git repo, open_pr prints message and returns 1."""
        f = io.StringIO()
        with redirect_stdout(f):
            code = open_pr.open_pr(base_branch="main")
        self.assertEqual(code, 1)
        self.assertIn("Not a git repository", f.getvalue())

    def test_open_pr_fallback_no_cli(self):
        """In a git repo with no gh/glab on PATH and no Bitbucket remote, prints fallback."""
        self.init_git()
        subprocess.run(["git", "checkout", "-b", "feat/my-feat"], cwd=self.root, check=True, capture_output=True)

        # Restrict PATH to system dirs so neither gh nor glab is found — tests real shutil.which
        # detection logic without patching the function itself.
        old_path = os.environ.get("PATH", "")
        try:
            os.environ["PATH"] = "/usr/bin:/bin"
            f = io.StringIO()
            with redirect_stdout(f):
                code = open_pr.open_pr(base_branch="master")
        finally:
            os.environ["PATH"] = old_path

        self.assertEqual(code, 0)
        self.assertIn("No PR CLI found", f.getvalue())

    def test_bitbucket_pr_url_parsing(self):
        """_bitbucket_pr_url builds URL from HTTPS and SSH remote formats."""
        url = open_pr._bitbucket_pr_url("https://bitbucket.org/ws/proj", "feat/foo", "main")
        self.assertEqual(url, "https://bitbucket.org/ws/proj/pull-requests/new?source=feat/foo&dest=main")
        for remote in ("git@bitbucket.org:ws/proj.git", "https://user@bitbucket.org/ws/proj.git", "ssh://git@bitbucket.org/ws/proj.git"):
            with self.subTest(remote=remote):
                url = open_pr._bitbucket_pr_url(remote, "feat/bar", "master")
                self.assertEqual(url, "https://bitbucket.org/ws/proj/pull-requests/new?source=feat/bar&dest=master")

    def test_bitbucket_pr_url_non_bitbucket_returns_none(self):
        """_bitbucket_pr_url returns None for non-Bitbucket remotes."""
        self.assertIsNone(open_pr._bitbucket_pr_url("https://github.com/u/r", "feat/x", "main"))
        self.assertIsNone(open_pr._bitbucket_pr_url("", "feat/x", "main"))

    def _run_main_with_stub_gh(self, code: int, *flags: str) -> str:
        """Run open_pr as __main__ with hints forced on and a stub gh; return everything printed."""
        self.init_git()
        subprocess.run(["git", "checkout", "-b", "feat/test"], cwd=self.root, check=True, capture_output=True)
        stub: Path = self.root / "stub-bin" / "gh"
        stub.parent.mkdir()
        stub.write_text(f"#!/bin/sh\nexit {code}\n")
        stub.chmod(0o755)
        buf = io.StringIO()
        with (
            patch.dict(os.environ, {"PATH": f"{stub.parent}:/usr/bin:/bin"}),
            patch("sys.argv", ["open_pr.py", "--base", "main", *flags]),
            patch("sys.stdout") as mock_stdout,
            patch("builtins.print", side_effect=lambda *a, **kw: buf.write(" ".join(str(x) for x in a) + "\n")),
        ):
            mock_stdout.isatty.return_value = True
            with self.assertRaises(SystemExit) as ctx:
                runpy.run_module("open_pr", run_name="__main__", alter_sys=True)
        self.assertEqual(ctx.exception.code, 1 if code else 0)
        return buf.getvalue()

    def test_open_pr_hint_present_when_run_as_main(self):
        """After a PR opens on a TTY, the next-step hint is printed."""
        self.assertIn("Next: merge the PR, then complete the initiative", self._run_main_with_stub_gh(0))

    def test_open_pr_hint_suppressed_with_no_hints_flag(self):
        """--no-hints suppresses the hint after a successful open."""
        self.assertNotIn("Next: merge the PR", self._run_main_with_stub_gh(0, "--no-hints"))

    def test_open_pr_hint_not_printed_after_failure(self):
        """A failed open must not tell the Builder to merge the PR."""
        self.assertNotIn("Next: merge the PR", self._run_main_with_stub_gh(1))


SCRIPT: Path = Path(open_pr.__file__).resolve()


class TestOpenPrHostCli(CicadasTest):
    """Run open_pr.py as a real process against stub host CLIs on a PATH that has no real ones."""

    def setUp(self) -> None:
        super().setUp()
        self.init_git()
        subprocess.run(["git", "checkout", "-q", "-b", "feat/x"], cwd=self.root, check=True)
        registry: dict = {"initiatives": {"demo": {}}, "branches": {"feat/x": {"initiative": "demo"}}}
        (self.cicadas_dir / "registry.json").write_text(json.dumps(registry))
        (self.cicadas_dir / "active" / "demo").mkdir()
        self.bin: Path = self.root / "stub-bin"
        self.bin.mkdir()

    def _stub(self, name: str, code: int = 0, stderr: str = "") -> None:
        """Install a stub that records its arguments, one per line, then exits with `code`."""
        path: Path = self.bin / name
        path.write_text(f'#!/bin/sh\nprintf \'%s\\n\' "$@" > "{self.bin}/{name}.args"\necho "{stderr}" >&2\nexit {code}\n')
        path.chmod(0o755)

    def _args(self, name: str) -> list[str]:
        return (self.bin / f"{name}.args").read_text().splitlines()

    def _called(self, name: str) -> bool:
        return (self.bin / f"{name}.args").exists()

    def _run(self, *args: str) -> subprocess.CompletedProcess:
        env: dict[str, str] = {**os.environ, "PATH": f"{self.bin}:/usr/bin:/bin"}
        cmd: list[str] = [sys.executable, str(SCRIPT), "--base", "main", *args]
        return subprocess.run(cmd, cwd=self.root, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True)

    def _events(self) -> str:
        path: Path = self.cicadas_dir / "active" / "demo" / "events.jsonl"
        return path.read_text() if path.exists() else ""

    def _remote(self, url: str) -> None:
        subprocess.run(["git", "remote", "add", "origin", url], cwd=self.root, check=True)

    def test_cli_failure_is_reported_and_stops(self) -> None:
        for name in ("gh", "glab"):
            with self.subTest(cli=name):
                for old in self.bin.iterdir():
                    old.unlink()
                self._stub(name, code=4, stderr="host says no")
                result = self._run()
                self.assertEqual(result.returncode, 1)
                self.assertIn("host says no", result.stderr)
                self.assertIn(f"{name} failed (exit 4)", result.stdout)
                self.assertNotIn("No PR CLI found", result.stdout)
                self.assertNotIn("pr.opened", self._events())

    def test_gh_failure_does_not_try_glab(self) -> None:
        self._stub("gh", code=1)
        self._stub("glab")
        self.assertEqual(self._run().returncode, 1)
        self.assertFalse(self._called("glab"))

    def test_gh_success_fills_from_commits_and_records_event(self) -> None:
        self._stub("gh")
        result = self._run()
        self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
        self.assertEqual(self._args("gh"), ["pr", "create", "--base", "main", "--head", "feat/x", "--fill"])
        self.assertIn("pr.opened", self._events())

    def test_gh_receives_title_and_body_file(self) -> None:
        self._stub("gh")
        (self.root / "body.md").write_text("Body")
        self.assertEqual(self._run("--title", "My title", "--body-file", "body.md").returncode, 0)
        args: list[str] = self._args("gh")
        self.assertEqual(args[args.index("--title") + 1], "My title")
        self.assertEqual(Path(args[args.index("--body-file") + 1]).resolve(), (self.root / "body.md").resolve())

    def test_glab_runs_without_prompts_or_pushing(self) -> None:
        self._stub("glab")
        (self.root / "body.md").write_text("Body text")
        result = self._run("--title", "T", "--body-file", "body.md")
        self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
        expected: str = "mr create --target-branch main --source-branch feat/x --fill --yes --push=false --title T --description"
        self.assertEqual(self._args("glab"), [*expected.split(), "Body text"])
        self.assertIn("pr.opened", self._events())

    def test_missing_body_file_is_an_error_before_any_host(self) -> None:
        self._stub("gh")
        self._remote("https://bitbucket.org/ws/proj.git")
        result = self._run("--body-file", "nope.md")
        self.assertEqual(result.returncode, 1)
        self.assertIn("nope.md", result.stdout)
        self.assertFalse(self._called("gh"))

    def test_bitbucket_remote_wins_over_installed_gh(self) -> None:
        self._stub("gh")
        self._remote("https://user@bitbucket.org/ws/proj.git")
        result = self._run()
        self.assertEqual(result.returncode, 0)
        self.assertIn("https://bitbucket.org/ws/proj/pull-requests/new", result.stdout)
        self.assertFalse(self._called("gh"))
        self.assertNotIn("pr.opened", self._events())

    def test_no_cli_keeps_manual_text_and_exit_zero(self) -> None:
        result = self._run()
        self.assertEqual(result.returncode, 0)
        self.assertIn("No PR CLI found", result.stdout)


if __name__ == "__main__":
    unittest.main()
