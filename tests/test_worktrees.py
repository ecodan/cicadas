# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

"""Owner records, worktree listing, default_ref, has_landed and the registry handling around them."""

import io
import json
import os
import shutil
import stat
import subprocess
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import branch
import kickoff
import utils
import worktrees
from base import CicadasTest


class RepoTest(CicadasTest):
    """A repository on `main` with helpers. Worktrees go in a sibling folder that tearDown removes."""

    def setUp(self) -> None:
        super().setUp()
        self.root = self.root.resolve()
        self.outside: Path = self.root.parent / f"{self.root.name}-wt"
        self.outside.mkdir()
        self.init_git()

    def tearDown(self) -> None:
        super().tearDown()
        shutil.rmtree(self.outside, ignore_errors=True)
        for sibling in self.root.parent.glob(f"{self.root.name}-*"):
            shutil.rmtree(sibling, ignore_errors=True)

    def git(self, *args: str, cwd: Path | None = None) -> str:
        return subprocess.run(["git", *args], cwd=cwd or self.root, check=True, capture_output=True, text=True).stdout.strip()

    def commit(self, name: str, cwd: Path | None = None) -> None:
        where = cwd or self.root
        (where / name).write_text(name)
        self.git("add", name, cwd=where)
        self.git("commit", "-m", name, cwd=where)

    def add_worktree(self, branch_name: str, initiative: str | None = None) -> Path:
        self.git("branch", branch_name)
        return utils.create_worktree(self.root, branch_name, self.outside / branch_name.replace("/", "-"), initiative=initiative)

    def add_origin(self) -> Path:
        origin = self.outside / "origin.git"
        self.git("init", "--bare", "--initial-branch=main", str(origin))
        self.git("remote", "add", "origin", str(origin))
        self.git("push", "-u", "origin", "main")
        return origin


