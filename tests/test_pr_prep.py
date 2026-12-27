# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

"""The cicadas-pr-prep companion: its script runs as a subprocess on real git repositories."""

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import ModuleType
from typing import Any

import review
import validate_skill
from base import CicadasTest

REPO: Path = Path(__file__).resolve().parents[1]
SKILL_DIR: Path = REPO / "src" / "cicadas" / "companions" / "cicadas-pr-prep"
SCRIPT: Path = SKILL_DIR / "scripts" / "pr_prep.py"
# Built by repetition so this file never contains a real conflict marker.
OURS: str = "<" * 7 + " ours"
THEIRS: str = ">" * 7 + " theirs"

APPROACH: str = """# Approach: Alpha

### Partition 1: One → `feat/one`

#### Acceptance Criteria
- [ ] Adds work
- [ ] Prints a greeting
  that spans two lines <!-- NEEDS MANUAL REVIEW -->

### Partition 2: Two → `feat/one-more`

#### Acceptance Criteria
- [ ] Belongs to the second partition
"""
TASKS: str = """# Tasks: Alpha

## Partition: feat/one

- [x] Build it <!-- id: 1 -->
- [ ] Open PR: feat/one -> initiative/alpha <!-- id: 2 -->

## Partition: feat/one-more

- [ ] Later work <!-- id: 3 -->

## Initiative Boundary

- [ ] Open PR: initiative/alpha -> main <!-- id: 100 -->
"""


def load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("pr_prep", SCRIPT)
    assert spec is not None and spec.loader is not None
    module: ModuleType = importlib.util.module_from_spec(spec)
    sys.modules["pr_prep"] = module
    spec.loader.exec_module(module)
    return module


def review_text(heading: str = "feat/one", verdict: str = "PASS", extra: str = "") -> str:
    return f"## Code Review: {heading}\n\n{extra}\n\n**Verdict: {verdict}**\n"


class PrepTest(CicadasTest):
    def setUp(self) -> None:
        super().setUp()
        self.root = self.root.resolve()
        self.registry: dict[str, Any] = {"initiatives": {}, "branches": {}}
        self.init_git()

    def git(self, *args: str, cwd: Path | None = None) -> str:
        r = subprocess.run(["git", *args], cwd=cwd or self.root, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, f"git {args}: {r.stderr}")
        return r.stdout.strip()

    def write(self, rel: str, text: str) -> Path:
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
        return p

    def commit(self, message: str, **files: str) -> str:
        """Commit everything; keyword names use __ for / and _dot_ for a dot."""
        for rel, text in files.items():
            self.write(rel.replace("__", "/").replace("_dot_", "."), text)
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", message)
        return self.git("rev-parse", "HEAD")

    def commit_file(self, rel: str, text: str, message: str = "change") -> str:
        self.write(rel, text)
        return self.commit(message)

    def save_registry(self) -> None:
        self.write(".cicadas/registry.json", json.dumps(self.registry))

    def start_initiative(self, name: str = "alpha") -> None:
        self.git("checkout", "-q", "-b", f"initiative/{name}")
        self.registry["initiatives"][name] = {"intent": f"Do {name}"}
        self.save_registry()
        self.write(f".cicadas/active/{name}/approach.md", APPROACH)
        self.write(f".cicadas/active/{name}/tasks.md", TASKS)
        self.commit(f"kick off {name}")

    def start_feature(self, branch: str = "feat/one", initiative: str = "alpha") -> None:
        self.registry["branches"][branch] = {"intent": "One", "initiative": initiative, "modules": []}
        self.save_registry()
        self.commit(f"register {branch}")
        self.git("checkout", "-q", "-b", branch)

    def start_plain(self, branch: str = "topic") -> None:
        self.git("checkout", "-q", "-b", branch)

    def add_origin(self) -> Path:
        bare = Path(tempfile.mkdtemp(prefix="prep-origin-"))
        self.addCleanup(shutil.rmtree, bare, True)
        self.git("init", "-q", "--bare", str(bare))
        self.git("remote", "add", "origin", str(bare))
        self.git("push", "-q", "origin", "--all")
        return bare

    def raw(self, *args: str, env: dict[str, str] | None = None, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args], cwd=cwd or self.root, capture_output=True, text=True, env={**os.environ, **(env or {})}
        )

    def prep(self, *args: str, code: int | None = None, env: dict[str, str] | None = None) -> dict[str, Any]:
        r = self.raw(*args, "--json", env=env)
        if code is not None:
            self.assertEqual(r.returncode, code, r.stdout + r.stderr)
        return json.loads(r.stdout)

    def levels(self, out: dict[str, Any], level: str) -> str:
        return "\n".join(f["message"] for f in out["findings"] if f["level"] == level)

    def gate(self, command: str = "true", name: str = "tests", *extra: str, code: int | None = 0) -> dict[str, Any]:
        return self.prep("gate", name, "--source", "README.md", "--run", command, *extra, code=code)

    def record(self, code: int | None = 0, **data: Any) -> dict[str, Any]:
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump(data, f)
        self.addCleanup(os.unlink, f.name)
        return self.prep("record", "--from", f.name, code=code)

    def item(self, status: str = "pass", evidence: str = "seen in app.py:1") -> dict[str, str]:
        return {"status": status, "evidence": evidence}

    def evidence(self) -> dict[str, Any]:
        return json.loads(next((self.root / ".pr-prep").glob("*/evidence.json")).read_text())

    def lcov(self, *records: tuple[str, dict[int, int]]) -> str:
        return "".join(f"TN:\nSF:{p}\n" + "".join(f"DA:{n},{h}\n" for n, h in lines.items()) + "end_of_record\n" for p, lines in records)

    def report(self, text: str, name: str = "lcov.info") -> str:
        """A coverage report in the evidence folder, newer than HEAD."""
        path = self.write(f".pr-prep/{name}", text)
        future = time.time() + 5
        os.utime(path, (future, future))
        return f".pr-prep/{name}"

    def reviewed_feature(self) -> None:
        self.start_initiative()
        self.start_feature()
        self.commit_file("app.py", "x = 1\ny = 2\n", "add app")
        self.commit_file(".cicadas/active/alpha/review.md", review_text(), "review")

    def record_all(self, **overrides: dict[str, str]) -> None:
        required: list[dict[str, str]] = self.prep("check")["required"]
        items: dict[str, dict[str, str]] = {r["id"]: self.item() for r in required}
        items.update({k.replace("_", "-"): v for k, v in overrides.items()})
        self.record(title="Add app", risks=[{"where": "app.py:1", "why": "new", "breaks": "startup"}], items=items)

    def make_ready(self) -> None:
        """Everything needed for a plain READY on the current branch."""
        self.gate("true")
        self.prep("coverage", "--report", self.report(self.lcov(("app.py", {1: 1, 2: 1}))), code=0)
        self.record_all()


