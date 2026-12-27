# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

"""Review records decide the gate: open-pr, `cicadas review`, the report and pr_prep must agree on a block."""

import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import build_record as br
import open_pr
import report_evidence as ev
import report_view as rv
import review
from base import CicadasTest
from utils import ensure_ignore_rules

SRC: Path = Path(__file__).resolve().parent.parent / "src" / "cicadas"
SCRIPTS_DIR: Path = SRC / "scripts"
PR_PREP: Path = SRC / "companions" / "cicadas-pr-prep" / "scripts" / "pr_prep.py"


def record(kind: str, verdict: str, branch: str | None, at: int, by: str = "separate") -> dict:
    out: dict = {"type": "review", "kind": kind, "verdict": verdict, "by": by, "model": "m", "timestamp": f"2026-01-01T00:00:{at:02d}+00:00"}
    if branch is not None:
        out["branch"] = branch
    return out


class TestLatestVerdicts(unittest.TestCase):
    def test_latest_by_timestamp_not_file_order(self) -> None:
        found = br.latest_verdicts([record("code", "pass", "feat/a", 2), record("code", "block", "feat/a", 1)])
        self.assertEqual(found[("feat/a", "code")]["verdict"], "pass")

    def test_kinds_and_branches_are_separate(self) -> None:
        found = br.latest_verdicts([record("code", "pass", "feat/a", 1), record("security", "block", "feat/a", 2), record("code", "block", None, 3)])
        self.assertEqual(sorted(found), [("", "code"), ("feat/a", "code"), ("feat/a", "security")])

    def test_skips_and_final_check_are_not_verdicts(self) -> None:
        skip: dict = {"type": "skip", "kind": "code", "reason": "r", "timestamp": "2026-01-01T00:00:09+00:00"}
        self.assertEqual(br.latest_verdicts([skip, record("requirements", "block", "initiative/n", 1)]), {})

    def test_damaged_values_do_not_raise(self) -> None:
        found = br.latest_verdicts([{"type": "review", "kind": "code", "verdict": "block", "branch": 7, "timestamp": None}])
        self.assertEqual(list(found), [("", "code")])


class OneCommit(CicadasTest):
    """A repository where every review saw the same commit, unless a record says otherwise."""

    def setUp(self) -> None:
        super().setUp()
        self.init_git()
        self.head: str = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=self.root, text=True).strip()

    def standing(self, records: list[dict], branch: str | None) -> list[dict]:
        return br.blocking_reviews([{"commit": self.head, **r} for r in records], "initiative/n", self.root, branch)


class TestBlocking(OneCommit):
    def blocked(self, records: list[dict], branch: str | None = None) -> list[tuple[str, str]]:
        return [(str(r.get("branch", "")), r["kind"]) for r in self.standing(records, branch)]

    def test_a_branch_sees_only_its_own_block(self) -> None:
        records = [record("security", "block", "feat/a", 1)]
        self.assertEqual(self.blocked(records, "feat/a"), [("feat/a", "security")])
        self.assertEqual(self.blocked(records, "feat/b"), [])
        self.assertEqual(self.blocked(records), [("feat/a", "security")])

    def test_later_pass_on_the_branch_lifts(self) -> None:
        self.assertEqual(self.blocked([record("code", "block", "feat/a", 1), record("code", "notes", "feat/a", 2)]), [])

    def test_later_pass_on_the_initiative_branch_lifts_only_its_kind(self) -> None:
        records = [record("code", "block", "feat/a", 1), record("security", "block", "feat/a", 2), record("code", "pass", "initiative/n", 3)]
        self.assertEqual(self.blocked(records), [("feat/a", "security")])

    def test_earlier_initiative_pass_lifts_nothing(self) -> None:
        records = [record("code", "pass", "initiative/n", 1), record("code", "block", "feat/a", 2)]
        self.assertEqual(self.blocked(records), [("feat/a", "code")])

    def test_old_records_without_a_branch(self) -> None:
        self.assertEqual(self.blocked([record("code", "block", None, 1)]), [("", "code")])
        self.assertEqual(self.blocked([record("code", "block", None, 1), record("code", "pass", "initiative/n", 2)]), [])


