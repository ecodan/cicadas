# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

"""A commit-enabled headless run works in its own worktree and leaves the calling checkout alone."""

import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from typing import Any

import branch
import headless_workspace as hw
import utils
import worktrees
from headless_support import FakeAgent, intake, run_cli, write_verdict
from test_worktrees import RepoTest

CICADAS_PY: Path = Path(__file__).resolve().parents[1] / "src" / "cicadas" / "scripts" / "cicadas.py"
NAME: str = "demo"
REQUIREMENTS: str = "# Demo\n\nBuild a thing that does X. Done when X is observable in module src/a.py.\n"


class WorkspaceTest(RepoTest):
    def setUp(self) -> None:
        super().setUp()
        self.workspace: Path = self.root.parent / f"{self.root.name}-initiative-{NAME}"
        (self.cicadas_dir / "review-policy.json").write_text(json.dumps({"schema_version": 2, "sampling": {"rate": 0, "salt": "s"}}))

    def drafts(self, name: str = NAME, root: Path | None = None) -> Path:
        return (root or self.root) / ".cicadas" / "drafts" / name

    def prepare(self, name: str = NAME, **presets: Any) -> None:
        self.drafts(name).mkdir(parents=True, exist_ok=True)
        (self.drafts(name) / "requirements.md").write_text(REQUIREMENTS)
        config = {"headless": True, "build_type": "initiative", "initiative_profile": "technical", "requirements": "requirements.md", **presets}
        (self.drafts(name) / "emergence-config.json").write_text(json.dumps(config))

    def cli(self, *argv: str, code: int = 0) -> dict[str, Any]:
        got, res = run_cli(*argv)
        self.assertEqual(got, code, f"{argv}: {res}")
        return res

    def start(self, name: str = NAME, **presets: Any) -> dict[str, Any]:
        self.prepare(name, **presets)
        return self.cli("start", name)

    def draft(self, name: str = NAME, folder: Path | None = None, **opts: Any) -> Path:
        folder = folder or self.drafts(name, self.root.parent / f"{self.root.name}-initiative-{name}")
        code, res = FakeAgent(folder, name, **opts).drive()
        self.assertEqual(code, 0, res)
        write_verdict(folder)
        return folder

    def run_data(self, root: Path, name: str = NAME) -> dict[str, Any]:
        return hw._run_data(root, name)

    def error(self, *argv: str) -> str:
        return self.cli(*argv, code=1)["error"]["code"]

    def snapshot(self) -> tuple[Any, ...]:
        files = {
            str(p.relative_to(self.root)): p.read_bytes()
            for p in sorted(self.root.rglob("*"))
            if p.is_file() and ".git" not in p.relative_to(self.root).parts and "__pycache__" not in p.parts
        }
        return self.git("symbolic-ref", "HEAD"), self.git("rev-parse", "HEAD"), self.git("ls-files", "-s"), self.git("status", "--porcelain"), files

    def dirty_unrelated_branch(self) -> None:
        self.git("checkout", "-b", "other")
        (self.root / "staged.txt").write_text("staged")
        self.git("add", "staged.txt")
        (self.root / "README.md").write_text("unstaged edit")
        (self.root / "untracked.txt").write_text("untracked")