class TestDetection(PrepTest):
    def test_feature_branch_uses_its_initiative_as_base(self) -> None:
        self.reviewed_feature()
        out = self.prep("check", code=0)
        got = (out["branch"], out["base"], out["target"], out["initiative"])
        self.assertEqual(got, ("feat/one", "initiative/alpha", "initiative/alpha", "alpha"))
        self.assertEqual(len(out["commits"]), 2)
        self.assertEqual([r["id"] for r in out["required"]], ["ac-1", "ac-2", "reflect", "docs", "qa"])
        self.assertEqual(out["required"][1]["text"], "Prints a greeting that spans two lines")

    def test_origin_version_of_the_base_is_preferred(self) -> None:
        self.reviewed_feature()
        self.add_origin()
        out = self.prep("check", code=0)
        self.assertEqual((out["base"], out["target"]), ("origin/initiative/alpha", "initiative/alpha"))

    def test_local_base_ahead_of_origin_is_a_note(self) -> None:
        self.start_initiative()
        self.add_origin()
        self.commit_file("earlier.py", "z = 1\n", "merged locally, not pushed")
        self.start_feature()
        self.commit_file("app.py", "x = 1\n")
        out = self.prep("check")
        self.assertIn("initiative/alpha has 2 commit(s) that origin/initiative/alpha lacks", self.levels(out, "note"))
        self.assertEqual(len(out["commits"]), 3)
        local = self.prep("check", "--base", "initiative/alpha")
        self.assertEqual(len(local["commits"]), 1)
        self.assertNotIn("lacks", self.levels(local, "note"))

    def test_an_explicit_base_is_remembered(self) -> None:
        self.reviewed_feature()
        self.assertEqual(self.prep("check", "--base", "main")["base"], "main")
        self.assertEqual(self.prep("check")["base"], "main")
        self.assertEqual(self.gate()["base"], "main")

    def test_initiative_branch_counts_every_partition(self) -> None:
        self.start_initiative()
        out = self.prep("check", code=1)
        self.assertEqual(out["target"], "main")
        self.assertEqual([r["id"] for r in out["required"]], ["ac-1", "ac-2", "ac-3", "reflect", "docs", "qa"])
        self.assertIn("Later work", self.levels(out, "block"))
        self.assertNotIn("Open PR", self.levels(out, "block"))

    def test_fix_and_tweak_use_their_own_specs(self) -> None:
        for kind, spec in (("fix", "buglet.md"), ("tweak", "tweaklet.md")):
            with self.subTest(kind):
                self.git("checkout", "-q", "main")
                self.git("checkout", "-q", "-b", f"{kind}/small")
                self.registry["branches"] = {f"{kind}/small": {"intent": "Make it small", "modules": []}}
                self.save_registry()
                self.commit_file(f".cicadas/active/small/{spec}", "# S\n\n## Tasks\n- [x] Done\n- [ ] Not done\n", "spec")
                out = self.prep("check", code=1)
                self.assertEqual((out["target"], out["initiative"]), ("main", "small"))
                self.assertIn("Not done", self.levels(out, "block"))
                self.assertIn("review.md", self.levels(out, "note"))
                self.assertEqual([r["id"] for r in out["required"]], ["ac-1", "reflect", "docs", "qa"])
                self.assertIn("Make it small", out["required"][0]["text"])

    def test_branch_without_an_initiative(self) -> None:
        self.start_plain()
        self.commit_file("app.py", "x = 1\n")
        out = self.prep("check", code=0)
        self.assertIsNone(out["initiative"])
        self.assertIn("there was no spec to check against", self.levels(out, "note"))
        self.assertEqual([r["id"] for r in out["required"]], ["docs", "qa"])

    def test_repository_without_cicadas(self) -> None:
        self.git("rm", "-r", "-q", ".cicadas")
        self.commit("drop state")
        shutil.rmtree(self.root / ".cicadas", ignore_errors=True)
        self.start_plain()
        self.commit_file("app.py", "x = 1\n")
        self.assertIsNone(self.prep("check", code=0)["initiative"])

    def test_archived_specs_are_found_in_both_timestamp_formats(self) -> None:
        for stamp in ("20260101-010101", "20260101010101"):
            with self.subTest(stamp):
                self.git("checkout", "-q", "main")
                self.git("branch", "-D", "initiative/alpha") if self.git("branch", "--list", "initiative/alpha") else None
                self.registry = {"initiatives": {}, "branches": {}}
                self.start_initiative()
                (self.root / ".cicadas" / "archive").mkdir(exist_ok=True)
                self.git("mv", ".cicadas/active/alpha", f".cicadas/archive/{stamp}-alpha")
                self.registry["initiatives"] = {}
                self.save_registry()
                # emit-event leaves such a folder behind after archiving; it holds no spec
                self.commit_file(".cicadas/active/alpha/events.jsonl", "{}\n", "archive")
                out = self.prep("check", code=1)
                self.assertEqual((out["initiative"], out["specs"]), ("alpha", f".cicadas/archive/{stamp}-alpha"))
                self.assertNotIn("work of another initiative", json.dumps(out["findings"]))
                self.assertIn("Later work", self.levels(out, "block"))

    def test_no_partition_section_counts_all_tasks_and_says_so(self) -> None:
        self.start_initiative()
        self.start_feature("feat/other")
        self.commit_file("app.py", "x = 1\n")
        out = self.prep("check", code=1)
        self.assertIn("Later work", self.levels(out, "block"))
        self.assertIn("no section for feat/other", self.levels(out, "note"))

    def test_missing_specs_block_and_a_missing_task_list_is_a_note(self) -> None:
        self.start_initiative()
        self.start_feature()
        self.git("rm", "-q", ".cicadas/active/alpha/tasks.md")
        self.commit("no tasks")
        self.assertIn("No task list", self.levels(self.prep("check", code=1), "note"))
        self.git("rm", "-r", "-q", ".cicadas/active/alpha")
        self.commit("no specs")
        self.assertIn("specs of initiative alpha were not found", self.levels(self.prep("check", code=1), "block"))

    def test_errors_exit_2_with_a_reason(self) -> None:
        self.start_plain()
        self.commit_file("app.py", "x = 1\n")
        r = self.raw("check", "--base", "nope")
        self.assertEqual((r.returncode, r.stdout), (2, ""))
        self.assertIn("nope", r.stderr)
        self.git("checkout", "-q", "main")
        self.assertEqual(self.raw("check").returncode, 2)
        self.git("checkout", "-q", "--detach")
        r = self.raw("check")
        self.assertEqual(r.returncode, 2)
        self.assertIn("detached", r.stderr)
        outside = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, outside, True)
        self.assertEqual(self.raw("check", cwd=outside).returncode, 2)

    def test_no_commits_is_a_blocker(self) -> None:
        self.start_plain()
        self.assertIn("no commits", self.levels(self.prep("check", code=1), "block"))

    def test_text_output(self) -> None:
        self.reviewed_feature()
        out = self.raw("check").stdout
        self.assertIn("Branch feat/one against initiative/alpha (2 commits)", out)
        self.assertIn("ac-1", out)
        self.assertIn("(1 commit)", self.raw("check", "--base", "HEAD~1").stdout)