class TestBranchlessAndOddRecords(OneCommit):
    def blocked(self, records: list[dict], branch: str | None) -> list[str]:
        return [r["kind"] for r in self.standing(records, branch)]

    def test_a_block_with_no_branch_counts_on_every_partition(self) -> None:
        records = [record("code", "block", None, 1)]
        self.assertEqual(self.blocked(records, "feat/a"), ["code"])
        self.assertEqual(self.blocked(records + [record("code", "pass", "feat/a", 2)], "feat/a"), [])
        self.assertEqual(self.blocked(records + [record("code", "pass", "feat/a", 2)], "feat/b"), ["code"])
        self.assertEqual(self.blocked(records + [record("code", "pass", "initiative/n", 2)], "feat/b"), [])

    def test_only_a_known_verdict_lifts(self) -> None:
        records = [record("code", "block", "feat/a", 1), record("code", "BLOCK", "feat/a", 2)]
        self.assertEqual(self.blocked(records, "feat/a"), ["code"])


class GateCase(CicadasTest):
    """An initiative `n` with a registered partition, and records written by hand."""

    def setUp(self) -> None:
        super().setUp()
        self.init_git()
        self.folder: Path = self.cicadas_dir / "active" / "n"
        self.folder.mkdir(parents=True)
        (self.folder / "tasks.md").write_text("## Partition: feat/a\n- [x] Run Code Review\n")
        self.register({"feat/a": "n", "feat/b": "n"})
        (self.root / "app.py").write_text("a = 1\n")
        self.git("add", "app.py")
        self.git("commit", "-q", "-m", "base")
        self.git("branch", "-M", "main")
        self.git("checkout", "-q", "-b", "initiative/n")

    def git(self, *args: str) -> str:
        return subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True, text=True).stdout.strip()

    def register(self, branches: dict[str, str]) -> None:
        entries: dict = {name: {"intent": "t", "modules": [], "initiative": owner} for name, owner in branches.items()}
        (self.cicadas_dir / "registry.json").write_text(
            json.dumps({"schema_version": "2.0", "initiatives": {"n": {"intent": "t"}}, "branches": entries})
        )

    def on(self, branch: str) -> None:
        if branch != self.git("rev-parse", "--abbrev-ref", "HEAD"):
            self.git("checkout", "-q", "-B", branch)

    def save(self, *records: dict, folder: Path | None = None) -> None:
        head: str = self.git("rev-parse", "HEAD")
        with open((folder or self.folder) / br.CHECKS_FILE, "a", encoding="utf-8") as handle:
            handle.writelines(json.dumps({"commit": head, **r}) + "\n" for r in records)

    def gate(self, branch: str) -> tuple[int, str]:
        out: io.StringIO = io.StringIO()
        with redirect_stdout(out):
            code: int = open_pr._check_review_verdict(self.root, branch)
        return code, out.getvalue()

    def verdict(self, initiative: str | None = None) -> tuple[int, str]:
        out: io.StringIO = io.StringIO()
        with redirect_stdout(out):
            code: int = review.check_review(initiative=initiative)
        return code, out.getvalue()

    def row(self, label: str) -> rv.Check:
        build = ev.load("n", self.root)
        assert build is not None
        view: rv.View = rv.make_view(build, ev.evaluate_gates(build), [], self.root)
        return next(c for c in view.checks if c.label == label)


class TestRecordedBranch(GateCase):
    def test_record_review_saves_the_branch(self) -> None:
        self.on("feat/a")
        run = subprocess.run(
            [
                sys.executable,
                str(SCRIPTS_DIR / "cicadas.py"),
                "record",
                "review",
                "n",
                "--kind",
                "code",
                "--verdict",
                "pass",
                "--by",
                "self",
                "--model",
                "m",
            ],
            cwd=self.root,
            capture_output=True,
            text=True,
        )
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertEqual(br.read_lines(self.folder / br.CHECKS_FILE)[-1]["branch"], "feat/a")