class TestIsolation(WorkspaceTest):
    def test_start_to_kickoff_leaves_the_checkout_identical(self) -> None:
        origin = self.add_origin()
        self.dirty_unrelated_branch()
        self.prepare()
        before = self.snapshot()
        res = self.cli("start", NAME)
        self.assertEqual(res["workspace"], str(self.workspace))
        self.assertTrue(Path(res["step"]["output_path"]).is_relative_to(self.workspace))
        nxt = self.cli("next", NAME)
        self.assertEqual(nxt["workspace"], str(self.workspace))
        self.draft()
        res = self.cli("decide", NAME)
        self.assertEqual((res["decision"], res["kicked_off"]), ("auto_approve", True))
        self.cli("verify", NAME)
        self.assertEqual(self.snapshot(), before)

        tip = self.git("rev-parse", f"initiative/{NAME}")
        self.assertEqual(self.git("rev-parse", f"initiative/{NAME}", cwd=origin), tip)
        self.assertIn("demo", json.loads(self.git("show", f"{tip}:.cicadas/registry.json"))["initiatives"])
        self.assertTrue(self.git("ls-tree", "--name-only", tip, f".cicadas/active/{NAME}/tasks.md"))
        self.assertIn("headless(demo): kicked_off", self.git("log", "--format=%s", tip))
        self.assertNotIn("headless(", self.git("log", "--format=%s", "other"))
        self.assertEqual(self.git("status", "--porcelain", cwd=self.workspace), "")

    def test_a_feature_starts_from_the_workspace_and_from_the_checkout(self) -> None:
        self.git("add", "-f", ".cicadas")
        self.git("commit", "--allow-empty", "-m", "cicadas state")
        self.git("checkout", "-b", "other")
        self.start()
        self.draft()
        self.cli("decide", NAME)
        for where, name in ((self.workspace, "feat/inside"), (self.root, "feat/outside")):
            os.chdir(where)
            with contextlib.redirect_stdout(io.StringIO()):
                branch.create_branch(name, "i", "src/a.py", initiative=NAME, no_worktree=True)
            registry = utils.load_json(where / ".cicadas" / "registry.json")
            self.assertIn(NAME, registry["initiatives"], name)
            self.assertEqual(registry["branches"][name]["initiative"], NAME)
            if where == self.workspace:
                self.git("checkout", "--", ".", cwd=where)
                self.git("checkout", f"initiative/{NAME}", cwd=where)
        os.chdir(self.root)
        self.cli("verify", NAME)  # the workspace moved to no other branch

    def test_commit_false_creates_nothing_before_kickoff(self) -> None:
        self.git("checkout", "-b", "other")
        refs, head = self.git("for-each-ref"), self.git("rev-parse", "HEAD")
        self.start(commit=False)
        self.draft(folder=self.drafts())
        self.assertEqual((self.git("for-each-ref"), self.git("rev-parse", "HEAD")), (refs, head))
        self.assertEqual(len(worktrees.list_worktrees(self.root)), 1)
        res = self.cli("decide", NAME)
        self.assertNotIn("workspace", res)
        self.assertIn(NAME, utils.load_json(self.cicadas_dir / "registry.json")["initiatives"])

    def test_working_in_place_on_the_initiative_branch(self) -> None:
        self.git("checkout", "-b", f"initiative/{NAME}")
        res = self.start()
        self.assertNotIn("workspace", res)
        self.assertEqual(len(worktrees.list_worktrees(self.root)), 1)
        self.draft(folder=self.drafts())
        self.cli("decide", NAME)
        self.assertIn("headless(demo): kicked_off", self.git("log", "--format=%s"))

    def test_decide_by_relative_script_path_prints_one_json_object(self) -> None:
        self.add_origin()
        self.start()
        self.draft()
        script = os.path.relpath(CICADAS_PY, self.root)
        res = subprocess.run([sys.executable, script, "headless", "decide", NAME, "--json"], cwd=self.root, capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, res.stderr)
        data = json.loads(res.stdout)
        self.assertEqual((data["kicked_off"], data["workspace"]), (True, str(self.workspace)))


class TestFindingsStayLocal(WorkspaceTest):
    def test_a_run_through_kickoff_commits_no_findings_and_verifies_in_a_clone(self) -> None:
        origin = self.add_origin()
        self.start()
        folder = self.draft()
        local: tuple[str, ...] = ("review.md", "security-review.md", "report.html", "reviews/feat%2Fa-code.md", "review-input/1/a.diff")
        for name in (*local, "feedback/round-1/review.md"):
            (folder / name).parent.mkdir(parents=True, exist_ok=True)
            (folder / name).write_text("text")
        self.assertEqual(self.cli("decide", NAME)["kicked_off"], True)

        tip = self.git("rev-parse", f"initiative/{NAME}")
        files = self.git("ls-tree", "-r", "--name-only", tip, ".cicadas").splitlines()
        run = f".cicadas/active/{NAME}/"
        for kept in ("run.json", "consistency-findings.md", "feedback/round-1/review.md"):
            self.assertIn(run + kept, files)
        for name in (*local, "spec-review.json", "escalation.md"):
            self.assertNotIn(run + name, files)
            self.assertNotIn(f".cicadas/drafts/{NAME}/{name}", files)
        self.assertIn(".cicadas/.gitignore", files)
        self.assertIn(".cicadas/.gitattributes", files)
        self.assertEqual(self.git("status", "--porcelain", cwd=self.workspace), "")

        clone = self.root.parent / f"{self.root.name}-clone"
        self.addCleanup(shutil.rmtree, clone, True)
        self.git("clone", "-q", "-b", f"initiative/{NAME}", str(origin), str(clone))
        self.assertFalse((clone / run / "spec-review.json").exists())
        os.chdir(clone)
        self.cli("verify", NAME)
        os.chdir(self.root)