class TestHygiene(PrepTest):
    def test_commit_touching_another_initiative_blocks(self) -> None:
        self.reviewed_feature()
        for folder in ("drafts/other", "active/other", "archive/20260101-010101-other", "archive/20260101010101-other"):
            with self.subTest(folder):
                sha = self.commit_file(f".cicadas/{folder}/tasks.md", "x\n")
                text = self.levels(self.prep("check", code=1), "block")
                self.assertIn(sha[:7], text)
                self.assertIn(f".cicadas/{folder}/", text)
                self.assertIn("work of another initiative", text)
                self.git("reset", "-q", "--hard", "HEAD~1")

    def test_own_archive_folder_is_not_foreign(self) -> None:
        self.reviewed_feature()
        for folder in ("20260101-010101-alpha", "20260101010101-alpha"):
            self.commit_file(f".cicadas/archive/{folder}/notes.md", "x\n")
        self.assertNotIn("another initiative", json.dumps(self.prep("check")["findings"]))

    def test_name_that_ends_like_this_one_is_still_foreign(self) -> None:
        self.reviewed_feature()
        self.commit_file(".cicadas/archive/20260101-010101-pre-alpha/notes.md", "x\n")
        self.assertIn("another initiative", self.levels(self.prep("check", code=1), "block"))

    def test_foreign_folder_is_a_note_without_an_initiative(self) -> None:
        self.start_plain()
        self.commit_file(".cicadas/active/other/tasks.md", "x\n")
        self.assertIn(".cicadas/active/other/", self.levels(self.prep("check", code=0), "note"))

    def test_headless_commits(self) -> None:
        self.reviewed_feature()
        self.commit("headless(alpha): approved")
        self.assertIn("headless(alpha)", self.levels(self.prep("check", code=0), "note"))
        self.commit("headless(other): approved")
        self.assertIn("headless(other)", self.levels(self.prep("check", code=1), "block"))

    def test_patch_already_in_base_is_a_note(self) -> None:
        self.reviewed_feature()
        self.git("checkout", "-q", "initiative/alpha")
        self.commit_file("other.txt", "so the pick gets its own id\n")
        self.git("cherry-pick", "feat/one~1")
        self.git("checkout", "-q", "feat/one")
        self.assertIn("already in initiative/alpha", self.levels(self.prep("check", code=0), "note"))

    def test_commit_shared_with_another_initiative_is_a_note(self) -> None:
        self.reviewed_feature()
        self.git("branch", "feat/elsewhere")
        self.registry["branches"]["feat/elsewhere"] = {"initiative": "other"}
        self.save_registry()
        self.commit("registry")
        self.assertIn("feat/elsewhere", self.levels(self.prep("check", code=0), "note"))

    def conflicted(self) -> None:
        self.reviewed_feature()
        self.git("checkout", "-q", "initiative/alpha")
        self.commit_file("app.py", "x = 99\n")
        self.git("checkout", "-q", "feat/one")

    def test_conflict_with_base_blocks_and_changes_nothing(self) -> None:
        self.conflicted()
        before = (self.git("status", "--porcelain"), self.git("rev-parse", "HEAD"), (self.root / "app.py").read_text())
        text = self.levels(self.prep("check", code=1), "block")
        self.assertIn("conflict", text)
        self.assertIn("app.py", text)
        self.assertEqual(before, (self.git("status", "--porcelain"), self.git("rev-parse", "HEAD"), (self.root / "app.py").read_text()))

    def old_git(self) -> dict[str, str]:
        """PATH with a git that lacks `merge-tree --write-tree`, as before 2.38; everything else is the real git."""
        bindir = self.root.parent / f"{self.root.name}-bin"
        bindir.mkdir()
        self.addCleanup(shutil.rmtree, bindir, True)
        shim = bindir / "git"
        shim.write_text(
            '#!/bin/sh\nfor a in "$@"; do [ "$a" = merge-tree ] && { echo "usage: git merge-tree" >&2; exit 129; }; done\n'
            f'exec "{shutil.which("git")}" "$@"\n'
        )
        shim.chmod(0o755)
        return {"PATH": f"{bindir}{os.pathsep}{os.environ['PATH']}"}

    def test_unchecked_conflict_state_is_never_plain_ready(self) -> None:
        self.reviewed_feature()
        self.git("checkout", "-q", "initiative/alpha")
        self.commit_file("unrelated.txt", "x\n")
        self.git("checkout", "-q", "feat/one")
        self.make_ready()
        self.assertEqual(self.prep("verdict", code=0)["result"], "READY")
        out = self.prep("verdict", code=0, env=self.old_git())
        self.assertEqual(out["result"], "READY WITH NOTES")
        self.assertIn("Conflict check NOT RUN", "\n".join(out["notes"]))

    def test_old_git_needs_no_check_when_the_base_has_not_moved(self) -> None:
        self.reviewed_feature()
        self.assertNotIn("Conflict check", json.dumps(self.prep("check", code=0, env=self.old_git())["findings"]))

    def test_uncommitted_files_block(self) -> None:
        self.reviewed_feature()
        self.write("new file.txt", "x")
        self.write("app.py", "changed\n")
        text = self.levels(self.prep("check", code=1), "block")
        self.assertIn("new file.txt", text)
        self.assertIn("app.py", text)

    def test_generated_context_file_is_ignored_but_a_users_is_not(self) -> None:
        self.reviewed_feature()
        self.write("context.md", "# Worktree Context\n> Auto-generated by branch.py. Do not commit.\n")
        self.prep("check", code=0)
        self.make_ready()
        self.assertFalse(self.evidence()["items"]["gate:tests"]["dirty"])
        self.assertEqual(self.prep("verdict", code=0)["result"], "READY")
        self.write("context.md", "# My own notes\n")
        self.assertIn("context.md", self.levels(self.prep("check", code=1), "block"))

    def test_added_conflict_markers_block(self) -> None:
        self.reviewed_feature()
        self.commit_file("doc.txt", f"a\n{OURS}\nb\n{THEIRS}\n")
        text = self.levels(self.prep("check", code=1), "block")
        self.assertIn("doc.txt:2", text)
        self.assertIn("doc.txt:4", text)