class TestGate(GateCase):
    def test_partition_refused_on_its_own_block_only(self) -> None:
        self.save(record("security", "block", "feat/a", 1), record("code", "pass", "feat/a", 2), record("code", "pass", "feat/b", 3))
        code, out = self.gate("feat/a")
        self.assertEqual(code, 1)
        self.assertIn("security review blocked on feat/a", out)
        self.assertEqual(self.gate("feat/b")[0], 0)

    def test_initiative_refused_on_any_branch(self) -> None:
        self.save(record("code", "block", "feat/b", 1))
        self.assertEqual(self.gate("initiative/n")[0], 1)

    def test_archived_tweak_refused(self) -> None:
        folder: Path = self.cicadas_dir / "archive" / "20260101-000000-t"
        folder.mkdir(parents=True)
        (folder / "tweaklet.md").write_text("- [x] Run Code Review\n")
        self.save(record("code", "block", "tweak/t", 1), folder=folder)
        self.assertEqual(self.gate("tweak/t")[0], 1)

    def test_partition_missing_from_the_registry_is_still_gated(self) -> None:
        """branch.py does not commit the registry, so a linked worktree may not list its own branch."""
        self.register({})
        self.save(record("code", "block", "feat/a", 1))
        self.assertEqual(self.gate("feat/a")[0], 1)

    def test_missing_review_warns_and_passes(self) -> None:
        code, out = self.gate("feat/a")
        self.assertEqual(code, 0)
        self.assertIn("[WARN]", out)

    def test_records_outrank_review_md(self) -> None:
        (self.folder / "review.md").write_text("**Verdict: BLOCK**\n")
        self.save(record("code", "pass", "feat/a", 1))
        self.assertEqual(self.gate("feat/a")[0], 0)

    def test_review_md_counts_without_a_code_record(self) -> None:
        (self.folder / "review.md").write_text("**Verdict: BLOCK**\n")
        skip: dict = {"type": "skip", "kind": "code", "reason": "r", "timestamp": "2026-01-01T00:00:01+00:00"}
        self.save(record("security", "pass", "feat/a", 2), skip)
        self.assertEqual(self.gate("feat/a")[0], 1)
        self.assertEqual(self.row("Code review").status, rv.FAILED)

    def test_skip_does_not_lift(self) -> None:
        skip: dict = {"type": "skip", "kind": "code", "reason": "r", "timestamp": "2026-01-01T00:00:09+00:00"}
        self.save(record("code", "block", "feat/a", 1), skip)
        self.assertEqual(self.gate("feat/a")[0], 1)
        self.assertEqual(self.row("Code review").status, rv.FAILED)

    def test_open_pr_stops_on_a_security_block(self) -> None:
        self.on("feat/a")
        self.save(record("security", "block", "feat/a", 1))
        out: io.StringIO = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(open_pr.open_pr(base_branch="initiative/n"), 1)