class TestStartCases(WorkspaceTest):
    def test_invalid_presets_and_refusals_create_nothing(self) -> None:
        for presets in ({"build_type": "nope"}, {"requirements": "missing.md"}, {"headless": False}):
            self.prepare(**presets)
            self.cli("start", NAME, code=1)
        self.assertFalse(self.workspace.exists())
        self.assertEqual(self.git("branch", "--list", "initiative/*"), "")
        self.assertFalse((self.drafts() / "run.lock").exists())

    def test_uncommitted_inputs_outside_the_draft_folder_resolve_from_any_checkout(self) -> None:
        (self.root / "docs").mkdir()
        (self.root / "docs" / "req.md").write_text(REQUIREMENTS)
        (self.root / "docs" / "ref.md").write_text("reference")
        second = self.add_worktree("feat/second")
        self.start(requirements="docs/req.md", references=["docs/ref.md", "https://example.com/x"])
        for where in (self.root, second, self.workspace):
            os.chdir(where)
            inputs = self.cli("next", NAME)["inputs"]
            found = [Path(i) if Path(i).is_absolute() else where / i for i in inputs[:2]]
            self.assertEqual([p.read_text() for p in found], [REQUIREMENTS, "reference"], where)
            self.assertEqual(inputs[2], "https://example.com/x")
        os.chdir(self.root)
        self.assertEqual(self.run_data(self.workspace)["source"]["path"], "source/docs/req.md")

    def test_restart_uses_the_workspace_copy(self) -> None:
        self.start()
        self.cli("escalate", NAME, "--reason", "stop", "--blocked", code=20)
        self.cli("escalate", NAME, "--reason", "give up", "--abandon", code=1)
        (self.drafts(root=self.workspace) / "requirements.md").write_text(REQUIREMENTS + "Edited in the workspace.\n")
        (self.drafts() / "requirements.md").write_text("original, ignored")
        self.assertEqual(self.error("start", NAME), "run_failed")
        out = io.StringIO()
        with contextlib.redirect_stderr(out):
            import headless

            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(headless.main(["start", NAME, "--restart"]), 0)
        self.assertIn(f"requirements: {self.drafts(root=self.workspace) / 'requirements.md'}", out.getvalue())
        self.assertEqual((self.drafts() / "requirements.md").read_text(), "original, ignored")

    def test_no_commits_is_no_base(self) -> None:
        shutil.rmtree(self.root / ".git")
        self.git("init", "--initial-branch=main")
        self.prepare()
        self.assertEqual(self.error("start", NAME), "no_base")
        self.assertFalse(self.workspace.exists())

    def test_no_base_fix_works_when_nothing_was_fetched(self) -> None:
        origin = self.outside / "origin.git"
        self.git("init", "--bare", "--initial-branch=develop", str(origin))
        self.git("push", str(origin), "main:develop")
        self.git("remote", "add", "origin", str(origin))
        self.git("checkout", "-b", "topic")
        self.git("branch", "-D", "main")
        self.prepare()
        error = self.cli("start", NAME, code=1)["error"]
        self.assertEqual(error["code"], "no_base")
        for command in ("git fetch origin", "git remote set-head origin -a"):
            self.assertIn(command, error["fix"])
            self.git(*command.split()[1:])
        self.cli("start", NAME)
        self.assertEqual(self.git("rev-parse", f"initiative/{NAME}~1"), self.git("rev-parse", "origin/develop"))

    def test_base_without_origin_or_default_branch_is_head(self) -> None:
        self.git("checkout", "-b", "topic")
        self.git("branch", "-D", "main")
        head = self.git("rev-parse", "HEAD")
        self.start()
        self.assertEqual(self.git("rev-parse", f"initiative/{NAME}~1"), head)

    def test_base_is_origin_when_local_has_diverged(self) -> None:
        self.add_origin()
        self.commit("remote")
        self.git("push", "origin", "main")
        self.git("reset", "--hard", "HEAD~1")
        self.commit("local")
        self.start()
        self.assertEqual(self.git("rev-parse", f"initiative/{NAME}~1"), self.git("rev-parse", "origin/main"))
        self.assertNotEqual(self.git("rev-parse", "--abbrev-ref", "HEAD", cwd=self.workspace), "origin/main")
        self.assertNotEqual(subprocess.run(["git", "rev-parse", f"initiative/{NAME}@{{upstream}}"], capture_output=True).returncode, 0)

    def test_existing_branch(self) -> None:
        self.git("checkout", "-b", "other")
        self.git("checkout", "-b", f"initiative/{NAME}")
        self.commit("work")
        self.git("checkout", "other")
        self.prepare()
        self.assertEqual(self.error("start", NAME), "branch_exists")
        self.git("branch", "-f", f"initiative/{NAME}", "main")
        self.cli("start", NAME)

    def test_existing_directory_is_git_failed_and_leaves_no_branch(self) -> None:
        self.workspace.mkdir()
        self.prepare()
        self.assertEqual(self.error("start", NAME), "git_failed")
        self.assertEqual(self.git("branch", "--list", "initiative/*"), "")

    def test_a_name_already_on_the_base_is_refused_before_anything_is_created(self) -> None:
        (self.cicadas_dir / "registry.json").write_text(json.dumps({"initiatives": {NAME: {"intent": "old"}}, "branches": {}}))
        self.git("add", "-f", ".cicadas/registry.json")
        self.git("commit", "-m", "an initiative of the same name")
        self.prepare()
        self.assertEqual(self.error("start", NAME), "name_in_use")
        self.assertFalse(self.workspace.exists())
        self.assertEqual(self.git("branch", "--list", "initiative/*"), "")

    def test_interactive_worktree_drafts_are_never_touched(self) -> None:
        self.git("checkout", "-b", "other")
        interactive = self.add_worktree(f"initiative/{NAME}", initiative=NAME)
        self.drafts(root=interactive).mkdir(parents=True)
        (self.drafts(root=interactive) / "precious.md").write_text("mine")
        self.prepare()
        self.assertEqual(self.error("start", NAME), "branch_exists")
        self.assertEqual((self.drafts(root=interactive) / "precious.md").read_text(), "mine")

    def test_wrong_branch(self) -> None:
        self.start()
        self.git("checkout", "-b", "elsewhere", cwd=self.workspace)
        self.assertEqual(self.error("next", NAME), "wrong_branch")