class TestReview(PrepTest):
    def path(self) -> str:
        return ".cicadas/active/alpha/review.md"

    def test_script_reads_verdicts_like_review_py(self) -> None:
        mod = load_script()
        for text in ("**Verdict: PASS**", "**Verdict:  PASS WITH NOTES**", "**Verdict: BLOCK**", "Verdict: PASS", "", "**Verdict: MAYBE**"):
            self.assertEqual(mod.parse_verdict(text), review.parse_verdict(text), text)

    def test_missing_review_blocks_features_and_initiatives(self) -> None:
        self.start_initiative()
        self.assertIn("No code review", self.levels(self.prep("check", code=1), "block"))
        self.start_feature()
        self.commit_file("app.py", "x = 1\n")
        self.assertIn("No code review", self.levels(self.prep("check", code=1), "block"))

    def test_block_and_pass_with_notes(self) -> None:
        self.reviewed_feature()
        self.commit_file(self.path(), review_text(verdict="PASS WITH NOTES"))
        self.assertIn("PASS WITH NOTES", self.levels(self.prep("check", code=0), "note"))
        self.commit_file(self.path(), review_text(verdict="BLOCK"))
        self.assertIn("BLOCK", self.levels(self.prep("check", code=1), "block"))
        self.commit_file(self.path(), "## Code Review: feat/one\nno verdict\n")
        self.assertIn("no readable verdict", self.levels(self.prep("check", code=1), "block"))

    def test_the_latest_review_by_time_counts_not_the_last_line(self) -> None:
        self.start_initiative()
        old: str = self.git("rev-parse", "HEAD")
        new: str = self.commit_file("app.py", "x = 1\n")
        lines: list[str] = [
            json.dumps({"type": "review", "kind": "code", "verdict": "pass", "by": "separate", "branch": branch, "commit": sha, "timestamp": when})
            for branch, sha, when in (("initiative/alpha", new, "2026-02-02T00:00:00"), ("feat/one", old, "2026-01-01T00:00:00"))
        ]
        self.commit_file(".cicadas/active/alpha/checks.jsonl", "\n".join(lines) + "\n")
        self.assertNotIn("older than the code", self.levels(self.prep("check"), "block"))

    def test_code_after_the_review_makes_it_stale(self) -> None:
        self.reviewed_feature()
        self.commit_file(".cicadas/active/alpha/notes.md", "spec only\n")
        self.prep("check", code=0)
        sha = self.commit_file("app.py", "x = 3\n")
        text = self.levels(self.prep("check", code=1), "block")
        self.assertIn("older than the code", text)
        self.assertIn(sha[:7], text)

    def test_archiving_does_not_refresh_a_stale_review(self) -> None:
        self.reviewed_feature()
        self.commit_file("app.py", "x = 3\n")
        self.git("mv", ".cicadas/active/alpha", ".cicadas/archive/20260101-010101-alpha")
        self.commit("archive")
        self.assertIn("older than the code", self.levels(self.prep("check", code=1), "block"))

    def test_archiving_does_not_age_a_current_review(self) -> None:
        self.reviewed_feature()
        self.git("mv", ".cicadas/active/alpha", ".cicadas/archive/20260101-010101-alpha")
        self.commit("archive")
        self.prep("check", code=0)

    def test_inherited_review_is_stale(self) -> None:
        self.start_initiative()
        self.commit_file(self.path(), review_text(), "earlier review")
        self.start_feature()
        self.commit_file("app.py", "x = 1\n")
        self.assertIn("earlier work", self.levels(self.prep("check", code=1), "block"))

    def test_merging_the_base_after_the_review_keeps_it_current(self) -> None:
        self.reviewed_feature()
        self.git("checkout", "-q", "initiative/alpha")
        self.commit_file("base.py", "b = 1\n")
        self.git("checkout", "-q", "feat/one")
        self.git("merge", "-q", "--no-edit", "initiative/alpha")
        self.prep("check", code=0)

    def test_code_changed_while_resolving_a_merge_makes_it_stale(self) -> None:
        self.reviewed_feature()
        self.git("checkout", "-q", "initiative/alpha")
        self.commit_file("app.py", "x = 99\n")
        self.git("checkout", "-q", "feat/one")
        subprocess.run(["git", "merge", "-q", "initiative/alpha"], cwd=self.root, capture_output=True)
        self.commit_file("app.py", "x = 100\n", "merge base")
        self.assertIn("older than the code", self.levels(self.prep("check", code=1), "block"))

    def test_review_of_another_branch_is_a_note(self) -> None:
        self.reviewed_feature()
        self.commit_file(self.path(), review_text("feat/one-more"))
        self.assertIn("feat/one-more", self.levels(self.prep("check", code=0), "note"))

    def test_missing_or_stale_review_is_a_note_on_a_fix(self) -> None:
        self.start_plain("fix/small")
        self.commit_file(".cicadas/active/small/buglet.md", "# B\n- [x] Done\n")
        self.assertIn("No code review", self.levels(self.prep("check", code=0), "note"))
        self.commit_file(".cicadas/active/small/review.md", review_text("fix/small"))
        self.commit_file("app.py", "x = 1\n")
        self.assertIn("older than the code", self.levels(self.prep("check", code=0), "note"))

    def test_review_that_names_no_branch_is_a_note(self) -> None:
        self.reviewed_feature()
        self.commit_file(self.path(), "**Verdict: PASS**\n")
        self.assertIn("does not say which branch", self.levels(self.prep("check", code=0), "note"))

    def test_review_that_git_ignores_has_no_known_age(self) -> None:
        self.reviewed_feature()
        self.git("rm", "-q", "--cached", self.path())
        self.commit_file(".gitignore", "review.md\n")
        self.assertIn("age cannot be checked", self.levels(self.prep("check", code=0), "note"))

    def test_uncommitted_review_is_current_but_blocks_as_uncommitted(self) -> None:
        self.reviewed_feature()
        self.commit_file("app.py", "x = 3\n")
        self.write(self.path(), review_text(extra="second look"))
        text = self.levels(self.prep("check", code=1), "block")
        self.assertNotIn("older than the code", text)
        self.assertIn("Uncommitted", text)