class TestGateEdges(GateCase):
    def record_cli(self, *extra: str) -> "subprocess.CompletedProcess[str]":
        base: list[str] = [sys.executable, str(SCRIPTS_DIR / "cicadas.py"), "record", "review", "n", "--kind", "code"]
        return subprocess.run([*base, "--verdict", "block", "--by", "self", "--model", "m", *extra], cwd=self.root, capture_output=True, text=True)

    def test_detached_head_is_refused_unless_the_branch_is_named(self) -> None:
        self.git("checkout", "-q", "--detach")
        run = self.record_cli()
        self.assertEqual(run.returncode, 1, run.stdout)
        self.assertFalse((self.folder / br.CHECKS_FILE).exists())
        run = self.record_cli("--branch", "initiative/n")
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn("initiative/n", run.stdout)

    def test_an_unknown_branch_name_is_refused(self) -> None:
        self.assertEqual(self.record_cli("--branch", "feat/nope").returncode, 1)

    def test_branch_must_be_an_exact_local_branch_name(self) -> None:
        self.git("branch", "feat/a")
        for name in ("feat/a~0", "feat/a^{commit}", "feat/a@{0}", "Feat/A"):
            self.assertEqual(self.record_cli("--branch", name).returncode, 1, name)
        self.assertFalse((self.folder / br.CHECKS_FILE).exists())

    def test_detached_head_keeps_its_own_commit_when_the_branch_is_named(self) -> None:
        self.git("checkout", "-q", "-b", "feat/a")
        older: str = self.git("rev-parse", "HEAD")
        self.git("commit", "-q", "--allow-empty", "-m", "later")
        self.git("checkout", "-q", "--detach", older)
        self.assertEqual(self.record_cli("--branch", "feat/a").returncode, 0)
        self.assertEqual(br.read_lines(self.folder / br.CHECKS_FILE)[-1]["commit"], older)

    def test_detached_commit_outside_the_named_branch_is_refused(self) -> None:
        self.git("branch", "feat/a")
        self.git("checkout", "-q", "--detach")
        self.git("commit", "-q", "--allow-empty", "-m", "elsewhere")
        self.assertEqual(self.record_cli("--branch", "feat/a").returncode, 1)

    def test_named_branch_saves_that_branch_tip(self) -> None:
        self.git("checkout", "-q", "-b", "feat/a")
        (self.root / "app.py").write_text("a = 2\n")
        self.git("commit", "-q", "-am", "work")
        tip: str = self.git("rev-parse", "HEAD")
        self.git("checkout", "-q", "initiative/n")
        (self.root / "app.py").write_text("a = 3\n")  # uncommitted here, not on the reviewed branch
        self.assertEqual(self.record_cli("--branch", "feat/a").returncode, 0)
        saved: dict = br.read_lines(self.folder / br.CHECKS_FILE)[-1]
        self.assertEqual((saved["commit"], saved["dirty"]), (tip, False))

    def test_a_review_of_an_archived_build_is_not_saved_in_a_draft(self) -> None:
        folder: Path = self.cicadas_dir / "archive" / "20260101-000000-t"
        folder.mkdir(parents=True)
        (folder / "tweaklet.md").write_text("x\n")
        draft: Path = self.cicadas_dir / "drafts" / "t"
        draft.mkdir(parents=True)
        run = subprocess.run(
            [
                sys.executable,
                str(SCRIPTS_DIR / "cicadas.py"),
                "record",
                "review",
                "t",
                "--kind",
                "code",
                "--verdict",
                "pass",
                "--by",
                "self",
                "--model",
                "m",
            ],
            cwd=self.root,
            capture_output=True,
            text=True,
        )
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertTrue((folder / br.CHECKS_FILE).exists())
        self.assertFalse((draft / br.CHECKS_FILE).exists())

    def test_missing_security_review_warns(self) -> None:
        self.save(record("code", "pass", "feat/a", 1))
        code, out = self.gate("feat/a")
        self.assertEqual(code, 0)
        self.assertIn("No security review", out)

    def test_a_draft_does_not_hide_an_archived_block(self) -> None:
        folder: Path = self.cicadas_dir / "archive" / "20260101-000000-t"
        folder.mkdir(parents=True)
        (folder / "tweaklet.md").write_text("x\n")
        self.save(record("code", "block", "tweak/t", 1), folder=folder)
        (self.cicadas_dir / "drafts" / "t").mkdir(parents=True)
        self.assertEqual(self.gate("tweak/t")[0], 1)
        self.assertFalse((self.cicadas_dir / "active" / "t").exists(), "refusing must not recreate the active folder")

    def test_a_hand_written_review_does_not_hide_an_archived_block(self) -> None:
        folder: Path = self.cicadas_dir / "archive" / "20260101-000000-t"
        folder.mkdir(parents=True)
        (folder / "tweaklet.md").write_text("x\n")
        self.save(record("code", "block", "tweak/t", 1), folder=folder)
        leftover: Path = self.cicadas_dir / "active" / "t"
        leftover.mkdir(parents=True)
        (leftover / "review.md").write_text("**Verdict: PASS**\n")
        self.assertEqual(self.gate("tweak/t")[0], 1)

    def test_record_and_report_do_not_write_through_links(self) -> None:
        outside: tempfile.TemporaryDirectory = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        target: Path = Path(outside.name) / "target"
        target.write_text("keep")
        ran: Path = Path(outside.name) / "ran"
        (self.folder / br.CHECKS_FILE).symlink_to(target)
        (self.folder / "report.html").symlink_to(target)
        commands: tuple[tuple[str, ...], ...] = (
            ("record", "tests", "n", "--", "touch", str(ran)),
            ("record", "skip", "n", "--kind", "qa", "--reason", "r"),
            ("record", "pr", "n", "https://example.invalid/1"),
            ("report", "n"),
        )
        for command in commands:
            run = subprocess.run([sys.executable, str(SCRIPTS_DIR / "cicadas.py"), *command], cwd=self.root, capture_output=True, text=True)
            self.assertEqual(run.returncode, 1, f"{command}: {run.stdout}{run.stderr}")
        self.assertEqual(target.read_text(), "keep")
        self.assertFalse(ran.exists(), "the command must not run when nothing can be recorded")

    def test_unregistered_partition_of_an_archived_build(self) -> None:
        self.register({})
        folder: Path = self.cicadas_dir / "archive" / "20260101-000000-old"
        folder.mkdir(parents=True)
        (folder / "tasks.md").write_text("x\n")
        self.save(record("code", "block", "feat/z", 1), folder=folder)
        self.assertEqual(self.gate("feat/z")[0], 1)

    def test_partition_tied_to_no_build_warns(self) -> None:
        self.register({})
        code, out = self.gate("feat/unknown")
        self.assertEqual(code, 0)
        self.assertIn("[WARN]", out)

    def test_a_damaged_record_line_warns(self) -> None:
        (self.folder / br.CHECKS_FILE).write_text('{"type":"review","kind":"co\n')
        self.assertIn("could not be read", self.gate("feat/a")[1])

    def test_any_block_in_review_md_blocks(self) -> None:
        (self.folder / "review.md").write_text("**Verdict: PASS**\n\n**Verdict: BLOCK**\n")
        self.assertEqual(self.gate("feat/a")[0], 1)

    def test_named_initiative_says_which_branch_it_checked(self) -> None:
        self.save(record("code", "pass", "feat/a", 1), record("code", "block", "feat/b", 2))
        self.on("feat/a")
        self.assertIn("feat/a", self.verdict("n")[1])