class TestCallingCheckout(WorkspaceTest):
    def test_uncommitted_escalate_all_policy_still_escalates(self) -> None:
        (self.cicadas_dir / "review-policy.json").write_text(json.dumps({"schema_version": 1, "mode": "escalate_all"}))
        self.start()
        folder = self.draft()
        res = self.cli("decide", NAME, code=10)
        self.assertIn("policy_escalate_all", [r["code"] for r in res["reasons"]])

        round_1 = folder / "feedback" / "round-1"
        round_1.mkdir(parents=True)
        (round_1 / "review.md").write_text("tighten it")
        res = self.cli("resume", NAME)
        self.assertEqual(res["files"], [str(round_1 / "review.md")])
        self.assertEqual(self.cli("next", NAME)["inputs"], [str(round_1 / "review.md")])
        self.assertEqual(self.run_data(self.workspace)["feedback_rounds"][0]["files"], [f".cicadas/drafts/{NAME}/feedback/round-1/review.md"])


class TestAdoption(WorkspaceTest):
    """Runs started before workspaces exist only in the calling checkout; they committed to whatever was checked out."""

    def old_run(self, **presets: Any) -> None:
        self.git("checkout", "-b", "other")
        self.start(commit=False, **presets)

    def now_commit_enabled(self) -> str:
        path = self.drafts() / "run.json"
        data = json.loads(path.read_text())
        data["commit"] = True
        path.write_text(json.dumps(data))
        return self.git("rev-parse", "other")

    def assert_adopted(self, head: str) -> None:
        self.assertEqual(self.run_data(self.workspace)["phase"], "kicked_off")
        self.assertEqual(self.git("rev-parse", "other"), head)
        self.assertEqual(self.git("symbolic-ref", "--short", "HEAD"), "other")
        self.assertNotEqual(self.run_data(self.root)["phase"], "kicked_off")

    def test_adopted_while_drafting(self) -> None:
        self.old_run()
        head = self.now_commit_enabled()
        src = json.loads((self.drafts() / "run.json").read_text())["source"]["sha256"]
        (self.drafts() / "intake.json").write_text(json.dumps(intake(src)))
        self.assertEqual(self.cli("check", NAME)["workspace"], str(self.workspace))
        self.draft()
        self.cli("decide", NAME)
        self.assert_adopted(head)

    def test_adopted_while_awaiting_review(self) -> None:
        (self.cicadas_dir / "review-policy.json").write_text(json.dumps({"schema_version": 1, "mode": "escalate_all"}))
        self.old_run()
        self.draft(folder=self.drafts())
        self.cli("decide", NAME, code=10)
        head = self.now_commit_enabled()
        self.cli("approve", NAME)
        self.cli("resume", NAME)
        self.assert_adopted(head)

    def test_adopted_when_already_approved(self) -> None:
        (self.cicadas_dir / "review-policy.json").write_text(json.dumps({"schema_version": 1, "mode": "escalate_all"}))
        self.old_run()
        self.draft(folder=self.drafts())
        self.cli("decide", NAME, code=10)
        self.cli("approve", NAME)
        head = self.now_commit_enabled()
        self.cli("resume", NAME)
        self.assert_adopted(head)

    def test_interrupted_adoption_is_redone_from_original(self) -> None:
        old = self.drafts()
        old.mkdir(parents=True)
        (old / "run.json").write_text('{"left": "on the default branch"}')
        self.git("add", "-f", str(old / "run.json"))
        self.git("commit", "-m", "an old run.json on main")
        self.git("checkout", "-b", "other")
        self.git("rm", "-rq", str(old))
        self.git("commit", "-m", "not on this branch")
        self.start(commit=False)
        head = self.now_commit_enabled()
        self.git("branch", f"initiative/{NAME}", "main")
        utils.create_worktree(self.root, f"initiative/{NAME}", self.workspace, initiative=NAME, run_ready=False)
        (self.drafts(root=self.workspace) / "half-copied.md").write_text("partial")
        original = {p.name: p.read_bytes() for p in old.iterdir() if p.is_file() and p.name != "run.lock"}

        self.assertNotIn("workspace", self.cli("next", NAME))  # reading commands leave it alone
        src = json.loads((old / "run.json").read_text())["source"]["sha256"]
        (old / "intake.json").write_text(json.dumps(intake(src)))
        original["intake.json"] = (old / "intake.json").read_bytes()
        self.assertEqual(self.cli("check", NAME)["workspace"], str(self.workspace))
        self.assertFalse((self.drafts(root=self.workspace) / "half-copied.md").exists())
        self.assertIs(worktrees.read_owner(self.workspace)["run_ready"], True)
        self.assertEqual({p.name: p.read_bytes() for p in old.iterdir() if p.is_file() and p.name != "run.lock"}, original)
        self.assertEqual(self.git("rev-parse", "other"), head)