class TestGate(PrepTest):
    def setUp(self) -> None:
        super().setUp()
        self.start_plain()
        self.commit_file("app.py", "x = 1\n")

    def worktrees(self) -> int:
        return self.git("worktree", "list", "--porcelain").count("worktree ")

    def test_pass_runs_once_and_keeps_the_full_log(self) -> None:
        out = self.gate("for i in $(seq 100); do echo line $i; done")
        self.assertEqual((out["item"]["status"], out["item"]["exit"], out["item"]["source"]), ("pass", 0, "README.md"))
        self.assertEqual((len(out["tail"]), out["tail"][-1]), (40, "line 100"))
        self.assertEqual(len((self.root / out["log"]).read_text().splitlines()), 100)
        self.assertNotIn("attribution", out["item"])

    def test_introduced(self) -> None:
        out = self.gate("test ! -f app.py", code=1)
        self.assertEqual((out["item"]["status"], out["item"]["attribution"]), ("fail", "introduced"))
        self.assertEqual(self.worktrees(), 1)

    def test_fails_at_base(self) -> None:
        self.assertEqual(self.gate("echo broken; exit 3", code=1)["item"]["attribution"], "fails-at-base")
        self.assertEqual(self.worktrees(), 1)

    def test_unknown_when_base_cannot_run(self) -> None:
        # Each command fails here and cannot give a real answer at the merge base.
        for command, extra in (
            ("false", ("--setup", "exit 1")),
            ("test -f app.py || sleep 30; exit 1", ("--timeout", "1")),
            ("no-such-command-here", ()),
            ("test -f app.py && exit 1; exit 126", ()),
        ):
            with self.subTest(command):
                self.assertEqual(self.gate(command, "g", *extra, code=1)["item"]["attribution"], "unknown")
                self.assertEqual(self.worktrees(), 1)

    def test_setup_runs_only_in_the_base_worktree(self) -> None:
        out = self.gate("test -f ready", "g", "--setup", "touch ready", code=1)
        self.assertEqual(out["item"]["attribution"], "introduced")
        self.assertFalse((self.root / "ready").exists())

    def test_timeout_blocks_and_stops_the_whole_process_group(self) -> None:
        out = self.gate("(sleep 3; touch late) & sleep 30", "slow", "--timeout", "1", code=1)
        self.assertEqual((out["item"]["status"], out["item"]["timed_out"]), ("not-run", True))
        self.assertIn("timed out after 1", out["item"]["reason"])
        time.sleep(3)
        self.assertFalse((self.root / "late").exists())
        self.gate("true")
        self.assertIn("slow timed out", "\n".join(self.prep("verdict", code=1)["blockers"]))

    def test_an_observed_failure_cannot_become_not_run(self) -> None:
        not_run = ("--source", "README.md", "--not-run", "too slow")
        self.gate("sleep 30", "slow", "--timeout", "1", code=1)
        self.gate("false", "bad", code=1)
        for name in ("slow", "bad"):
            r = self.raw("gate", name, *not_run)
            self.assertEqual(r.returncode, 2)
            self.assertIn("already", r.stderr)
        self.gate("no-such-command-here", "tool", code=1)  # the tool is missing, so it truly did not run
        self.prep("gate", "tool", *not_run, code=0)

    def test_not_run_needs_a_reason(self) -> None:
        self.assertEqual(self.raw("gate", "e2e", "--source", "README.md", "--not-run", " ").returncode, 2)
        self.assertEqual(self.raw("gate", "e2e", "--source", "README.md").returncode, 2)
        out = self.prep("gate", "e2e", "--source", "README.md", "--not-run", "needs a device", code=0)
        self.assertEqual((out["item"]["status"], out["item"]["reason"]), ("not-run", "needs a device"))
        self.assertIn("NOT RUN", self.raw("gate", "e2e", "--source", "README.md", "--not-run", "needs a device").stdout)

    def test_bad_name_or_source_is_refused(self) -> None:
        self.assertEqual(self.raw("gate", "../x", "--source", "README.md", "--run", "true").returncode, 2)
        r = self.raw("gate", "x", "--source", "memory", "--run", "true")
        self.assertEqual(r.returncode, 2)
        self.assertIn("memory", r.stderr)

    def test_dirty_tree_is_recorded(self) -> None:
        out = self.gate("touch junk.txt")
        self.assertTrue(out["item"]["dirty"])
        self.assertIn("junk.txt", "\n".join(self.prep("verdict", code=1)["blockers"]))

    def test_evidence_folder_ignores_itself(self) -> None:
        before = self.git("status", "--porcelain")
        self.prep("check")
        self.gate("true")
        self.gate("false", "bad", code=1)
        self.prep("verdict", code=1)
        self.assertEqual(before, self.git("status", "--porcelain"))
        self.assertEqual((self.root / ".pr-prep" / ".gitignore").read_text().strip(), "*")

    def test_text_output_of_a_failure(self) -> None:
        r = self.raw("gate", "tests", "--source", "README.md", "--run", "echo boom; exit 1")
        self.assertIn("[WARN] tests failed (exit 1); running at the merge base", r.stdout)
        self.assertIn("boom", r.stdout)
        self.assertIn("fails-at-base", r.stdout)

    def test_works_from_a_subfolder_and_a_linked_worktree(self) -> None:
        (self.root / "sub").mkdir()
        self.assertEqual(self.raw("gate", "t", "--source", "README.md", "--run", "test -f app.py", cwd=self.root / "sub").returncode, 0)
        linked = self.root.parent / f"{self.root.name}-wt"
        self.git("worktree", "add", "-q", "-b", "other", str(linked))
        self.addCleanup(shutil.rmtree, linked, True)
        self.assertEqual(self.raw("gate", "t", "--source", "README.md", "--run", "false", cwd=linked).returncode, 1)
        self.assertTrue((linked / ".pr-prep").exists())

    def test_damaged_evidence_is_an_error(self) -> None:
        self.gate("true")
        next((self.root / ".pr-prep").glob("*/evidence.json")).write_text("{")
        r = self.raw("verdict")
        self.assertEqual(r.returncode, 2)
        self.assertIn("evidence.json", r.stderr)


def cobertura(source: str, *files: tuple[str, dict[int, int]]) -> str:
    classes = "".join(
        f'<class filename="{p}"><methods/><lines>' + "".join(f'<line number="{n}" hits="{h}"/>' for n, h in lines.items()) + "</lines></class>"
        for p, lines in files
    )
    package = f"<packages><package><classes>{classes}</classes></package></packages>"
    return f'<?xml version="1.0" ?><coverage><sources><source>{source}</source></sources>{package}</coverage>'