class TestVerdictCommand(GateCase):
    def test_current_partition(self) -> None:
        self.save(record("code", "notes", "feat/a", 1), record("code", "block", "feat/b", 2))
        self.on("feat/a")
        code, out = self.verdict()
        self.assertEqual((code, "PASS WITH NOTES" in out), (0, True))

    def test_block(self) -> None:
        self.save(record("code", "pass", "feat/a", 1), record("security", "block", "feat/a", 2))
        self.on("feat/a")
        self.assertEqual(self.verdict()[0], 1)

    def test_partition_without_its_own_review(self) -> None:
        self.save(record("code", "pass", "feat/b", 1))
        self.on("feat/a")
        self.assertEqual(self.verdict()[0], 2)

    def test_named_initiative_covers_every_branch(self) -> None:
        self.save(record("code", "block", "feat/b", 1))
        self.assertEqual(self.verdict("n")[0], 1)


class TestReportAgrees(GateCase):
    def test_block_on_one_partition_shows_after_a_later_pass_elsewhere(self) -> None:
        self.save(
            record("code", "block", "feat/a", 1),
            record("code", "pass", "feat/b", 2),
            record("security", "block", "feat/a", 3),
            record("security", "pass", "feat/b", 4),
        )
        for label in ("Code review", "Security review"):
            row: rv.Check = self.row(label)
            self.assertEqual(row.status, rv.FAILED, label)
            self.assertIn("feat/a", row.detail)

    def test_gate_row_follows_records_not_review_md(self) -> None:
        self.register({"feat/a": "n"})  # the gate is per partition, and only this one is reviewed
        (self.folder / "review.md").write_text("## Code Review: feat/a\n**Verdict: BLOCK**\n")
        self.save(record("code", "pass", "feat/a", 1))
        build = ev.load("n", self.root)
        assert build is not None
        gate = next(g for g in ev.evaluate_gates(build) if g.id == "code-review")
        self.assertEqual(gate.state, ev.DONE)