class TestOwnerRecords(RepoTest):
    def test_owner_is_readable_from_a_second_checkout(self) -> None:
        wt = self.add_worktree("feat/a", initiative="demo")
        second = self.add_worktree("feat/b")
        record = next(e for e in worktrees.list_worktrees(second) if e["path"] == str(wt))["owner"]
        self.assertEqual((record["initiative"], record["branch"], record["schema_version"]), ("demo", "feat/a", 1))
        self.assertNotIn("run_ready", record)
        self.assertIn("created_at", record)
        self.assertEqual(worktrees.read_owner(second)["initiative"], None)
        self.assertIsNone(worktrees.read_owner(self.root))
        self.assertEqual(self.git("status", "--porcelain", cwd=wt), "")

    def test_run_ready_is_written_only_when_given_and_keeps_created_at(self) -> None:
        wt = self.add_worktree("initiative/demo")
        worktrees.write_owner(wt, "initiative/demo", "demo", run_ready=False)
        first = worktrees.read_owner(wt)
        self.assertIs(first["run_ready"], False)
        worktrees.write_owner(wt, "initiative/demo", "demo", run_ready=True)
        self.assertIs(worktrees.read_owner(wt)["run_ready"], True)
        self.assertEqual(worktrees.read_owner(wt)["created_at"], first["created_at"])

    def test_two_simultaneous_creations_keep_both_records(self) -> None:
        for name in ("feat/a", "feat/b"):
            self.git("branch", name)
        with ThreadPoolExecutor(2) as pool:
            paths = list(pool.map(lambda n: utils.create_worktree(self.root, n, self.outside / n[-1], initiative=n[-1]), ["feat/a", "feat/b"]))
        self.assertEqual([worktrees.read_owner(p)["initiative"] for p in paths], ["a", "b"])

    def test_record_survives_move_and_is_removed_with_the_worktree(self) -> None:
        wt = self.add_worktree("feat/a", initiative="demo")
        moved = self.outside / "moved"
        self.git("worktree", "move", str(wt), str(moved))
        self.assertEqual(worktrees.read_owner(moved)["branch"], "feat/a")
        admin = worktrees._admin_dir_of(moved)
        self.git("worktree", "remove", str(moved))
        self.assertFalse((admin / worktrees.OWNER_FILE).exists())

    def test_unreadable_record_means_unowned(self) -> None:
        wt = self.add_worktree("feat/a")
        (worktrees._admin_dir_of(wt) / worktrees.OWNER_FILE).write_bytes(b"\xff not json")
        self.assertIsNone(worktrees.read_owner(wt))
        self.assertNotIn("owner", worktrees.list_worktrees(self.root)[1])

    def test_existing_worktree_is_matched_exactly(self) -> None:
        self.add_worktree("feat/a-long")
        self.git("branch", "feat/a")
        prefix = self.outside / "feat-a"
        prefix.mkdir()
        with self.assertRaises(subprocess.CalledProcessError):
            utils.create_worktree(self.root, "feat/a", prefix)

    def test_listing_without_git_worktree_list(self) -> None:
        wt = self.add_worktree("feat/a", initiative="demo")
        gone = self.add_worktree("feat/gone")
        locked = self.add_worktree("feat/locked")
        self.git("worktree", "lock", str(locked))
        shutil.rmtree(gone)
        expected = worktrees.list_worktrees(self.root)
        fake = self.outside / "bin" / "git"
        fake.parent.mkdir()
        fake.write_text(f'#!/bin/sh\nif [ "$1" = worktree ] && [ "$2" = list ]; then exit 129; fi\nexec {shutil.which("git")} "$@"\n')
        fake.chmod(fake.stat().st_mode | stat.S_IXUSR)
        with mock.patch.dict(os.environ, {"PATH": f"{fake.parent}{os.pathsep}{os.environ['PATH']}"}):
            self.assertNotEqual(subprocess.run(["git", "worktree", "list"], cwd=self.root, capture_output=True).returncode, 0)
            old = worktrees.list_worktrees(wt)

        def shape(entries: list[dict]) -> set[tuple]:
            return {(e["path"], e.get("branch"), "locked" in e, not Path(e["path"]).exists(), str(e.get("owner"))) for e in entries}

        self.assertEqual(shape(old), shape(expected))
        self.assertEqual(old[0]["path"], str(self.root))


class TestRecordedByCommands(RepoTest):
    def test_kickoff_worktree_and_branch_record_the_owner(self) -> None:
        with redirect_stdout(io.StringIO()):
            kickoff.kickoff("demo", "intent", force_worktree=True)
            branch.create_branch("feat/a", "a", "mod/a", initiative="demo", force_worktree=True)
            branch.create_branch("feat/b", "b", "mod/b", initiative="demo", force_worktree=True, worktree_dir_override=str(self.outside / "custom"))
            branch.create_branch("fix/c", "c", "mod/c", force_worktree=True)
        owners = {e["branch"]: e["owner"]["initiative"] for e in worktrees.list_worktrees(self.root)[1:]}
        self.assertEqual(owners, {"initiative/demo": "demo", "feat/a": "demo", "feat/b": "demo", "fix/c": None})

    def test_kickoff_with_branch_ready_creates_and_pushes_no_branch(self) -> None:
        (self.cicadas_dir / "drafts" / "demo").mkdir()
        (self.cicadas_dir / "drafts" / "demo" / "prd.md").write_text("# PRD")
        with redirect_stdout(io.StringIO()):
            kickoff.kickoff("demo", "intent", force_worktree=True, branch_ready=True)
        self.assertTrue((self.cicadas_dir / "active" / "demo" / "prd.md").exists())
        self.assertIn("demo", utils.load_json(self.cicadas_dir / "registry.json")["initiatives"])
        self.assertEqual(self.git("branch", "--list", "initiative/*"), "")
        self.assertEqual(len(worktrees.list_worktrees(self.root)), 1)