class TestCoverage(PrepTest):
    def setUp(self) -> None:
        super().setUp()
        self.commit_file("src/pkg/a.py", "a = 1\nb = 2\nc = 3\n")
        self.start_plain()
        self.write("src/pkg/a.py", "a = 1\nB = 2\nc = 3\nd = 4\ne = 5\n\n")
        self.write("src/other.py", "z = 1\n")
        self.commit_file("notes.md", "text\n")

    LINES: dict[int, int] = {1: 1, 2: 1, 3: 0, 4: 0, 5: 2}

    def coverage(self, text: str, name: str = "cov", code: int = 0) -> dict[str, Any]:
        return self.prep("coverage", "--report", self.report(text, name), code=code)["item"]

    def test_lcov_and_cobertura_agree(self) -> None:
        root = str(self.root)
        reports = {
            "lcov": self.lcov(("src/pkg/a.py", self.LINES)),
            "lcov-absolute": self.lcov((f"{root}/src/pkg/a.py", self.LINES)),
            "lcov-suffix": self.lcov(("pkg/a.py", self.LINES)),
            "lcov-elsewhere": self.lcov(("/build/src/pkg/a.py", self.LINES)),
            "cobertura": cobertura(root, ("src/pkg/a.py", self.LINES)),
            "cobertura-source": cobertura(f"{root}/src/pkg", ("a.py", self.LINES)),
        }
        for name, text in reports.items():
            with self.subTest(name):
                item = self.coverage(text, name)
                self.assertEqual((item["covered"], item["total"], item["uncovered"]), (2, 3, {"src/pkg/a.py": [4]}))
                self.assertEqual(item["not_measured"], ["src/other.py"])  # notes.md is documentation, not code

    def test_repeated_records_are_merged(self) -> None:
        text = self.lcov(("src/pkg/a.py", {2: 0, 4: 1}), ("src/pkg/a.py", {2: 1, 4: 0}))
        self.assertEqual(self.coverage(text)["uncovered"], {})

    def test_ambiguous_suffix_is_not_used(self) -> None:
        self.commit_file("lib/pkg/a.py", "q = 1\n")
        item = self.coverage(self.lcov(("pkg/a.py", self.LINES), ("src/other.py", {1: 1})))
        self.assertIn("src/pkg/a.py", item["not_measured"])
        self.assertEqual((item["covered"], item["total"]), (1, 1))

    def test_old_report_is_not_run(self) -> None:
        path = self.report(self.lcov(("src/pkg/a.py", self.LINES)))
        os.utime(self.root / path, (1, 1))
        item = self.prep("coverage", "--report", path, code=1)["item"]
        self.assertEqual(item["status"], "not-run")
        self.assertIn("older", item["reason"])

    def test_report_matching_nothing_is_not_run(self) -> None:
        self.assertIn("no changed file", self.coverage(self.lcov(("x/y.py", {1: 1})), code=1)["reason"])

    def test_unreadable_report_exits_2(self) -> None:
        for text in ("hello", "<coverage><broken>", "<html></html>"):
            self.assertEqual(self.raw("coverage", "--report", self.report(text)).returncode, 2, text)
        self.assertEqual(self.raw("coverage", "--report", "absent.info").returncode, 2)

    def test_file_names_with_spaces(self) -> None:
        self.commit_file("src/my file.py", "z = 1\n")
        self.assertEqual(self.coverage(self.lcov(("src/my file.py", {1: 0})))["uncovered"], {"src/my file.py": [1]})

    def test_text_says_what_the_number_means(self) -> None:
        out = self.raw("coverage", "--report", self.report(self.lcov(("src/pkg/a.py", self.LINES)))).stdout
        self.assertIn("2 of 3", out)
        self.assertIn("of the executable lines this branch added or changed", out)


class TestRecord(PrepTest):
    def setUp(self) -> None:
        super().setUp()
        self.reviewed_feature()

    def test_stores_title_risks_and_items(self) -> None:
        out = self.record(title="T", risks=[{"where": "a", "why": "b", "breaks": "c"}], items={"ac-1": self.item()})
        self.assertEqual(out["recorded"], 1)
        data = self.evidence()
        self.assertEqual((data["title"], data["risks"][0]["breaks"], data["items"]["ac-1"]["text"]), ("T", "c", "Adds work"))
        self.assertEqual(data["items"]["ac-1"]["head"], self.git("rev-parse", "HEAD"))
        self.record(items={"docs": self.item()})
        self.assertEqual(set(self.evidence()["items"]), {"ac-1", "docs"})

    def test_a_bad_file_stores_nothing(self) -> None:
        good = {"ac-1": self.item()}
        bad: list[dict[str, Any]] = [
            {"items": {**good, "ac-9": self.item()}},
            {"items": {**good, "docs": self.item("done")}},
            {"items": {**good, "docs": self.item(evidence=" ")}},
            {"items": {**good, "docs": "pass"}},
            {"items": {**good, "reflect": self.item("n/a")}},
            {"items": {**good, "gates": self.item("pass")}},
            {"items": {**good, "gate:tests": self.item("n/a")}},
            {"items": good, "title": "two\nlines"},
            {"items": good, "risks": [{"where": "x"}]},
            {"items": good, "extra": 1},
            {"items": []},
        ]
        for data in bad:
            with self.subTest(json.dumps(data)):
                self.record(code=2, **data)
                self.assertFalse((self.root / ".pr-prep").exists())
        path = self.write(".git/bad.json", "{")
        self.assertEqual(self.raw("record", "--from", str(path)).returncode, 2)

    def test_only_a_current_failure_at_base_can_be_accepted(self) -> None:
        accept = {"gate:tests": self.item("n/a", "same assertion fails at the merge base")}
        self.gate("test ! -f app.py", code=1)
        self.record(code=2, items=accept)
        self.gate("no-such-command-here", code=1)
        self.record(code=2, items=accept)
        self.gate("false", code=1)
        self.record(items=accept)
        self.assertIn("accepted", self.evidence()["items"]["gate:tests"])
        self.commit("later")
        self.record(code=2, items=accept)