class TestReportRows(GateCase):
    def test_notes_on_one_partition_survive_a_later_pass(self) -> None:
        self.save(record("code", "notes", "feat/a", 1), record("code", "pass", "feat/b", 2))
        row: rv.Check = self.row("Code review")
        self.assertEqual(row.status, rv.NOTES)
        self.assertIn("feat/a", row.detail)

    def test_notes_row_shows_who_left_the_notes(self) -> None:
        self.save({**record("code", "notes", "feat/a", 1, by="self"), "findings": "look here"}, record("code", "pass", "feat/b", 2))
        row: rv.Check = self.row("Code review")
        self.assertIn("Self-review", row.detail)
        self.assertEqual(row.more, "look here")

    def test_older_notes_do_not_make_the_row_out_of_date(self) -> None:
        def commit(text: str) -> str:
            (self.root / "app.py").write_text(text)
            self.git("commit", "-q", "-am", text)
            return self.git("rev-parse", "HEAD")

        first: str = commit("a = 2\n")
        second: str = commit("a = 3\n")
        self.save({**record("code", "notes", "feat/a", 1), "commit": first}, {**record("code", "pass", "feat/b", 2), "commit": second})
        self.assertEqual(self.row("Code review").status, rv.NOTES)

    def test_review_md_gives_only_coverage_to_records_without_a_branch(self) -> None:
        self.register({"feat/a": "n"})
        (self.folder / "review.md").write_text("## Code Review: feat/a\n**Verdict: BLOCK**\n")
        self.save(record("code", "pass", None, 1))
        build = ev.load("n", self.root)
        assert build is not None
        self.assertEqual(next(g for g in ev.evaluate_gates(build) if g.id == "code-review").state, ev.DONE)

    def test_file_order_does_not_revive_a_lifted_block(self) -> None:
        self.save(record("code", "pass", "initiative/n", 3), record("code", "block", "feat/a", 1))
        self.assertEqual(self.row("Code review").status, rv.PASSED)

    def test_a_branchless_record_covers_a_tweak(self) -> None:
        folder: Path = self.cicadas_dir / "active" / "t"
        folder.mkdir(parents=True)
        (folder / "tweaklet.md").write_text("- [x] Run Code Review\n")
        self.save(record("code", "pass", None, 1), folder=folder)
        build = ev.load("t", self.root)
        assert build is not None
        self.assertEqual(next(g for g in ev.evaluate_gates(build) if g.id == "code-review").state, ev.DONE)


class TestPrPrepAgrees(GateCase):
    def findings(self, branch: str) -> list[str]:
        self.on(branch)
        (self.folder / "approach.md").write_text("x\n")
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", "work")
        run = subprocess.run([sys.executable, str(PR_PREP), "check", "--base", "main"], cwd=self.root, capture_output=True, text=True)
        return [line for line in run.stdout.splitlines() if "BLOCK" in line and "review" in line.lower()]

    def test_a_block_with_no_branch_is_not_reported_clean(self) -> None:
        self.save(record("code", "block", None, 1))
        self.assertTrue(any("code review blocked" in line for line in self.findings("feat/a")))

    def test_security_block_on_own_branch(self) -> None:
        self.save(record("security", "block", "feat/a", 1), record("code", "pass", "feat/a", 2))
        self.assertTrue(any("security review blocked on feat/a" in line for line in self.findings("feat/a")))

    def test_initiative_sees_a_partition_block_after_a_later_pass(self) -> None:
        self.save(record("code", "block", "feat/a", 1), record("code", "pass", "feat/b", 2))
        self.assertTrue(any("code review blocked on feat/a" in line for line in self.findings("initiative/n")))



