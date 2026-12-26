# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""The maintainer's tuner (tools/tuner): measurements, the privacy gate and trials."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO: Path = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools" / "tuner"))

import collect  # noqa: E402
import inbox  # noqa: E402
import trial  # noqa: E402

SHARED: str = "The widget importer must keep every original row when a zeppelin ledger is replayed twice in a single night."


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout


COMMON: str = (
    "Trim shorten shorter the tech technical design template. Sections repeat the brief. Repeated text in one build. Point at the brief instead. "
    "About a fifth of the words. Text repeats between documents. "
    "Spec driven development agent workflows tools error. Seen asked mail under see for it call "
    "again step must keep every original row when a is twice. The tasks file and are fine. "
    "Problem statement risks none worth naming overview.\n"
)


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
        write(self.checkout / "docs" / "words.md", COMMON)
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
        self.assertEqual((review["runs"], review["changed"], review["enough"]), (1, 0, False))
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


class TestInbox(TunerCase):
    def finding(self, **over: str) -> dict:
        base: dict = {
            "title": "Trim the tech design template",
            "problem": "Sections repeat the brief.",
            "evidence": "Repeated text in one build.",
            "change": "Point at the brief instead.",
            "saving": "About a fifth of the words.",
            "kind": "tokens",
        }
        return {**base, **over}

    def submit(self, finding: dict, report: str = "Text repeats between documents.", queries: list | None = None) -> Path:
        write(self.out / "facts.json", json.dumps(self.facts()))
        write(self.out / "findings.json", json.dumps({"queries": queries or [], "findings": [finding]}))
        write(self.out / "report.md", report)
        return inbox.submit(self.out / "facts.json", self.out / "findings.json", self.out / "report.md", self.checkout)

    def test_clean_findings_are_filed_in_the_main_checkout_from_a_worktree(self) -> None:
        worktree: Path = self.tmp / "cicadas-wt"
        git(self.checkout, "worktree", "add", "-q", str(worktree))
        main: Path = self.checkout
        self.checkout = worktree
        filed: Path = self.submit(self.finding())
        self.assertEqual(filed.parent, main / ".cicadas" / "inbox")
        self.assertIn("Possible duplicate of: Shorter tech design template", filed.read_text())
        self.assertNotIn("inbox", git(main, "status", "--porcelain", "--untracked-files=all"))
        self.assertEqual(git(self.project, "status", "--porcelain"), "")

    def test_private_text_is_refused_and_nothing_is_written(self) -> None:
        for bad in (
            "Seen in zeppelinco.",
            "The ledger-replay build.",
            "Quill Marrowby asked.",
            "Mail quill@example.org.",
            "Under /Users/quill/code.",
            "See src/ledger/rows.py for it.",
            "Call `rows` again.",
            "The replay_ledger step.",
            "it must keep every original row when a zeppelin ledger is replayed twice",
        ):
            with self.subTest(bad), self.assertRaises(inbox.Refused):
                self.submit(self.finding(evidence=bad))
        self.assertFalse((self.checkout / ".cicadas" / "inbox").exists())

    def test_parts_and_near_forms_of_private_words_are_refused(self) -> None:
        build: Path = self.project / ".cicadas" / "archive" / "20260101-000000-ledger-replay"
        write(build / "prd.md", "Globex pays through InvoiceReconciler and reconcile() in dunning jobs.\n")
        git(self.project, "remote", "add", "origin", "git@gitlab.initech-corp.com:initech/billing/core.git")
        for bad in (
            "Globex rules apply.",
            "The Zeppelin service.",
            "Quill asked.",
            "Marrowby asked.",
            "The ledger replay build.",
            "Initech asked.",
            "InvoiceReconciler is slow.",
            "The reconcile() call.",
            "A QuotaError happens.",
            "Ticket PAY-4417.",
            "Under ~/secretwork now.",
            "See https://initech.example/wiki/Globex-limits now.",
        ):
            with self.subTest(bad):
                with self.assertRaises(inbox.Refused):
                    self.submit(self.finding(evidence=bad))
                self.assertTrue(inbox.query_problems(bad, self.facts(), self.checkout), bad)

    def test_short_and_non_latin_names_are_refused(self) -> None:
        for folder, author in (("hp", "Bo Ng"), ("ui-v2", "\u674e\u4f1f")):
            with self.subTest(folder):
                moved: Path = self.project.rename(self.tmp / folder)
                self.project = moved
                git(moved, "config", "user.name", author)
                for bad in (f"Seen in {folder} design.", f"{author} asked."):
                    self.assertTrue(inbox.query_problems(bad, self.facts(), self.checkout), bad)

    def test_approval_covers_identifiers_and_is_recorded(self) -> None:
        facts: dict = self.facts()
        self.assertTrue(inbox.query_problems("LangChain design", facts, self.checkout))
        self.assertEqual(inbox.query_problems("LangChain design", facts, self.checkout, ["LangChain"]), [])
        write(self.checkout / "docs" / "adr.md", "See ADR-1 in UTF-8.\n")
        git(self.checkout, "add", "-A")
        self.assertEqual(inbox.query_problems("ADR-2 and UTF-8 design", facts, self.checkout), [])
        write(self.out / "facts.json", json.dumps(facts))
        write(self.out / "findings.json", json.dumps({"queries": [], "findings": [self.finding()]}))
        write(self.out / "report.md", "LangChain.")
        filed: Path = inbox.submit(self.out / "facts.json", self.out / "findings.json", self.out / "report.md", self.checkout, ["LangChain"])
        self.assertIn("approved by the maintainer: LangChain", filed.read_text())

    def test_a_session_in_a_linked_worktree_is_checked(self) -> None:
        other: Path = self.tmp / "side-copy"
        git(self.project, "worktree", "add", "-q", str(other))
        write(self.tmp / "transcripts" / "a.jsonl", json.dumps({"cwd": str(other), "text": "vortexium"}) + "\n")
        self.assertTrue(inbox.query_problems("vortexium", self.facts(3, self.tmp / "transcripts"), self.checkout))

    def test_words_in_other_alphabets_are_refused(self) -> None:
        write(
            self.project / ".cicadas" / "archive" / "20260101-000000-ledger-replay" / "prd.md",
            "\u0420\u043e\u043c\u0430\u0448\u043a\u0430 is the client.\n",
        )
        self.assertTrue(inbox.query_problems("\u0420\u043e\u043c\u0430\u0448\u043a\u0430 design", self.facts(), self.checkout))

    def test_a_subfolder_project_does_not_match_its_neighbours(self) -> None:
        sub: Path = self.project / "apps" / "one"
        sub.mkdir(parents=True)
        found: set = collect.spellings(sub)
        self.assertIn(str(sub), found)
        self.assertFalse(any(f.endswith("zeppelinco") for f in found))

    def test_a_word_the_maintainer_approved_passes(self) -> None:
        facts: dict = self.facts()
        self.assertTrue(inbox.query_problems("zeppelin design", facts, self.checkout))
        self.assertEqual(inbox.query_problems("ledger design", facts, self.checkout, ["ledger", "ledger-replay"]), [])

    def test_transcripts_in_any_layout_are_checked(self) -> None:
        folder: Path = self.tmp / "transcripts"
        write(folder / "a.json", json.dumps([{"cwd": str(self.project), "text": "Vortexium quota"}], indent=2))
        self.assertTrue(inbox.query_problems("vortexium", self.facts(3, folder), self.checkout))
        write(folder / "a.json", "{}")
        with self.assertRaisesRegex(inbox.Refused, "no transcript"):
            inbox.query_problems("design", self.facts(3, folder), self.checkout)

    def test_a_project_without_git_is_never_written_into(self) -> None:
        shutil.rmtree(self.project / ".git")
        self.out = self.project / ".cicadas" / "scratch"
        self.assertTrue(inbox.in_a_project(self.out))
        with self.assertRaises(ValueError):
            trial.prepare(self.project / "work", REPO)

    def test_cicadas_own_words_and_names_are_allowed(self) -> None:
        self.submit(self.finding(evidence="The tasks file and open_pr.py are fine."))

    def test_technique_needs_a_source_and_facts_must_still_match(self) -> None:
        with self.assertRaisesRegex(inbox.Refused, "source"):
            self.submit(self.finding(kind="technique"))
        write(self.out / "facts.json", json.dumps(self.facts()))
        write(self.out / "findings.json", json.dumps({"queries": [], "findings": [self.finding()]}))
        write(self.out / "report.md", "x")
        shutil.rmtree(self.project)
        with self.assertRaisesRegex(inbox.Refused, "no longer"):
            inbox.submit(self.out / "facts.json", self.out / "findings.json", self.out / "report.md", self.checkout)

    def test_inputs_inside_a_git_tree_are_refused(self) -> None:
        self.out = self.checkout / "scratch"
        with self.assertRaisesRegex(inbox.Refused, "git"):
            self.submit(self.finding())

    def test_queries_are_checked_before_they_are_sent(self) -> None:
        facts: dict = self.facts()
        self.assertEqual(inbox.query_problems("spec driven development agent workflows", facts, self.checkout), [])
        for bad in ("zeppelinco spec tools", "Quill Marrowby", "replay_ledger error"):
            self.assertTrue(inbox.query_problems(bad, facts, self.checkout), bad)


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