class TestVerdict(PrepTest):
    def setUp(self) -> None:
        super().setUp()
        self.reviewed_feature()
        self.make_ready()

    def verdict(self) -> tuple[str, str, str]:
        out = self.prep("verdict")
        return out["result"], "\n".join(out["blockers"]), "\n".join(out["notes"])

    def test_ready_then_a_new_commit_makes_it_not_ready(self) -> None:
        self.assertEqual(self.verdict(), ("READY", "", ""))
        self.commit_file(".cicadas/active/alpha/notes.md", "spec only\n")
        result, blockers, _ = self.verdict()
        self.assertEqual(result, "NOT READY")
        self.assertIn("tests", blockers)
        self.assertIn("ac-1", blockers)
        self.assertIn("another commit", blockers)

    def test_command_names_the_base_title_and_body(self) -> None:
        self.record(title="Fix Dan's $HOME")
        out = self.raw("verdict").stdout
        self.assertIn("READY\n", out)
        self.assertIn("open-pr --base initiative/alpha --title 'Fix Dan'\"'\"'s $HOME' --body-file .pr-prep/feat-one/description.md", out)
        self.add_origin()
        command = self.prep("verdict", "--base", "origin/initiative/alpha")["command"]
        self.assertIn("--base initiative/alpha ", command)

    def test_no_command_when_not_ready(self) -> None:
        self.gate("test ! -f app.py", code=1)
        self.assertIsNone(self.prep("verdict", code=1)["command"])

    def test_base_that_is_not_a_branch_is_a_note(self) -> None:
        sha = self.git("rev-parse", "initiative/alpha")
        self.prep("check", "--base", sha)
        self.make_ready()
        out = self.prep("verdict", code=0)
        self.assertNotIn("--base", out["command"])
        self.assertIn("not a branch", "\n".join(out["notes"]))

    def test_blocking_rows(self) -> None:
        self.gate("test ! -f app.py", code=1)
        self.assertIn("introduced", self.verdict()[1])
        self.gate("no-such-command-here", code=1)
        self.assertIn("unknown", self.verdict()[1])
        self.gate("false", code=1)
        self.assertIn("fails-at-base", self.verdict()[1])
        self.gate("true")
        for key in ("ac-1", "reflect", "docs"):
            for status in ("fail", "not-run"):
                with self.subTest(f"{key} {status}"):
                    self.record(items={key: self.item(status, "why")})
                    result, blockers, _ = self.verdict()
                    self.assertEqual(result, "NOT READY")
                    self.assertIn(key, blockers)
            self.record(items={key: self.item()})
        self.assertEqual(self.verdict()[0], "READY")

    def test_note_rows(self) -> None:
        def expect(needle: str) -> None:
            result, blockers, notes = self.verdict()
            self.assertEqual((result, blockers), ("READY WITH NOTES", ""), needle)
            self.assertIn(needle, notes)

        self.prep("gate", "e2e", "--source", "README.md", "--not-run", "needs a device", code=0)
        expect("needs a device")
        self.gate("true", "e2e")
        self.gate("false", "e2e", code=1)
        self.record(items={"gate:e2e": self.item("n/a", "same failure at base")})
        expect("same failure at base")
        self.gate("true", "e2e")
        for key, statuses in (("qa", ("fail", "not-run", "n/a")), ("docs", ("n/a",)), ("ac-1", ("n/a",))):
            for status in statuses:
                self.record(items={key: self.item(status, f"why {key} {status}")})
                expect(f"why {key} {status}")
            self.record(items={key: self.item()})
        self.prep("coverage", "--report", self.report(self.lcov(("app.py", {1: 1, 2: 0}))), code=0)
        expect("app.py: 2")
        self.prep("coverage", "--report", self.report(self.lcov(("nope.py", {1: 1}))), code=1)
        expect("Coverage NOT RUN")
        self.prep("coverage", "--report", self.report(self.lcov(("app.py", {1: 1}))), code=0)
        self.record(risks=[])
        self.assertIn("No risks", "\n".join(self.prep("verdict", "--size", "medium", code=0)["notes"]))

    def test_missing_evidence(self) -> None:
        shutil.rmtree(self.root / ".pr-prep")
        result, blockers, notes = self.verdict()
        self.assertEqual(result, "NOT READY")
        for needle in ("No gate was observed", "ac-1", "ac-2", "reflect", "docs"):
            self.assertIn(needle, blockers)
        for needle in ("qa", "Coverage NOT RUN", "No title"):
            self.assertIn(needle, notes)

    def test_repository_without_gates(self) -> None:
        shutil.rmtree(self.root / ".pr-prep")
        self.record_all()
        self.prep("gate", "e2e", "--source", "README.md", "--not-run", "needs a device", code=0)
        self.assertIn("No gate was observed", self.verdict()[1])
        self.record(items={"gates": self.item("n/a", "the project has no checks")})
        result, _, notes = self.verdict()
        self.assertEqual(result, "READY WITH NOTES")
        self.assertIn("the project has no checks", notes)

    def test_evidence_from_a_dirty_tree_does_not_count(self) -> None:
        path = self.write("junk.txt", "x")
        self.gate("true")
        path.unlink()
        self.assertIn("uncommitted changes", self.verdict()[1])

    def test_check_findings_carry_over(self) -> None:
        self.write("junk.txt", "x")
        self.assertIn("junk.txt", self.verdict()[1])
        (self.root / "junk.txt").unlink()
        self.commit_file(".cicadas/active/alpha/tasks.md", TASKS.replace("[x] Build", "[ ] Build"))
        self.make_ready()
        self.assertIn("Build it", self.verdict()[1])

    def test_evidence_file_has_commands_but_no_output(self) -> None:
        self.gate("echo s3cret-output | cat")
        self.prep("verdict", code=0)
        small = (self.root / ".pr-prep" / "feat-one" / "evidence.md").read_text()
        self.assertNotIn("s3cret-output", small)
        self.assertNotIn("<details>", small)
        self.prep("verdict", "--size", "medium", code=0)
        text = (self.root / ".pr-prep" / "feat-one" / "evidence.md").read_text()
        self.assertIn("READY", text)
        self.assertIn("| `echo s3cret-output \\| cat` |", text)
        self.assertIn("Adds work", text)
        self.assertEqual(text.count("s3cret-output"), 1)

    def test_no_initiative_still_gets_a_verdict(self) -> None:
        self.git("checkout", "-q", "main")
        self.start_plain()
        self.commit_file("app.py", "x = 1\ny = 2\n")
        self.make_ready()
        out = self.prep("verdict", code=0)
        self.assertEqual(out["result"], "READY WITH NOTES")
        self.assertIn("no spec to check against", "\n".join(out["notes"]))