class TestLiftNeedsTheBlockedCommit(GateCase):
    """A pass on the initiative branch says nothing about a partition it did not contain."""

    def setUp(self) -> None:
        super().setUp()
        self.on("feat/a")
        (self.root / "a.py").write_text("x = 1\n")
        self.git("add", "a.py")
        self.git("commit", "-q", "-m", "partition")
        self.blocked: str = self.git("rev-parse", "HEAD")
        self.save(record("code", "block", "feat/a", 1))
        self.git("checkout", "-q", "initiative/n")

    def both(self) -> tuple[int, str]:
        """The exit code of the gate, and pr_prep's messages, on the initiative branch."""
        command: list[str] = [sys.executable, str(PR_PREP), "check", "--json"]
        run = subprocess.run(command, cwd=self.root, capture_output=True, text=True, check=False)
        return self.gate("initiative/n")[0], " ".join(f["message"] for f in json.loads(run.stdout)["findings"])

    def test_a_pass_before_the_merge_leaves_the_block(self) -> None:
        self.save(record("code", "pass", "initiative/n", 2))
        code, prep = self.both()
        self.assertEqual(code, 1)
        self.assertIn("blocked on feat/a", prep)
        self.assertEqual(self.row("Code review").status, rv.FAILED)

    def test_a_pass_after_the_merge_lifts_it(self) -> None:
        self.git("merge", "-q", "--no-ff", "-m", "merge", "feat/a")
        self.save(record("code", "pass", "initiative/n", 2))
        code, prep = self.both()
        self.assertEqual(code, 0)
        self.assertNotIn("blocked on", prep)

    def test_a_commit_git_does_not_know_lifts_nothing(self) -> None:
        self.git("merge", "-q", "--no-ff", "-m", "merge", "feat/a")
        for commit in ("0" * 40, "--all", None):
            (self.folder / br.CHECKS_FILE).write_text("")
            lift: dict = {**record("code", "pass", "initiative/n", 2), "commit": commit}
            self.save({**record("code", "block", "feat/a", 1), "commit": self.blocked}, lift)
            self.assertEqual(self.gate("initiative/n")[0], 1, commit)

    def test_a_pass_on_the_partition_needs_no_ancestry(self) -> None:
        self.save({**record("code", "pass", "feat/a", 2), "commit": "0" * 40})
        self.assertEqual(self.gate("initiative/n")[0], 0)


class TestLocalFindings(GateCase):
    def saved(self, *args: str) -> str:
        run = subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / "build_record.py"), "review", "n", "--by", "separate", "--model", "m", *args],
            cwd=self.root, capture_output=True, text=True, check=False,
        )
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        return (self.folder / br.CHECKS_FILE).read_text()

    def test_findings_go_to_an_ignored_file_and_the_report_reads_it(self) -> None:
        self.on("feat/a")
        (self.root / "f.md").write_text("- a flaw in app.py")
        records: str = self.saved("--kind", "security", "--verdict", "block", "--findings", "f.md")
        self.assertNotIn("findings", records)
        self.assertNotIn("a flaw", records)
        target: Path = self.folder / "reviews" / "feat%2Fa-security.md"
        self.assertEqual(target.read_text().split("\n", 1)[1], "- a flaw in app.py")
        self.git("check-ignore", str(target))
        self.assertEqual(self.row("Security review").more, "- a flaw in app.py")
        target.unlink()
        row: rv.Check = self.row("Security review")
        self.assertEqual((row.status, row.more), (rv.FAILED, ""))

    def test_a_review_without_findings_drops_the_earlier_ones(self) -> None:
        self.on("feat/a")
        self.git("commit", "-q", "--allow-empty", "-m", "partition work")  # a branch with no commits has nothing to pass
        (self.root / "f.md").write_text("- old")
        self.saved("--kind", "code", "--verdict", "block", "--findings", "f.md")
        self.saved("--kind", "code", "--verdict", "pass")
        self.assertFalse((self.folder / "reviews" / "feat%2Fa-code.md").exists())

    def test_two_branch_names_do_not_share_a_file(self) -> None:
        (self.root / "f.md").write_text("- for a-b")
        self.on("feat/a-b")
        self.saved("--kind", "code", "--verdict", "block", "--findings", "f.md")
        self.on("feat/a/b")
        self.saved("--kind", "code", "--verdict", "pass")
        self.assertIn("- for a-b", (self.folder / "reviews" / "feat%2Fa-b-code.md").read_text())

    def test_a_long_branch_name_still_gets_its_own_file(self) -> None:
        (self.root / "f.md").write_text("- long")
        wide: str = "\u6f22" * 40
        names: list[str] = [f"feat/{wide}{end}" for end in ("a", "b")]
        for name in names:
            self.on(name)
            self.saved("--kind", "code", "--verdict", "notes", "--findings", "f.md")
        self.assertEqual(len(list((self.folder / "reviews").iterdir())), 2)
        self.assertEqual(self.row("Code review").more, "- long")

    def test_a_newer_record_from_elsewhere_does_not_get_older_findings(self) -> None:
        self.on("feat/a")
        (self.root / "f.md").write_text("- old flaw")
        self.saved("--kind", "code", "--verdict", "block", "--findings", "f.md")
        self.save({**record("code", "notes", "feat/a", 1), "timestamp": "2999-01-01T00:00:00+00:00"})  # recorded in another checkout
        self.assertEqual(self.row("Code review").more, "")

    def test_links_are_neither_written_nor_read(self) -> None:
        self.on("feat/a")
        outside: Path = self.root / "outside"
        outside.mkdir()
        (self.folder / "reviews").symlink_to(outside, target_is_directory=True)
        (self.root / "f.md").write_text("- a flaw")
        command: list[str] = [sys.executable, str(SCRIPTS_DIR / "build_record.py"), "review", "n", "--kind", "code", "--verdict", "block"]
        command += ["--by", "self", "--model", "m", "--findings", "f.md"]
        self.assertEqual(subprocess.run(command, cwd=self.root, capture_output=True, check=False).returncode, 1)
        self.assertEqual(list(outside.iterdir()), [])
        saved: dict = record("code", "notes", "feat/a", 1)
        (outside / "feat%2Fa-code.md").write_text(f"<!-- review {saved['timestamp']} -->\nprivate")
        self.save(saved)
        self.assertEqual(self.row("Code review").more, "")

    def test_an_old_record_keeps_its_findings(self) -> None:
        self.on("feat/a")
        self.save({**record("code", "notes", "feat/a", 1), "findings": "kept in the record"})
        self.assertEqual(self.row("Code review").more, "kept in the record")

    def test_the_rules_work_from_a_linked_worktree_and_keep_lines(self) -> None:
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "state")
        other: Path = self.root.parent / f"{self.root.name}-wt"
        self.git("worktree", "add", "-q", str(other), "-b", "feat/wt")
        (other / ".cicadas" / ".gitignore").write_text("mine.txt")
        subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / "build_record.py"), "review", "n", "--kind", "code", "--verdict", "pass",
             "--by", "self", "--model", "m"],
            cwd=other, check=True, capture_output=True,
        )
        lines: list[str] = (other / ".cicadas" / ".gitignore").read_text().splitlines()
        self.assertEqual((lines[0], lines.count("active/*/reviews")), ("mine.txt", 1))
        self.assertIn("checks.jsonl merge=union", (other / ".cicadas" / ".gitattributes").read_text())


