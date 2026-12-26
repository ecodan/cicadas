# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

"""Worktree states and stale reasons in status, cleanup-worktree and archive."""

import io
import json
import os
import subprocess
import sys
import unittest
from contextlib import redirect_stdout
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest import mock

import archive
import cleanup_worktree
import status
import utils
import worktrees
from test_worktrees import RepoTest


def days_ago(days: int) -> str:
    return (datetime.now(UTC) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")


class ReportTest(RepoTest):
    def capture(self, fn, *args, **kwargs) -> str:
        with redirect_stdout(io.StringIO()) as out:
            fn(*args, **kwargs)
        return out.getvalue()

    def cleanup(self, *argv: str, cwd: Path | None = None) -> tuple[int, str]:
        here = os.getcwd()
        os.chdir(cwd or self.root)
        try:
            with mock.patch.object(sys, "argv", ["cleanup-worktree", *argv]), redirect_stdout(io.StringIO()) as out:
                with self.assertRaises(SystemExit) as raised:
                    cleanup_worktree.main()
        finally:
            os.chdir(here)
        return raised.exception.code, out.getvalue()

    def line(self, out: str, needle: str, prefix: str = "") -> str:
        return next(ln for ln in out.splitlines() if needle in ln and ln.strip().startswith(prefix))

    def backdate(self, wt: Path, days: int) -> None:
        admin = worktrees._admin_dir_of(wt)
        record = json.loads((admin / worktrees.OWNER_FILE).read_text())
        record["created_at"] = days_ago(days)
        (admin / worktrees.OWNER_FILE).write_text(json.dumps(record))

    def old_commit(self, name: str, days: int, cwd: Path) -> None:
        with mock.patch.dict(os.environ, {"GIT_COMMITTER_DATE": days_ago(days), "GIT_AUTHOR_DATE": days_ago(days)}):
            self.commit(name, cwd=cwd)

    def merged_worktree(self, name: str, initiative: str | None = None) -> Path:
        wt = self.add_worktree(name, initiative=initiative)
        self.commit(name.replace("/", "-"), cwd=wt)
        self.git("merge", "--no-ff", "--no-edit", name)
        return wt


class TestStates(ReportTest):
    def test_states_from_a_second_checkout_with_an_empty_registry(self) -> None:
        self.merged_worktree("feat/merged", initiative="demo")
        unmerged = self.add_worktree("feat/unmerged", initiative="demo")
        self.commit("u", cwd=unmerged)
        dirty = self.add_worktree("feat/dirty", initiative="demo")
        (dirty / "scratch.txt").write_text("x")
        self.git("branch", "foreign")
        self.git("worktree", "add", str(self.outside / "foreign"), "foreign")
        self.git("worktree", "add", "--detach", str(self.outside / "detached"))
        gone = self.add_worktree("feat/gone", initiative="demo")
        subprocess.run(["rm", "-rf", str(gone)], check=True)
        second = self.add_worktree("feat/second")
        os.chdir(second)
        out = self.capture(status.show_status)
        os.chdir(self.root)
        self.assertRegex(self.line(out, "feat/merged  →"), r"owner: demo  \[merged\] \[clean\]  age 0d, last commit 0d")
        self.assertIn("[not merged] [clean]", self.line(out, "feat/unmerged  →"))
        self.assertIn("[no commits yet] [dirty]", self.line(out, "feat/dirty  →"))
        self.assertRegex(self.line(out, "foreign  →"), r"owner: none  \[no commits yet\] \[clean\]  last commit")
        self.assertIn("(detached)", out)
        self.assertIn("[MISSING]", self.line(out, "feat/gone  →"))
        self.assertIn("removable (git worktree prune)", self.line(out, "feat-gone", "[STALE] missing"))
        stale = self.line(out, "feat-merged (feat/merged, owner: demo)", "[STALE] merged:")
        self.assertTrue(stale.endswith("removable"))

    def test_a_worktree_git_cannot_read_is_unknown_and_never_removable(self) -> None:
        wt = self.merged_worktree("feat/a", initiative="demo")
        (wt / ".git").write_text("gitdir: /nonexistent\n")
        out = self.capture(status.show_status)
        self.assertIn("[unknown]", self.line(out, "feat/a  →"))
        self.assertIn("git cannot read worktree", self.line(out, "feat/a, owner", "[STALE]"))

    def test_registry_entry_counts_as_owner_for_older_worktrees(self) -> None:
        self.git("branch", "feat/a")
        path = self.outside / "a"
        self.git("worktree", "add", str(path), "feat/a")
        entry = {"intent": "a", "initiative": "demo", "worktree_path": str(path)}
        utils.save_json(self.cicadas_dir / "registry.json", {"branches": {"feat/a": entry}})
        self.assertIn("owner: demo", self.line(self.capture(status.show_status), "feat/a  →"))

    def test_merged_on_origin_while_local_default_is_behind(self) -> None:
        self.add_origin()
        wt = self.add_worktree("feat/a", initiative="demo")
        self.commit("work", cwd=wt)
        self.git("push", "-u", "origin", "feat/a", cwd=wt)
        self.git("checkout", "-b", "tmp", "main")
        self.git("merge", "--no-ff", "--no-edit", "feat/a")
        self.git("push", "origin", "tmp:main")
        self.git("checkout", "main")
        self.git("fetch", "origin")
        (self.cicadas_dir / "active" / "demo").mkdir()
        utils.save_json(self.cicadas_dir / "registry.json", {"initiatives": {"demo": {"intent": "d"}}, "branches": {}})
        out = self.capture(status.show_status)
        self.assertIn("[merged]", self.line(out, "feat/a  →"))
        code, out = self.cleanup("feat/a", "--yes")
        self.assertEqual(code, 0, out)
        self.assertFalse(wt.exists())

    def test_lifecycle_lines_agree_after_a_fetch_only_merge(self) -> None:
        self.add_origin()
        wt = self.add_worktree("initiative/demo", initiative="demo")
        self.commit("work", cwd=wt)
        self.git("push", "origin", "initiative/demo:main")
        self.git("fetch", "origin")
        utils.save_json(self.cicadas_dir / "registry.json", {"initiatives": {"demo": {"intent": "d"}}, "branches": {}})
        utils.save_json(self.cicadas_dir / "active" / "demo" / "lifecycle.json", {"steps": [{"id": "complete_feature", "name": "f"}]})
        out = self.capture(status.show_status)
        self.assertIn("Merged: initiative/demo → origin/main", out)
        self.assertIn("[merged]", self.line(out, "initiative/demo  →"))

    def test_new_worktree_is_never_merged_or_removable(self) -> None:
        self.add_origin()
        self.commit("later")
        self.git("push", "origin", "main")
        self.git("reset", "--hard", "HEAD~1")
        self.git("branch", "fix/a")  # from the outdated local default, so contained in origin/main
        wt = utils.create_worktree(self.root, "fix/a", self.outside / "fix-a")
        info = cleanup_worktree.worktree_report(self.root, {}, "main", "origin/main", 14)[0]
        self.assertEqual((info.merged, info.removable, info.reasons, info.owner), ("no commits yet", False, [], "fix/a"))
        self.assertTrue(wt.exists())

    def test_default_branch_never_cleaned_when_local_is_behind_origin(self) -> None:
        self.add_origin()
        self.commit("later")
        self.git("push", "origin", "main")
        self.git("reset", "--hard", "HEAD~1")
        self.git("checkout", "-b", "other")
        wt = utils.create_worktree(self.root, "main", self.outside / "main", initiative="demo")
        self.backdate(wt, 100)
        code, out = self.cleanup("main", "--yes")
        self.assertEqual(code, 1)
        self.assertIn("refusing to clean up the default branch", out)
        self.assertTrue(wt.exists())
        self.assertNotIn("[STALE]", self.cleanup("--yes")[1])


class TestStaleReasons(ReportTest):
    def report(self, days: int = 14) -> dict[str, cleanup_worktree.WorktreeInfo]:
        return {i.branch: i for i in cleanup_worktree.worktree_report(self.root, {}, "main", "main", days)}

    def test_inactive_uses_the_later_of_creation_and_last_commit(self) -> None:
        wt = self.add_worktree("feat/a", initiative="demo")
        self.old_commit("old", 100, wt)
        self.assertEqual(self.report()["feat/a"].reasons, [])  # created today from an old commit
        self.backdate(wt, 10)
        self.assertEqual(self.report(1)["feat/a"].reasons, ["inactive 10d"])
        self.assertEqual(self.report(30)["feat/a"].reasons, [])

    def test_configured_days_and_an_invalid_setting(self) -> None:
        wt = self.add_worktree("feat/a", initiative="demo")
        self.old_commit("old", 10, wt)
        self.backdate(wt, 10)
        config = self.cicadas_dir / "config.json"
        config.write_text(json.dumps({"worktree_stale_days": 1}))
        out = self.cleanup()[1]
        self.assertIn("blocked: feat/a is not merged into main", self.line(out, "inactive 10d", "[STALE]"))
        config.write_text(json.dumps({"worktree_stale_days": 30}))
        self.assertNotIn("[STALE]", self.cleanup()[1])
        for bad in (0, "7", True):
            config.write_text(json.dumps({"worktree_stale_days": bad}))
            out = self.cleanup()[1]
            self.assertIn("[WARN] worktree_stale_days", out)
            self.assertNotIn("[STALE]", out)

    def test_initiative_merged(self) -> None:
        self.git("checkout", "-b", "initiative/demo")
        self.commit("spec")
        self.git("checkout", "main")
        wt = self.add_worktree("feat/c", initiative="demo")
        self.commit("c", cwd=wt)
        self.git("merge", "--no-ff", "--no-edit", "initiative/demo")
        info = self.report()["feat/c"]
        self.assertEqual(info.reasons, ["initiative merged"])
        self.assertIn("feat/c is not merged into initiative/demo", info.blockers)
        self.assertFalse(info.removable)

    def test_archived_here_or_on_the_default_branch_but_not_an_older_run(self) -> None:
        wt = self.add_worktree("feat/a", initiative="demo")
        old = self.cicadas_dir / "archive" / "20200101-000000-demo"
        old.mkdir()
        self.assertEqual(self.report()["feat/a"].reasons, [])  # reused name
        stamp = (datetime.now(UTC) + timedelta(seconds=1)).strftime("%Y%m%d-%H%M%S")
        new = self.cicadas_dir / "archive" / f"{stamp}-demo"
        new.mkdir()
        self.assertEqual(self.report()["feat/a"].reasons, ["archived"])
        (new / "x.md").write_text("x")
        self.git("add", str(new))
        self.git("commit", "-m", "archive")
        self.git("checkout", "-b", "other", "HEAD~1")
        self.assertFalse(new.exists())
        self.assertEqual(self.report()["feat/a"].reasons, ["archived"])
        self.assertTrue(wt.exists())

    def test_unowned_is_flagged_only_when_merged_or_missing(self) -> None:
        self.git("branch", "foreign")
        wt = self.outside / "foreign"
        self.git("worktree", "add", str(wt), "foreign")
        self.old_commit("old", 100, wt)
        self.assertEqual(self.report()["foreign"].reasons, [])
        self.git("merge", "--no-ff", "--no-edit", "foreign")
        self.assertEqual(self.report()["foreign"].reasons, ["merged"])


class TestCleanupOutput(ReportTest):
    def test_cleanup_without_names_removes_no_directory(self) -> None:
        a = self.merged_worktree("feat/a", initiative="demo")
        code, out = self.cleanup("--yes")
        self.assertEqual(code, 0)
        self.assertIn("removable", self.line(out, "feat/a", "[STALE] merged"))
        self.assertTrue(a.exists())

    def test_current_worktree_is_not_removed(self) -> None:
        a = self.merged_worktree("feat/a", initiative="demo")
        code, out = self.cleanup("feat/a", "--yes", cwd=a)
        self.assertEqual(code, 1)
        self.assertIn("run this from another checkout", out)
        self.assertTrue(a.exists())

    def test_dry_run_notes_ignored_env_without_blocking(self) -> None:
        (self.root / ".gitignore").write_text(".env\ndata/\n*.log\ncontext.md\n")
        self.git("add", ".gitignore")
        self.git("commit", "-m", "ignore")
        a = self.merged_worktree("feat/a")
        (a / ".env").write_text("secret")
        (a / "context.md").write_text("generated")
        (a / "data").mkdir()
        (a / "data" / "1").write_text("1")
        code, out = self.cleanup("feat/a")
        self.assertEqual(code, 0)
        self.assertIn("[NOTE] ignored files would be deleted too: .env, data/\n", out)
        for n in range(12):
            (a / f"{n:02}.log").write_text("x")
        self.assertIn("+4 more", self.cleanup("feat/a")[1])
        self.assertEqual(self.cleanup("feat/a", "--yes")[0], 0)
        self.assertFalse(a.exists())

    def test_cleanup_reports_branch_kept_when_git_refuses(self) -> None:
        self.add_origin()
        wt = self.add_worktree("feat/a")
        self.commit("work", cwd=wt)
        self.git("push", "origin", "feat/a:main")  # merged on origin; local main stays behind, no upstream
        self.git("fetch", "origin")
        code, out = self.cleanup("feat/a", "--yes")
        self.assertEqual(code, 1)
        self.assertIn("[WARN] feat/a: worktree removed, branch kept; update your local main, then run git branch -d feat/a\n", out)
        self.assertEqual(self.git("branch", "--list", "feat/a").strip(), "feat/a")

    def test_initiative_cleanup_finds_features_from_owner_records(self) -> None:
        self.git("branch", "initiative/demo")
        a = self.add_worktree("feat/a", initiative="demo")
        out = self.cleanup("--initiative", "demo")[1]
        self.assertIn(str(a), out)
        self.assertIn("delete local branch initiative/demo", out)


class TestArchiveLeftovers(ReportTest):
    def test_archive_in_another_checkout_lists_worktrees(self) -> None:
        init = self.add_worktree("initiative/demo", initiative="demo")
        feat = self.add_worktree("feat/a", initiative="demo")
        utils.save_json(self.cicadas_dir / "registry.json", {"initiatives": {"demo": {"intent": "d"}}, "branches": {}})
        out = self.capture(archive.archive, "demo", "initiative")
        line = self.line(out, "Worktrees left for demo")
        self.assertIn(f"{feat} (feat/a)", line)
        self.assertIn(str(init), line)
        self.assertIn("cicadas.py cleanup-worktree feat/a initiative/demo --yes", line)


if __name__ == "__main__":
    unittest.main()
