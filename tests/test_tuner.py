# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""The maintainer's tuner (tools/tuner): measurements and trials."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

REPO: Path = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools" / "tuner"))

import collect  # noqa: E402
import trial  # noqa: E402
import tune  # noqa: E402

SHARED: str = "The widget importer must keep every original row when a zeppelin ledger is replayed twice in a single night."


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout


class TunerCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp: Path = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.project: Path = self.tmp / "zeppelinco"
        build: Path = self.project / ".cicadas" / "archive" / "20260101-000000-ledger-replay"
        write(build / "technical-brief.md", f"# Brief\n\n## Problem Statement\n\n{SHARED}\n\n## Risks and Rollback\n\nNone worth naming.\n")
        write(build / "tech-design.md", f"# Design\n\n## Overview\n\n{SHARED}\n\nSee the Problem Statement.\n")
        write(build / "tasks.md", "# Tasks\n\n- [x] Build it <!-- id: 1 -->\n")
        write(build / "checks.jsonl", json.dumps({"type": "review", "kind": "code", "verdict": "pass", "by": "self"}) + "\n")
        git(self.project, "init", "-q")
        git(self.project, "config", "user.name", "Quill Marrowby")
        git(self.project, "config", "user.email", "quill@example.org")
        git(self.project, "add", "-A")
        git(self.project, "commit", "-qm", "seed")
        # A stand-in maintainer checkout, with a linked worktree.
        self.checkout: Path = self.tmp / "cicadas"
        write(self.checkout / "src" / "cicadas" / "SKILL.md", "Run open_pr.py after the archive. The tasks file lists each step.\n")
        git(self.checkout, "init", "-q")
        git(self.checkout, "config", "user.name", "m")
        git(self.checkout, "config", "user.email", "m@example.org")
        git(self.checkout, "add", "-A")
        git(self.checkout, "commit", "-qm", "seed")
        write(self.checkout / ".cicadas" / "punchlist.md", "### 1. Shorter tech design template\n")
        self.out: Path = self.tmp / "out"
        self.out.mkdir()

    def facts(self, level: int = 1, transcripts: Path | None = None) -> dict:
        return collect.collect([self.project], level, transcripts, self.checkout)


class TestCollect(TunerCase):
    def test_measures_without_writing_to_the_project(self) -> None:
        facts: dict = self.facts()
        self.assertEqual(git(self.project, "status", "--porcelain"), "")
        self.assertEqual(facts["documents"]["tasks.md"]["count"], 1)
        self.assertEqual(facts["repeated"][0]["words"], len(SHARED.split()))
        uncited: set = {(u["document"], u["section"]) for u in facts["uncited"]}
        self.assertIn(("technical-brief.md", "Risks and Rollback"), uncited)
        self.assertNotIn(("technical-brief.md", "Problem Statement"), uncited)
        review: dict = facts["checks"]["review:code"]
        self.assertEqual((review["runs"], review["blocked"], review["remarked"], review["enough"]), (1, 0, 0, False))
        self.assertIn("tests", {g["gate"] for g in facts["gates_skipped"]})
        self.assertEqual(len(facts["overstated"]), 1)
        self.assertIsNone(facts["tokens"])
        self.assertIsNone(facts["history"])
        self.assertEqual(facts["instructions"]["SKILL.md"], 11)

    def test_a_build_from_before_check_records_shows_no_skipped_gate(self) -> None:
        (self.project / ".cicadas" / "archive" / "20260101-000000-ledger-replay" / "checks.jsonl").unlink()
        facts: dict = self.facts()
        self.assertEqual((facts["gates_skipped"], facts["overstated"], facts["predates_recording"]), ([], [], 1))

    def test_level_three_needs_transcripts_and_counts_each_message_once(self) -> None:
        with self.assertRaisesRegex(ValueError, "transcripts"):
            self.facts(level=3)
        folder: Path = self.tmp / "transcripts"
        usage: dict = {"input_tokens": 10, "output_tokens": 5, "cache_read_input_tokens": 100}
        line: str = json.dumps({"cwd": str(self.project), "message": {"id": "m1", "usage": usage}})
        write(folder / "a.jsonl", f"{line}\n{line}\n")
        write(folder / "other.jsonl", json.dumps({"cwd": "/elsewhere", "message": {"id": "m2", "usage": usage}}) + "\n")
        tokens: dict = self.facts(3, folder)["tokens"]
        self.assertEqual((tokens["input"], tokens["output"], tokens["cache_read"], tokens["messages"]), (10, 5, 100, 1))
        write(folder / "a.jsonl", json.dumps({"cwd": str(self.project)}) + "\n")
        self.assertIsNone(self.facts(3, folder)["tokens"])