class TestIgnoreRules(CicadasTest):
    def ignored(self, path: str) -> bool:
        return subprocess.run(["git", "check-ignore", "-q", "--no-index", path], cwd=self.root, check=False).returncode == 0

    def test_every_findings_path_and_nothing_else(self) -> None:
        self.init_git()
        (self.root / ".gitignore").write_text(".env\n")
        ensure_ignore_rules(self.root)
        for path in (
            "active/x/reviews/feat-a-code.md", "reviews/r.md", "drafts/x/review.md", "active/x/security-review.md", "active/x/report.html",
            "active/x/review-input/1/a.diff", "drafts/x/spec-review.json", "active/x/escalation.md", "archive/1-x/review.md",
            "archive/1-x/feedback/round-1/a.md", "archive/1-x/sub/review-feedback.md",
        ):
            self.assertTrue(self.ignored(f".cicadas/{path}"), path)
        for path in (
            "active/x/feedback/round-1/review.md", "drafts/x/feedback/round-1/review.md", "active/x/consistency-findings.md",
            "active/x/checks.jsonl", "canon/slices/reviews/summary.md", "canon/review.md", "review-findings.md",
        ):
            self.assertFalse(self.ignored(f".cicadas/{path}"), path)
        for path in ("canon/.env", "active/x/feedback/round-1/.env", "drafts/x/.env"):
            self.assertTrue(self.ignored(f".cicadas/{path}"), f"{path}: the project's own rule no longer applies")

    def test_init_kickoff_and_report_write_the_rules(self) -> None:
        self.init_git()
        rules: Path = self.cicadas_dir / ".gitignore"
        commands: tuple[list[str], ...] = (["init.py", "--no-tutorial"], ["kickoff.py", "n", "--intent", "i"], ["report.py", "n"])
        for script, *args in commands:
            rules.unlink(missing_ok=True)
            run = subprocess.run([sys.executable, str(SCRIPTS_DIR / script), *args], cwd=self.root, capture_output=True, text=True, check=False)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            self.assertIn("active/*/reviews", rules.read_text(), script)


if __name__ == "__main__":
    unittest.main()