class TestBranchRegistry(RepoTest):
    """A feature started from a checkout that does not know the initiative."""

    def setUp(self) -> None:
        super().setUp()
        self.git("checkout", "-b", "initiative/demo")
        registry = self.cicadas_dir / "registry.json"
        registry.write_text(json.dumps({"initiatives": {"demo": {"intent": "d"}}, "branches": {"feat/old": {"modules": ["m"]}}}))
        self.git("commit", "-am", "kickoff")
        self.git("checkout", "main")
        self.git("checkout", "-b", "other")
        self.workspace = utils.create_worktree(self.root, "initiative/demo", self.outside / "ws", initiative="demo")

    def start_feature(self) -> str:
        out = io.StringIO()
        with redirect_stdout(out):
            branch.create_branch("feat/x", "x", "m", initiative="demo", from_branch="initiative/demo", no_worktree=True)
        return out.getvalue()

    def registry(self) -> dict:
        return json.loads((self.cicadas_dir / "registry.json").read_text())

    def test_registry_is_reread_after_checkout(self) -> None:
        out = self.start_feature()
        self.assertIn("demo", self.registry()["initiatives"])
        self.assertEqual(set(self.registry()["branches"]), {"feat/old", "feat/x"})
        self.assertEqual(self.registry()["branches"]["feat/x"]["initiative"], "demo")
        self.assertIn(str(self.workspace), out)
        self.assertIn("Overlaps", out)

    def test_a_feature_in_its_own_worktree_also_says_where_the_plan_is(self) -> None:
        with redirect_stdout(io.StringIO()) as out:
            branch.create_branch("feat/y", "y", "n", initiative="demo", force_worktree=True, worktree_dir_override=str(self.outside / "y"))
        self.assertIn(f"tracked in {self.workspace}", out.getvalue())

    def assert_stops_unchanged(self) -> None:
        before = (self.git("symbolic-ref", "HEAD"), self.git("status", "--porcelain", "--ignored"), (self.cicadas_dir / "registry.json").read_text())
        with self.assertRaises(SystemExit), redirect_stdout(io.StringIO()) as out:
            branch.create_branch("feat/x", "x", "m", initiative="demo", no_worktree=True)
        self.assertIn(f"fix: run this command in {self.workspace}", out.getvalue())
        after = (self.git("symbolic-ref", "HEAD"), self.git("status", "--porcelain", "--ignored"), (self.cicadas_dir / "registry.json").read_text())
        self.assertEqual(after, before)
        self.assertEqual(self.git("branch", "--list", "feat/x"), "")

    def test_modified_registry_stops(self) -> None:
        (self.cicadas_dir / "registry.json").write_text(json.dumps({"initiatives": {}, "branches": {"fix/z": {}}}))
        self.assert_stops_unchanged()

    def test_untracked_registry_stops(self) -> None:
        self.git("rm", "--cached", ".cicadas/registry.json")
        self.git("commit", "-m", "untrack")
        self.assert_stops_unchanged()

    def test_ignored_registry_stops(self) -> None:
        self.git("rm", "--cached", ".cicadas/registry.json")
        (self.root / ".gitignore").write_text(".cicadas/registry.json\n")
        self.git("add", ".gitignore")
        self.git("commit", "-m", "ignore")
        self.assert_stops_unchanged()


class TestDefaultRef(RepoTest):
    def test_default_ref_equal_ahead_behind_diverged_missing(self) -> None:
        self.assertEqual(utils.default_ref(self.root), "main")  # no origin
        self.add_origin()
        self.assertEqual(utils.default_ref(self.root), "main")  # equal
        self.commit("ahead")
        self.assertEqual(utils.default_ref(self.root), "main")  # ahead
        self.git("push", "origin", "main")
        self.git("reset", "--hard", "HEAD~1")
        self.assertEqual(utils.default_ref(self.root), "origin/main")  # behind
        self.commit("local")
        self.assertEqual(utils.default_ref(self.root), "origin/main")  # diverged
        self.git("checkout", "-b", "other")
        self.git("branch", "-D", "main")
        self.git("remote", "set-head", "origin", "main")
        self.assertEqual(utils.default_ref(self.root), "origin/main")  # no local default

    def test_no_default_at_all(self) -> None:
        self.git("checkout", "-b", "other")
        self.git("branch", "-D", "main")
        self.assertIsNone(utils.default_ref(self.root))

    def test_origin_with_nothing_fetched_uses_the_local_branch(self) -> None:
        self.git("remote", "add", "origin", str(self.outside / "nowhere"))
        self.assertEqual(utils.default_ref(self.root), "main")