class TestCountsAndDates(TunerCase):
    def build(self, name: str) -> Path:
        return self.project / ".cicadas" / "archive" / name

    def test_a_remark_is_not_counted_as_stopping_work(self) -> None:
        records: list = [
            {"type": "review", "kind": "code", "verdict": v, "findings": f} for v, f in (("notes", "tidy"), ("block", "bug"), ("pass", ""))
        ]
        write(self.build("20260301-000000-next") / "checks.jsonl", "".join(json.dumps(r) + "\n" for r in records))
        write(self.build("20260301-000000-next") / "events.jsonl", json.dumps({"type": "spec.amended"}) + "\n")
        facts: dict = self.facts()
        row: dict = facts["checks"]["review:code"]
        self.assertEqual((row["runs"], row["blocked"], row["remarked"]), (4, 1, 1))
        self.assertEqual(facts["amendments"], 1)
        self.assertNotIn("amendment", facts["checks"])

    def test_a_spec_review_block_that_was_later_fixed_still_counts(self) -> None:
        folder: Path = self.build("20260301-000000-next")
        blocked: str = json.dumps({"type": "headless.decided", "data": {"reasons": ["reviewer_block"]}})
        write(folder / "events.jsonl", blocked + "\n")
        write(folder / "spec-review.json", json.dumps({"verdict": "PASS_WITH_NOTES", "findings": [1]}))
        row: dict = self.facts()["checks"]["review:spec"]
        self.assertEqual((row["runs"], row["blocked"], row["remarked"]), (2, 1, 1))
        write(folder / "spec-review.json", json.dumps({"verdict": "BLOCK", "findings": [1]}))
        row = self.facts()["checks"]["review:spec"]
        self.assertEqual((row["runs"], row["blocked"]), (1, 1))

    def test_since_leaves_out_older_builds_commits_and_tokens(self) -> None:
        write(self.build("20260301-000000-next") / "tasks.md", "- [ ] one\n")
        lines: list = [
            {
                "timestamp": f"2026-0{month}-01T10:00:00Z",
                "cwd": str(self.project),
                "message": {"id": f"m{month}", "usage": {"input_tokens": month, "output_tokens": 1}},
            }
            for month in (1, 3)
        ]
        write(self.tmp / "transcripts" / "a.jsonl", "".join(json.dumps(x) + "\n" for x in lines))
        facts: dict = collect.collect([self.project], 3, self.tmp / "transcripts", self.checkout, date(2026, 2, 1))
        self.assertEqual([b["name"] for b in facts["builds"]], ["next"])
        self.assertEqual(facts["tokens"]["input"], 3)
        later: dict = collect.collect([self.project], 2, None, self.checkout, date(2099, 1, 1))
        self.assertEqual(later["history"][0]["commits"], 0)


class TestTranscriptsAndOutput(TunerCase):
    def test_a_session_in_a_linked_worktree_counts(self) -> None:
        other: Path = self.tmp / "side-copy"
        git(self.project, "worktree", "add", "-q", str(other))
        line: str = json.dumps({"cwd": str(other), "message": {"id": "m1", "usage": {"input_tokens": 3, "output_tokens": 1}}})
        write(self.tmp / "transcripts" / "a.jsonl", line + "\n")
        self.assertEqual(self.facts(3, self.tmp / "transcripts")["tokens"]["input"], 3)

    def test_a_subfolder_project_does_not_match_its_neighbours(self) -> None:
        folder: Path = self.project / "apps" / "one"
        folder.mkdir(parents=True)
        found: set = collect.spellings(folder)
        self.assertIn(str(folder), found)
        self.assertFalse(any(f.endswith("zeppelinco") for f in found))

    def test_collect_writes_to_a_temp_folder_only(self) -> None:
        with mock.patch.object(tune, "CHECKOUT", self.checkout), mock.patch("tempfile.tempdir", str(self.out)):
            self.assertEqual(tune.main(["collect", str(self.project)]), 0)
        self.assertEqual(len(list(self.out.glob("cicadas-tuner-review-*/facts.json"))), 1)
        self.assertEqual(git(self.project, "status", "--porcelain"), "")