class TestOverlap(WorkspaceTest):
    """Work registered in any worktree counts, so a run in one workspace sees features started in another."""

    def setUp(self) -> None:
        super().setUp()
        self.git("checkout", "-b", "other")

    def register(self, root: Path, name: str, modules: list[str]) -> None:
        path = root / ".cicadas" / "registry.json"
        data = utils.load_json(path) or {"initiatives": {}, "branches": {}}
        data["branches"][name] = {"modules": modules, "initiative": "first"}
        utils.save_json(path, data)

    def first_workspace(self, commit: bool = True) -> Path:
        wt = self.add_worktree("initiative/first", initiative="first")
        self.git("branch", "feat/first")
        if commit:
            self.git("checkout", "feat/first")
            self.commit("first-work")
            self.git("checkout", "other")
        self.register(wt, "feat/first", ["src/a.py"])
        return wt

    def second(self, name: str = NAME) -> dict[str, Any]:
        self.start(name)
        self.draft(name)
        _, res = run_cli("decide", name)
        return res

    def codes(self, res: dict[str, Any], key: str = "reasons") -> list[str]:
        return [r["code"] for r in res[key]]

    def test_second_run_escalates_on_modules_registered_in_first_workspace(self) -> None:
        self.first_workspace()
        res = self.second()
        self.assertEqual(self.codes(res), ["module_overlap"])
        self.assertIn("src/a.py", res["reasons"][0]["detail"])

    def test_merged_work_in_other_worktrees_does_not_escalate(self) -> None:
        self.first_workspace()
        self.git("checkout", "main")
        self.git("merge", "--no-ff", "--no-edit", "feat/first")
        self.git("checkout", "other")
        self.assertEqual(self.second()["decision"], "auto_approve")

    def test_a_dirty_worktree_is_never_skipped(self) -> None:
        self.git("config", "core.logAllRefUpdates", "false")
        self.first_workspace(commit=False)
        self.commit("main-moves-on")
        self.git("checkout", "main")
        self.commit("later")
        self.git("checkout", "other")
        wt = utils.create_worktree(self.root, "feat/first", self.outside / "first")
        (wt / "work.py").write_text("uncommitted")
        self.assertEqual(self.codes(self.second()), ["module_overlap"])
        (wt / "work.py").unlink()
        self.assertEqual(self.second("third")["decision"], "auto_approve")

    def test_a_missing_branch_is_skipped_with_a_warning(self) -> None:
        wt = self.add_worktree("initiative/first", initiative="first")
        self.register(wt, "feat/never-fetched", ["src/a.py"])
        res = self.second()
        self.assertEqual(res["decision"], "auto_approve", res)
        self.assertIn("feat/never-fetched", next(w["detail"] for w in res["warnings"] if w["code"] == "module_overlap"))

    def test_module_lists_are_joined_and_the_checkout_always_counts(self) -> None:
        wt = self.first_workspace()
        self.register(wt, "feat/first", ["src/a.py", "src/b.py"])
        self.register(self.root, "feat/first", ["src/c.py"])
        self.register(self.root, "feat/gone", ["src/d.py"])
        os.chdir(self.root)
        registry, unreadable, skipped = hw.active_registry()
        self.assertEqual(registry["branches"]["feat/first"]["modules"], ["src/a.py", "src/b.py", "src/c.py"])
        self.assertIn("feat/gone", registry["branches"])
        self.assertEqual((unreadable, skipped), ([], []))

    def test_unreadable_worktree_registry_escalates(self) -> None:
        wt = self.add_worktree("feat/x")
        (wt / ".cicadas").mkdir(exist_ok=True)
        (wt / ".cicadas" / "registry.json").write_text("{broken")
        res = self.second()
        self.assertEqual(self.codes(res), ["module_overlap"])
        self.assertIn(str(wt / ".cicadas" / "registry.json"), res["reasons"][0]["detail"])
        self.assertIn("still needs an approver", res["reasons"][0]["detail"])

    def test_missing_locked_worktree_escalates_and_printed_fix_clears_it(self) -> None:
        wt = self.add_worktree("feat/x")
        self.git("worktree", "lock", str(wt))
        shutil.rmtree(wt)
        res = self.second()
        detail = res["reasons"][0]["detail"]
        self.assertIn(f"`git worktree unlock {wt}`, then `git worktree prune`", detail)
        self.git("worktree", "unlock", str(wt))
        self.git("worktree", "prune")
        self.assertEqual(self.second("third")["decision"], "auto_approve")


if __name__ == "__main__":
    unittest.main()