class TestHasLanded(RepoTest):
    def landed(self, name: str = "feat/a", target: str = "main") -> bool:
        return worktrees.has_landed(self.root, name, target)

    def merge(self, source: str, into: str, *flags: str) -> None:
        self.git("checkout", into)
        self.git("merge", *flags, "--no-edit", source)

    def feature_with_commit(self) -> None:
        self.git("checkout", "-b", "feat/a")
        self.commit("work")
        self.git("checkout", "main")

    def test_new_branch_without_commits_has_not_landed(self) -> None:
        self.git("branch", "feat/a")
        self.assertFalse(self.landed())
        self.commit("later")  # target moves on: the branch is now behind it
        self.assertFalse(self.landed())

    def test_new_branch_that_only_caught_up_has_not_landed(self) -> None:
        origin = self.add_origin()
        self.git("branch", "feat/a")
        self.git("branch", "feat/b")
        self.git("branch", "feat/c")
        self.git("branch", "--track", "feat/d", "origin/main")
        self.commit("later")
        self.git("push", "origin", "main")
        for name, command in (
            ("feat/a", ("merge", "main")),
            ("feat/b", ("pull", str(origin), "main")),
            ("feat/c", ("rebase", "main")),
            ("feat/d", ("pull",)),
        ):
            self.git("checkout", name)
            self.git(*command)
            self.assertFalse(self.landed(name), command)

    def test_fast_forward_and_merge_commit_have_landed(self) -> None:
        self.feature_with_commit()
        self.assertFalse(self.landed())
        self.merge("feat/a", "main", "--ff-only")
        self.assertTrue(self.landed())
        self.git("checkout", "-b", "feat/b")
        self.commit("more")
        self.merge("feat/b", "main", "--no-ff")
        self.assertTrue(self.landed("feat/b"))

    def test_task_branch_fast_forwarded_into_feature_has_landed(self) -> None:
        self.git("branch", "feat/a")
        self.git("checkout", "-b", "task/a", "feat/a")
        self.commit("work")
        self.merge("task/a", "feat/a", "--ff-only")
        self.merge("feat/a", "main", "--no-ff")
        self.assertTrue(self.landed())

    def test_work_that_arrived_by_pull_has_landed(self) -> None:
        origin = self.add_origin()
        self.git("branch", "feat/a")
        self.git("push", "-u", "origin", "feat/a")
        clone = self.outside / "clone"
        self.git("clone", str(origin), str(clone))
        self.git("config", "user.email", "t@example.com", cwd=clone)
        self.git("config", "user.name", "T", cwd=clone)
        self.git("checkout", "feat/a", cwd=clone)
        self.commit("remote-work", cwd=clone)
        self.git("push", "origin", "feat/a", cwd=clone)
        self.git("checkout", "feat/a")
        self.git("pull")
        self.merge("feat/a", "main", "--no-ff")
        self.assertTrue(self.landed())

    def test_expired_or_disabled_reflog_leaves_containment(self) -> None:
        self.feature_with_commit()
        self.merge("feat/a", "main", "--no-ff")
        self.git("reflog", "expire", "--expire=all", "refs/heads/feat/a")
        self.assertTrue(self.landed())
        self.git("config", "core.logAllRefUpdates", "false")
        self.git("branch", "feat/b", "main")
        self.assertFalse(self.landed("feat/b"))  # equal to the target

    def test_missing_refs_have_not_landed(self) -> None:
        self.assertFalse(self.landed("feat/none"))
        self.assertFalse(self.landed("main", "origin/none"))


if __name__ == "__main__":
    unittest.main()