class TestSizeAndSavedResults(PrepTest):
    def setUp(self) -> None:
        super().setUp()
        self.git("checkout", "-q", "-b", "fix/small")
        self.folder: Path = self.cicadas_dir / "active" / "small"

    def change(self, path: str = "app.py", lines: int = 3) -> None:
        self.commit_file(path, "".join(f"x{i} = {i}\n" for i in range(lines)))
        self.commit_file(".cicadas/active/small/buglet.md", "- [x] fix\n")

    def save(self, *records: dict) -> None:
        head: str = self.git("rev-parse", "HEAD")
        self.commit_file(".cicadas/active/small/checks.jsonl", "".join(json.dumps({"commit": head, **r}) + "\n" for r in records))

    def size(self) -> str:
        self.prep("verdict", "--base", "main")
        return json.loads((self.root / ".pr-prep" / "fix-small" / "evidence.json").read_text())["verdict"]["size"]

    def test_size_grows_with_the_change_and_with_risk(self) -> None:
        self.change()
        self.assertEqual(self.size(), "small")
        self.change("pyproject.toml")
        self.assertEqual(self.size(), "medium")
        self.change("big.py", 600)
        self.assertEqual(self.size(), "large")

    def test_skipped_task_is_a_note_not_a_blocker(self) -> None:
        self.change()
        self.commit_file(".cicadas/active/small/buglet.md", "- [ ] Security review — skipped: wording only <!-- id: 1 -->\n")
        out = self.prep("check", "--base", "main")
        self.assertIn("Skipped task: Security review (wording only)", self.levels(out, "note"))
        self.assertNotIn("Security review", self.levels(out, "block"))

    def test_saved_results_are_reused_until_the_code_changes(self) -> None:
        self.change()
        self.save(
            {"type": "tests", "exit_code": 0, "command": "make test", "coverage": {"new_lines": 3, "missed": {}, "unmeasured": []}},
            {"type": "review", "kind": "code", "verdict": "pass", "by": "self"},
        )
        _, blockers, notes = self.verdict_on_main()
        self.assertNotIn("No gate was observed", blockers)
        self.assertNotIn("No code review", notes)
        self.assertIn("self-review", notes)
        self.commit_file("app.py", "y = 1\n")
        _, blockers, notes = self.verdict_on_main()
        self.assertIn("No gate was observed", blockers)
        self.assertIn("older than the code", notes)

    def final_check(self, *records: dict) -> tuple[str, str]:
        """Blockers and notes on an initiative branch whose checks.jsonl holds these requirement reviews."""
        head: str = self.git("rev-parse", "HEAD")
        lines = [json.dumps({"commit": head, "type": "review", "kind": "requirements", **r}) for r in records]
        self.commit_file(".cicadas/active/alpha/checks.jsonl", "\n".join(lines) + "\n")
        out = self.prep("check")
        return self.levels(out, "block"), self.levels(out, "note")

    def test_unmet_requirement_blocks_an_initiative(self) -> None:
        self.git("checkout", "-q", "main")
        self.start_initiative()
        self.assertIn("No final check against the original request", self.levels(self.prep("check"), "note"))
        met = {"id": "FR-1", "result": "met", "evidence": "a test"}
        unmet = {"id": "FR-2", "result": "not met", "evidence": "no filter"}
        listed = {"verdict": "block", "by": "separate", "requirements": [met, unmet]}
        for later in ([], [{"type": "skip", "reason": "no time"}], [{"verdict": "pass", "by": "separate", "met": 2, "of": 2}]):
            with self.subTest(later=later):
                blockers, notes = self.final_check(listed, *later)
                self.assertIn("Requirement not met: FR-2 (no filter)", blockers)
                self.assertNotIn("FR-1", blockers)
                self.assertNotIn("same agent", notes)
        blockers, notes = self.final_check(listed, {"verdict": "pass", "by": "self", "requirements": [met]})
        self.assertNotIn("Requirement not met", blockers)
        self.assertIn("final check was done by the same agent that built it", notes)
        self.commit_file("late.py", "y = 1\n")
        self.assertIn("final check is older than the code", self.levels(self.prep("check"), "note"))

    def test_feature_branch_is_not_asked_for_a_final_check(self) -> None:
        self.git("checkout", "-q", "main")
        self.reviewed_feature()
        self.assertNotIn("final check", self.levels(self.prep("check"), "note"))

    def verdict_on_main(self) -> tuple[str, str, str]:
        out = self.prep("verdict", "--base", "main")
        return out["result"], "\n".join(out["blockers"]), "\n".join(out["notes"])


class TestPage(PrepTest):
    def setUp(self) -> None:
        super().setUp()
        self.start_plain()
        self.commit_file("app.py", "".join(f"x{i} = {i}\n" for i in range(30)))
        self.folder: Path = self.root / ".pr-prep" / "topic"

    def describe(self) -> None:
        self.write(".pr-prep/topic/description.md", "# Hi\n<script>alert(1)</script> src=x href=y url(z)\n")

    def test_page_is_self_contained_and_escaped(self) -> None:
        self.gate("true # <script> src=a url(b)")
        self.prep("gate", "e2e", "--source", "README.md", "--not-run", "href=c", code=0)
        self.record(title="<script>t</script>", risks=[{"where": "<b>", "why": "&", "breaks": "url(q)"}], items={"docs": self.item()})
        self.prep("verdict", code=0)
        self.describe()
        out = self.prep("page", code=0)
        html = (self.root / out["page"]).read_text()
        for bad in ("src=", "href=", "url(", "<script", "@import", "http://", "https://"):
            self.assertNotIn(bad, html)
        for good in ("&lt;script&gt;", "NOT RUN", "NOT VERIFIED", "READY WITH NOTES", "Content-Security-Policy", "<h1>", "<table>"):
            self.assertIn(good, html)

    def test_refusals(self) -> None:
        def refused(needle: str) -> None:
            r = self.raw("page")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn(needle, r.stdout)

        refused("verdict")
        self.gate("true")
        self.prep("verdict")
        refused("description.md")
        self.describe()
        self.assertEqual(self.raw("page").returncode, 0)
        self.gate("true")  # new evidence: the verdict no longer describes it
        refused("verdict")
        self.prep("verdict")
        self.commit("later")
        refused("verdict")

    def test_trivial_change_is_declined(self) -> None:
        self.git("checkout", "-q", "main")
        self.start_plain("small")
        self.commit_file("app.py", "x = 1\n" * 19)
        self.commit_file(".cicadas/active/x/tasks.md", "y\n" * 50)
        self.prep("verdict")
        self.write(".pr-prep/small/description.md", "text")
        self.assertIn("19 lines", self.raw("page").stdout)


class TestSkillFile(unittest.TestCase):
    def setUp(self) -> None:
        self.text: str = (SKILL_DIR / "SKILL.md").read_text()

    def test_validates_and_stays_short(self) -> None:
        self.assertEqual(validate_skill.validate(str(SKILL_DIR)), [])
        self.assertLess(len(self.text.splitlines()), 150)

    def test_history_rules(self) -> None:
        self.assertIn("backup branch", self.text)
        self.assertRegex(self.text, r"(?i)only after a person (explicitly )?approves")
        self.assertRegex(self.text, r"(?i)squash.*run the code review again")
        script = SCRIPT.read_text()
        for word in ("rebase", "filter-branch"):
            self.assertNotIn(word, script)
        self.assertNotRegex(script, r'git\([^()]*"(reset|push|commit|fetch)"')

    def test_template_precedence_and_places(self) -> None:
        self.assertRegex(self.text, r"(?i)template (always )?wins")
        for place in (".github/", ".gitlab/", "docs/", "CONTRIBUTING.md"):
            self.assertIn(place, self.text)

    def test_every_command_is_explained(self) -> None:
        for command in ("check", "gate", "coverage", "record", "verdict", "page"):
            self.assertIn(f"pr_prep.py {command}", self.text)

    def test_script_is_self_contained(self) -> None:
        mod = load_script()
        self.assertTrue(callable(mod.main))
        isolated = subprocess.run([sys.executable, "-I", str(SCRIPT), "--help"], capture_output=True, text=True)
        self.assertEqual(isolated.returncode, 0, isolated.stderr)


if __name__ == "__main__":
    unittest.main()