class TestTrial(TunerCase):
    def prepared(self) -> Path:
        work: Path = self.tmp / "work"
        trial.prepare(work, REPO)
        return work

    def lean(self, work: Path, relative: str) -> None:
        path: Path = work / "lean" / "src" / "cicadas" / relative
        path.write_text(path.read_text() + "\n<!-- leaner -->\n")

    def test_refuses_identical_and_unread_changes(self) -> None:
        work: Path = self.prepared()
        with self.assertRaisesRegex(ValueError, "identical"):
            trial.plan(work, ["04-tech-sqlite"], 3, REPO)
        with self.assertRaisesRegex(ValueError, "two runs"):
            trial.plan(work, ["04-tech-sqlite"], 1, REPO)
        self.lean(work, "SKILL.md")
        with self.assertRaisesRegex(ValueError, "SKILL.md"):
            trial.plan(work, ["04-tech-sqlite"], 3, REPO)

    def test_wrong_run_count_starts_nothing(self) -> None:
        work: Path = self.prepared()
        self.lean(work, "templates/tech-design.md")
        plan: dict = trial.plan(work, ["04-tech-sqlite"], 2, REPO)
        self.assertEqual((plan["drafting_runs"], plan["judge_calls"], plan["total"]), (4, 4, 8))
        with mock.patch.object(trial, "draft") as draft, self.assertRaisesRegex(ValueError, "--confirm-runs 8"):
            trial.run(work, ["04-tech-sqlite"], 2, 4, REPO)
        draft.assert_not_called()

    def test_end_to_end_with_the_fake_agent_and_a_judge_command(self) -> None:
        tools: Path = REPO / "evals" / "headless" / "tools"
        work: Path = self.prepared()
        self.lean(work, "templates/tech-design.md")
        seen: Path = self.tmp / "prompts"
        judge: Path = self.tmp / "judge.py"
        reply: str = json.dumps({"covered": [True] * 4, "contradictions": []})
        write(judge, f"import sys\nopen({str(seen)!r}, 'a').write(sys.stdin.read() + chr(0))\nprint({reply!r})\n")
        env: dict = {"CICADAS_EVAL_AGENT_CMD": f"{sys.executable} {tools / 'fake_agent.py'}", "CICADAS_EVAL_JUDGE_CMD": f"{sys.executable} {judge}"}
        with mock.patch.dict(os.environ, env):
            result: str = trial.run(work, ["04-tech-sqlite"], 2, 8, REPO).read_text()
        self.assertIn("04-tech-sqlite: same results", result)
        self.assertIn("min / median / max", result)
        self.assertIn("documents, not", result)
        prompts: list[str] = seen.read_text().split("\0")[:-1]
        self.assertEqual(len(prompts), 4)
        self.assertFalse(any("lean" in p.lower() or str(work) in p for p in prompts))
        self.assertEqual(git(REPO, "status", "--porcelain", "--", "src", "evals"), "")
        # A rerun whose agent cannot start must not reuse the results above.
        with mock.patch.dict(os.environ, {**env, "CICADAS_EVAL_AGENT_CMD": "/no/such/agent"}):
            again: str = trial.run(work, ["04-tech-sqlite"], 2, 8, REPO).read_text()
        self.assertIn("inconclusive: a current run failed", again)

    def test_a_bad_judge_reply_is_retried_then_inconclusive(self) -> None:
        good: dict = {"covered": [True], "contradictions": []}
        with mock.patch.object(trial, "judge", side_effect=[ValueError("no JSON"), good]):
            self.assertEqual(trial.judged("p", 1), good)
        with mock.patch.object(trial, "judge", return_value={"score": 1}) as judge:
            self.assertIsNone(trial.judged("p", 1))
        self.assertEqual(judge.call_count, 2)
        run: dict = {"failed": False, "words": 1, "covered": [True], "checks": 0, "contradictions": 0}
        self.assertEqual(trial.verdict([run], [{**run, "unjudged": True}]), "inconclusive: the judge did not answer")

    def test_verdict_reports_lost_items_and_inconclusive_runs(self) -> None:
        good: dict = {"failed": False, "words": 100, "covered": [True, True], "checks": 0, "contradictions": 0}
        worse: dict = {**good, "covered": [True, False]}
        self.assertEqual(trial.verdict([good], [good]), "same results")
        self.assertEqual(trial.verdict([good], [worse]), "lost: required item 2")
        self.assertEqual(trial.verdict([good], [{**good, "contradictions": 1}]), "worse: contradictions")
        self.assertEqual(trial.verdict([{**good, "failed": True}], [good]), "inconclusive: a current run failed")


if __name__ == "__main__":
    unittest.main()
