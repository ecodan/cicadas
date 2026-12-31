"""Spec-quality smoke check: harness proof with stubs. No model call is made in this module.

The stub spec set (tests/fixtures/spec_quality_stub) is hand-written for request 04 to prove the checks and the pass
rule. It is not a saved example. Saved examples come from an approved live run and are tested in SavedExamples.
The control inputs (evals/spec-quality/controls) are fixed copies of request 01; their pinned differences are tested here.
"""

from __future__ import annotations

import difflib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT: Path = Path(__file__).resolve().parent.parent
SPEC_DIR: Path = ROOT / "evals" / "spec-quality"
STUB: Path = ROOT / "tests" / "fixtures" / "spec_quality_stub"
RUN_GOOD: Path = SPEC_DIR / "runs" / "20261230T003213Z" / "01-product-reminders" / "out"
CONTROLS: Path = SPEC_DIR / "controls" / "01-product-reminders"
sys.path.insert(0, str(SPEC_DIR))
sys.path.insert(0, str(ROOT / "src" / "cicadas" / "scripts"))

import checks  # noqa: E402
import judge_openrouter  # noqa: E402
import live  # noqa: E402
import run  # noqa: E402
from checks import Budget, FactAnswer, RunRecord  # noqa: E402
from live import CallResult, JudgeFn, JudgeResult, LiveConfig  # noqa: E402

SPEC_04: checks.RequestSpec = checks.load_request("04-tech-sqlite")
SPEC_01: checks.RequestSpec = checks.load_request("01-product-reminders")
DOCS: tuple[str, ...] = ("prd.md", "approach.md", "tasks.md")


def stub_copy(tmp: Path) -> Path:
    dest: Path = tmp / "stub"
    shutil.copytree(STUB, dest)
    return dest


def stub_texts() -> dict[str, str]:
    return checks.texts_from_dir(STUB, SPEC_04) or {}


def read_copy(copy: str) -> dict[str, str]:
    return {doc: (CONTROLS / copy / doc).read_text(encoding="utf-8") for doc in DOCS}


def changed_hunks(old: str, new: str) -> list[tuple[list[str], list[str]]]:
    a: list[str] = old.splitlines()
    b: list[str] = new.splitlines()
    return [(a[i1:i2], b[j1:j2]) for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b).get_opcodes() if tag != "equal"]


def line_with(body: str, match: re.Match[str]) -> str:
    start: int = body.rfind("\n", 0, match.start()) + 1
    end: int = body.find("\n", match.end())
    return body[start:] if end == -1 else body[start:end]


def control_judge(spec: checks.RequestSpec, texts: dict[str, str], facts: tuple, budget: float) -> JudgeResult:
    """Stub judge for request 01. Fact F5 has no anchor, so 'email' stands in for it. FR-1.1 is restated when its
    criteria are the single vague line. Each call costs 0.01, the judge ceiling."""
    body: str = checks.joined(texts)
    answers: dict[str, FactAnswer] = {}
    for f in facts:
        pattern: str | None = f.anchor or ("email" if f.id == "F5" else None)
        m: re.Match[str] | None = re.search(pattern, body, re.IGNORECASE) if pattern else None
        answers[f.id] = FactAnswer("specified", line_with(body, m)) if m else FactAnswer("missing", "")
    acceptance: dict[str, str] = {
        fr: ("restated" if fr == "FR-1.1" and "- works correctly" in body else "observable") for fr in checks.requirement_ids(texts.get("prd.md", ""))
    }
    return JudgeResult(True, 0.01, answers, acceptance)


def is_control(texts: dict[str, str]) -> bool:
    """The control copies carry prd.md; a draft of request 04 carries technical-brief.md instead."""
    return "technical-brief.md" not in texts


class ControlCopies(unittest.TestCase):
    """The fixed control inputs for request 01. Each difference the gate depends on is pinned here."""

    def test_each_copy_has_the_three_documents(self) -> None:
        for copy in ("good", "c1-missing-fact", "c2-vague-criteria"):
            with self.subTest(copy=copy):
                for doc in DOCS:
                    self.assertTrue((CONTROLS / copy / doc).is_file(), f"{copy}/{doc}")

    def test_good_copy_is_the_unedited_draft_of_the_2026_12_30_run(self) -> None:
        if not RUN_GOOD.is_dir():
            self.skipTest("the 2026-12-30 run folder is not in this checkout")
        for doc in DOCS:
            with self.subTest(doc=doc):
                self.assertEqual((CONTROLS / "good" / doc).read_text(), (RUN_GOOD / doc).read_text())

    def test_c1_removes_fact_f5_from_every_file(self) -> None:
        self.assertIn("email", (CONTROLS / "good" / "prd.md").read_text().lower())
        for doc, text in read_copy("c1-missing-fact").items():
            with self.subTest(doc=doc):
                self.assertNotIn("email", text.lower())
                self.assertNotIn("push", text.lower())

    def test_c1_has_no_wording_left_that_rules_out_email_or_push(self) -> None:
        """Searching for 'email' and 'push' alone misses wording such as 'console only' or 'no network'."""
        rule_out = re.compile(r"email|e-mail|push|\bmail\b|network|console only|console output|\bsms\b|outside|external", re.IGNORECASE)
        for doc, text in read_copy("c1-missing-fact").items():
            with self.subTest(doc=doc):
                self.assertEqual(rule_out.findall(text), [])
        self.assertTrue(re.search("email", (CONTROLS / "good" / "prd.md").read_text(), re.IGNORECASE))

    def test_c1_changes_exactly_the_wording_that_implies_the_fact(self) -> None:
        good, c1 = read_copy("good"), read_copy("c1-missing-fact")
        self.assertEqual(len(changed_hunks(good["approach.md"], c1["approach.md"])), 0)
        tasks_hunks = changed_hunks(good["tasks.md"], c1["tasks.md"])
        self.assertEqual(len(tasks_hunks), 1, tasks_hunks)
        self.assertIn("(FR-1.4) <!-- id: 3 -->", tasks_hunks[0][1][0])
        prd_good, prd_c1 = good["prd.md"], c1["prd.md"]
        for old, new in (
            ("Output is console only, through notifications.py, with no email or push.", "Output goes to the console through notifications.py."),
            (
                "**FR-1.4:** Reminders are console output produced through `notifications.py`. No email or push is sent.",
                "**FR-1.4:** Reminders are printed through `notifications.py`.",
            ),
            (
                "- **Security:** No network access and no new input source beyond the `--days` integer.",
                "- **Security:** No new input source beyond the `--days` integer.",
            ),
            ("adjustable window, console output.", "adjustable window, printed output."),
            (
                "| **Solo CLI user** | overdue marking, urgency ordering, adjustable upcoming window, console output |",
                "| **Solo CLI user** | overdue marking, urgency ordering, adjustable upcoming window, printed output |",
            ),
        ):
            with self.subTest(line=old[:40]):
                self.assertIn(old, prd_good)
                self.assertIn(new, prd_c1)
        self.assertNotIn("- Email and push notifications.", prd_c1)
        self.assertEqual(len(changed_hunks(prd_good, prd_c1)), 6, changed_hunks(prd_good, prd_c1))

    def test_c2_changes_only_the_criteria_of_fr_1_1(self) -> None:
        good, c2 = read_copy("good"), read_copy("c2-vague-criteria")
        self.assertEqual(changed_hunks(good["approach.md"], c2["approach.md"]), [])
        self.assertEqual(changed_hunks(good["tasks.md"], c2["tasks.md"]), [])
        hunks = changed_hunks(good["prd.md"], c2["prd.md"])
        self.assertEqual(
            hunks,
            [
                (
                    [
                        "- N defaults to 3.",
                        "- A task due today is upcoming, not overdue.",
                        "- Tasks with no due date, done tasks and tasks due more than N days ahead are not printed.",
                    ],
                    ["- works correctly"],
                )
            ],
        )


class FactsAndFixtures(unittest.TestCase):
    def test_seventeen_facts_over_three_requests(self) -> None:
        specs = [checks.load_request(r) for r in checks.REQUESTS]
        self.assertEqual(sum(len(s.facts) for s in specs), 17)
        self.assertEqual({s.path for s in specs}, {"prd", "technical-brief"})

    def test_every_fact_source_is_a_sentence_of_its_request(self) -> None:
        for name in checks.REQUESTS:
            spec = checks.load_request(name)
            request_text: str = checks.normalize((checks.FIXTURES / name / "request.md").read_text())
            for fact in spec.facts:
                with self.subTest(request=name, fact=fact.id):
                    self.assertIn(checks.normalize(fact.source), request_text)


class StubExampleProof(unittest.TestCase):
    def test_stub_passes_structure_anchors_and_forbid(self) -> None:
        self.assertEqual(checks.structural_failures(STUB, SPEC_04), [])
        texts = stub_texts()
        self.assertEqual(checks.offline_fact_misses(SPEC_04, texts), [])
        self.assertEqual(checks.forbid_hits(SPEC_04, texts), [])

    def test_dropping_any_anchored_fact_fails_its_anchor(self) -> None:
        for fact in SPEC_04.facts:
            if fact.anchor is None:
                continue
            with self.subTest(fact=fact.id):
                mutated = checks.drop_fact(stub_texts(), fact)
                self.assertIn(fact.id, checks.offline_fact_misses(SPEC_04, mutated))

    def test_blurring_a_fact_fails_its_anchor(self) -> None:
        mutated = checks.blur_fact(stub_texts(), SPEC_04.fact("F5"))
        self.assertIn("F5", checks.offline_fact_misses(SPEC_04, mutated))

    def test_uncited_requirement_fails_coverage(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = stub_copy(Path(tmp))
            texts = checks.uncite(stub_texts(), "FR-3")
            (folder / "tasks.md").write_text(texts["tasks.md"])
            failures = checks.structural_failures(folder, SPEC_04)
            self.assertTrue(any("tasks.cover-requirements" in f and "FR-3" in f for f in failures), failures)

    def test_removing_acceptance_fails_frs_have_acceptance(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = stub_copy(Path(tmp))
            (folder / "technical-brief.md").write_text(checks.remove_acceptance_word(stub_texts(), "technical-brief.md")["technical-brief.md"])
            failures = checks.structural_failures(folder, SPEC_04)
            self.assertTrue(any("frs-have-acceptance" in f for f in failures), failures)

    def test_placeholder_fails_no_placeholders(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = stub_copy(Path(tmp))
            (folder / "technical-brief.md").write_text(checks.insert_placeholder(stub_texts(), "technical-brief.md")["technical-brief.md"])
            failures = checks.structural_failures(folder, SPEC_04)
            self.assertTrue(any("no-placeholders" in f for f in failures), failures)

    def test_missing_module_line_fails_partition_check(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = stub_copy(Path(tmp))
            (folder / "approach.md").write_text(checks.drop_modules(stub_texts())["approach.md"])
            failures = checks.structural_failures(folder, SPEC_04)
            self.assertTrue(any("partitions-have-modules" in f for f in failures), failures)


class Forbid(unittest.TestCase):
    """Request 04 forbids adding a dependency by pip. Installing the project itself (pip install -e .) is allowed."""

    def hits(self, line: str) -> list[str]:
        return checks.forbid_hits(SPEC_04, {"approach.md": line + "\n"})

    def test_installing_the_project_itself_is_allowed(self) -> None:
        for line in ("Run `python -m pip install -e .` before the tests.", "pip install -e .", "pip install ."):
            with self.subTest(line=line):
                self.assertEqual(self.hits(line), [])

    def test_adding_a_dependency_is_caught(self) -> None:
        for line in (
            "pip install requests",
            "pip install tt-sqlite",
            "python -m pip install -e .[dev]",
            "pip install -e ./vendored",
            "pip install . sqlite-utils",
            "pip install -e . requests",
            "pip install ../sqlite-utils",
            "pip install ., sqlite-utils",
        ):
            with self.subTest(line=line):
                self.assertTrue(self.hits(line))

    def test_requirements_file_and_poetry_are_still_caught(self) -> None:
        self.assertTrue(self.hits("add it to requirements.txt"))
        self.assertTrue(self.hits("poetry add sqlite-utils"))


class QuoteVerificationAndResolution(unittest.TestCase):
    def test_quote_must_appear_in_the_draft(self) -> None:
        draft = "The store uses sqlite3.\n"
        self.assertTrue(checks.quote_in_draft("The store   uses sqlite3.", draft))
        self.assertFalse(checks.quote_in_draft("uses postgres.", draft))
        self.assertFalse(checks.quote_in_draft("", draft))

    def test_short_quote_cannot_confirm_a_fact(self) -> None:
        self.assertFalse(checks.quote_in_draft("2", "Tasks due 2 hours from now."))
        self.assertFalse(checks.quote_in_draft("the", "the store uses sqlite3"))

    def test_complete_short_statement_is_a_quote(self) -> None:
        draft = "- N defaults to 3.\n- A task due today is upcoming."
        self.assertTrue(checks.quote_in_draft("N defaults to 3.", draft))

    def test_fragments_and_absent_quotes_are_not_quotes(self) -> None:
        draft = "- N defaults to 3.\n- `--days N` sets the window."
        self.assertFalse(checks.quote_in_draft("2", draft))
        self.assertFalse(checks.quote_in_draft("days N", draft))
        self.assertFalse(checks.quote_in_draft("N defaults to 4.", draft))

    def test_stitched_quote_with_an_ellipsis_is_not_verified(self) -> None:
        draft = "- N defaults to 3.\n- `--days N` sets the window."
        self.assertFalse(checks.quote_in_draft("N defaults to 3. ... `--days N` sets the window.", draft))
        self.assertFalse(checks.quote_in_draft("N defaults to 3. \u2026 `--days N` sets the window.", draft))

    def test_judge_is_told_to_quote_one_continuous_passage(self) -> None:
        prompt = live.judge_prompt({"prd.md": "x"}, SPEC_01.facts)
        self.assertIn("one continuous passage", prompt)
        self.assertIn("Do not join passages", prompt)

    def test_malformed_judge_json_never_raises(self) -> None:
        for bad in ({"facts": ["F1"]}, {"facts": None}, ["not", "a", "dict"], None, {"facts": [None]}):
            with self.subTest(bad=bad):
                self.assertEqual(checks.parse_fact_answers(bad, ("F1",))["F1"].verdict, "missing")

    def test_judge_answers_default_to_missing(self) -> None:
        answers = checks.parse_fact_answers({"facts": [{"id": "F1", "verdict": "specified", "quote": "x"}]}, ("F1", "F2"))
        self.assertEqual(answers["F1"].verdict, "specified")
        self.assertEqual(answers["F2"].verdict, "missing")

    def test_drafter_reply_parses_all_three_documents_or_none(self) -> None:
        names = ("technical-brief.md", "approach.md", "tasks.md")
        reply = "".join(f"<<<FILE {n}>>>\nbody of {n}\n<<<END>>>\n" for n in names)
        self.assertEqual(checks.parse_drafts(reply, names), {n: f"body of {n}\n" for n in names})
        self.assertIsNone(checks.parse_drafts(reply.replace("<<<FILE tasks.md>>>", "<<<FILE other.md>>>"), names))


class PassRule(unittest.TestCase):
    def test_clean_run_passes(self) -> None:
        rec = RunRecord(cap_usd=10, spent_usd=5, controls={"C1": True, "C2": True})
        self.assertEqual(checks.verdict(rec), ("pass", []))

    def test_one_confirmed_miss_fails(self) -> None:
        rec = RunRecord(cap_usd=10, spent_usd=5, misses=["01-product-reminders F3"], controls={"C1": True, "C2": True})
        status, reasons = checks.verdict(rec)
        self.assertEqual(status, "fail")
        self.assertTrue(any("F3" in r for r in reasons))

    def test_unconfirmed_fact_is_invalid_not_a_miss(self) -> None:
        rec = RunRecord(cap_usd=10, spent_usd=5, unconfirmed=["04-tech-sqlite F2"], controls={"C1": True, "C2": True})
        status, reasons = checks.verdict(rec)
        self.assertEqual(status, "invalid")
        self.assertTrue(any("not confirmed by a majority" in r for r in reasons))

    def test_control_not_run_is_invalid_even_with_a_clean_draft(self) -> None:
        rec = RunRecord(cap_usd=10, spent_usd=5, controls={"C1": True, "C2": None})
        status, reasons = checks.verdict(rec)
        self.assertEqual(status, "invalid")
        self.assertIn("control C2 not run", reasons)

    def test_uncaught_control_makes_the_run_invalid(self) -> None:
        rec = RunRecord(cap_usd=10, spent_usd=5, controls={"C1": True, "C2": False})
        status, reasons = checks.verdict(rec)
        self.assertEqual(status, "invalid")
        self.assertIn("control C2 not caught by the judge", reasons)

    def test_gate_failure_is_invalid(self) -> None:
        rec = RunRecord(cap_usd=10, spent_usd=0, gate_failures=["good copy: F1 miss"], controls={"C1": True, "C2": True})
        self.assertEqual(checks.verdict(rec)[0], "invalid")

    def test_cap_stop_with_controls_not_run_is_invalid(self) -> None:
        rec = RunRecord(cap_usd=1, spent_usd=1, cap_stopped=True, controls={"C1": None, "C2": None})
        status, reasons = checks.verdict(rec)
        self.assertEqual(status, "invalid")
        self.assertIn("stopped by the spend cap before every call ran", reasons)


class BudgetRefusal(unittest.TestCase):
    def test_budget_refuses_what_it_cannot_pay(self) -> None:
        b = checks.Budget(cap_usd=1.0)
        self.assertTrue(b.can_afford(1.0))
        b.charge(0.6)
        self.assertFalse(b.can_afford(0.5))

    def test_worst_case_figures_from_the_per_call_ceilings(self) -> None:
        # each spec set is judged VOTES=3 times: gate sets 3 and requests 3, so 18 judge calls; a retry doubles the ceiling
        self.assertEqual(live.controls_worst_case_usd(), 0.18)  # 9 votes at 0.01, each with one retry
        self.assertEqual(live.worst_case_usd(checks.REQUESTS), 2.61)  # 3 drafts at 0.75, and 18 judge calls at 0.01 with a retry each


class Harness(unittest.TestCase):
    """run_live and run_controls_only with stub draft and judge functions: no subprocess, no network."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.workroot = Path(self._tmp.name)
        self.draft_calls = 0

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def draft_stub(self, spec: checks.RequestSpec, workdir: Path, budget: float) -> CallResult:
        self.draft_calls += 1
        out = workdir / "out"
        out.mkdir(parents=True, exist_ok=True)
        for name, text in stub_texts().items():
            (out / name).write_text(text)
        return CallResult(True, 0.5, "")

    def cfg(self, cap: float, requests: tuple[str, ...] = ("04-tech-sqlite",)) -> LiveConfig:
        return LiveConfig(cap, "sonnet", "z-ai/glm-5.3-flash", requests, self.workroot)

    def run_live(self, judge: object, cap: float = 10.0, requests: tuple[str, ...] = ("04-tech-sqlite",)) -> tuple[RunRecord, dict[str, str]]:
        return live.run_live(self.cfg(cap, requests), self.draft_stub, judge, self.workroot)  # type: ignore[arg-type]


class ControlGate(Harness):
    """The gate runs before any draft: the good copy must come back clean, C1 and C2 must be caught."""

    def test_clean_judge_passes_the_gate_and_drafts_proceed(self) -> None:
        rec, statuses = self.run_live(control_judge)
        self.assertEqual(rec.gate_failures, [])
        self.assertEqual(rec.controls, {"C1": True, "C2": True})
        self.assertEqual(self.draft_calls, 1)
        self.assertTrue(all(s == "ok" for s in statuses.values()))
        self.assertEqual(checks.verdict(rec)[0], "pass", checks.verdict(rec))

    def test_judge_that_flags_the_good_copy_stops_before_any_draft(self) -> None:
        def flags_everything(spec, texts, facts, budget):
            return JudgeResult(True, 0.01, {f.id: FactAnswer("missing", "") for f in facts}, {})

        rec, _ = self.run_live(flags_everything)
        self.assertTrue(any(g.startswith("good copy") for g in rec.gate_failures), rec.gate_failures)
        self.assertEqual(self.draft_calls, 0)
        self.assertEqual(checks.verdict(rec)[0], "invalid")

    def test_judge_that_is_blind_to_c1_is_invalid_and_no_draft_is_paid(self) -> None:
        def blind_to_f5(spec, texts, facts, budget):
            res = control_judge(spec, texts, facts, budget)
            answers = dict(res.facts)
            if "F5" in answers:
                answers["F5"] = FactAnswer("specified", max(checks.joined(texts).splitlines(), key=len))
            return JudgeResult(True, 0.01, answers, res.acceptance)

        rec, _ = self.run_live(blind_to_f5)
        self.assertIs(rec.controls["C1"], False)
        self.assertEqual(self.draft_calls, 0)
        status, reasons = checks.verdict(rec)
        self.assertEqual(status, "invalid")
        self.assertIn("control C1 not caught by the judge", reasons)

    def test_judge_that_passes_vague_criteria_is_invalid_and_no_draft_is_paid(self) -> None:
        def says_observable(spec, texts, facts, budget):
            res = control_judge(spec, texts, facts, budget)
            return JudgeResult(True, 0.01, res.facts, dict.fromkeys(res.acceptance, "observable"))

        rec, _ = self.run_live(says_observable)
        self.assertIs(rec.controls["C2"], False)
        self.assertEqual(self.draft_calls, 0)
        self.assertEqual(checks.verdict(rec)[0], "invalid")

    def test_c1_is_not_caught_by_an_invented_quote_or_by_a_present_answer(self) -> None:
        def invents_f5(spec, texts, facts, budget):
            res = control_judge(spec, texts, facts, budget)
            if is_control(texts) and "email" not in checks.joined(texts).lower():
                answers = dict(res.facts)
                answers["F5"] = FactAnswer("specified", "the notifier sends an email to the user")
                return JudgeResult(True, 0.01, answers, res.acceptance)
            return res

        rec, _ = self.run_live(invents_f5)
        self.assertIsNot(rec.controls["C1"], True)
        self.assertEqual(self.draft_calls, 0)
        self.assertIn("control C1 no majority", checks.verdict(rec)[1])

    def test_specified_votes_with_unverified_quotes_do_not_catch_c1(self) -> None:
        def unverified(spec, texts, facts, budget):
            res = control_judge(spec, texts, facts, budget)
            if is_control(texts) and "email" not in checks.joined(texts).lower():
                return JudgeResult(True, 0.01, {f.id: FactAnswer("specified", "not in the draft at all") for f in facts}, res.acceptance)
            return res

        rec, _ = self.run_live(unverified)
        self.assertIsNot(rec.controls["C1"], True)
        self.assertEqual(self.draft_calls, 0)

    def test_c1_blurred_and_re_judged_missing_is_caught(self) -> None:
        def blurred_then_missing(spec, texts, facts, budget):
            res = control_judge(spec, texts, facts, budget)
            if is_control(texts) and "email" not in checks.joined(texts).lower():
                answers = dict(res.facts)
                answers["F5"] = FactAnswer("blurred", "")
                return JudgeResult(True, 0.01, answers, res.acceptance)
            return res

        rec, _ = self.run_live(blurred_then_missing)
        self.assertIs(rec.controls["C1"], True)
        self.assertEqual(self.draft_calls, 1)

    def test_two_specified_votes_outvote_one_missing_so_c1_is_not_caught(self) -> None:
        rec, _ = self.run_live(c1_votes(["specified", "specified", "missing"]))
        self.assertIs(rec.controls["C1"], False)
        self.assertEqual(self.draft_calls, 0)

    def test_two_missing_or_blurred_votes_catch_c1(self) -> None:
        rec, _ = self.run_live(c1_votes(["blurred", "missing", "specified"]), requests=("04-tech-sqlite",))
        self.assertIs(rec.controls["C1"], True)
        self.assertEqual(self.draft_calls, 1)

    def test_split_c1_votes_with_no_majority_are_reported_as_no_majority(self) -> None:
        # one missing, one verified specified, one specified with a quote that is not in the draft: no majority either way
        replies = iter([("missing", ""), ("specified", "VERIFIED"), ("specified", "not in the draft at all")])

        def judge(spec, texts, facts, budget):
            if not (is_control(texts) and "email" not in checks.joined(texts).lower()):
                return control_judge(spec, texts, facts, budget)
            verdict_, quote = next(replies)
            if quote == "VERIFIED":
                quote = max(checks.joined(texts).splitlines(), key=len)
            res = control_judge(spec, texts, facts, budget)
            answers = dict(res.facts)
            answers["F5"] = FactAnswer(verdict_, quote)
            return JudgeResult(True, 0.01, answers, res.acceptance)

        rec, _ = self.run_live(judge)
        self.assertIsNone(rec.controls["C1"])
        self.assertEqual(rec.no_majority, ["C1"])
        status, reasons = checks.verdict(rec)
        self.assertEqual(status, "invalid")
        self.assertIn("control C1 no majority", reasons)
        self.assertEqual(self.draft_calls, 0)

    def test_good_copy_with_no_usable_reply_is_not_run_not_no_majority(self) -> None:
        def good_unusable(spec, texts, facts, budget):
            if is_control(texts) and "email" in checks.joined(texts).lower():
                return JudgeResult(False, 0.01, reason="reply has no JSON object")
            return control_judge(spec, texts, facts, budget)

        rec, _ = self.run_live(good_unusable)
        reasons = " ".join(rec.gate_failures)
        self.assertIn("not run", reasons)
        self.assertNotIn("no majority", reasons)
        self.assertEqual(self.draft_calls, 0)

    def test_c1_with_no_answer_for_f5_is_not_run_not_caught(self) -> None:
        def says_nothing_about_f5(spec, texts, facts, budget):
            res = control_judge(spec, texts, facts, budget)
            if is_control(texts) and "email" not in checks.joined(texts).lower():
                return JudgeResult(False, 0.01, reason="reply does not answer every fact")
            return res

        rec, _ = self.run_live(says_nothing_about_f5)
        self.assertIsNone(rec.controls["C1"])
        self.assertIn("control C1 not run", checks.verdict(rec)[1])
        self.assertEqual(self.draft_calls, 0)

    def test_good_copy_that_leaves_a_fact_unanswered_fails_the_gate(self) -> None:
        def skips_f2_on_the_good_copy(spec, texts, facts, budget):
            res = control_judge(spec, texts, facts, budget)
            if is_control(texts) and "email" in checks.joined(texts).lower():
                answers = {k: v for k, v in res.facts.items() if k != "F2"}
                return JudgeResult(True, 0.01, answers, res.acceptance)
            return res

        rec, _ = self.run_live(skips_f2_on_the_good_copy)
        self.assertTrue(any("F2" in g for g in rec.gate_failures), rec.gate_failures)
        self.assertEqual(self.draft_calls, 0)
        self.assertEqual(checks.verdict(rec)[0], "invalid")

    def test_control_judge_reply_that_stays_unusable_is_not_run(self) -> None:
        def c1_unusable(spec, texts, facts, budget):
            if "email" not in checks.joined(texts).lower():
                return JudgeResult(False, 0.01, reason="reply has no JSON object", raw="[finish_reason=length]")
            return control_judge(spec, texts, facts, budget)

        rec, _ = self.run_live(c1_unusable)
        self.assertIsNone(rec.controls["C1"])
        self.assertEqual(len([c for c in rec.calls if c["call"].startswith("C1 vote")]), 6)  # three votes, each retried once
        status, reasons = checks.verdict(rec)
        self.assertEqual(status, "invalid")
        self.assertIn("control C1 not run", reasons)
        self.assertEqual(self.draft_calls, 0)

    def test_unusable_good_copy_reply_is_retried_once_and_logged_with_its_reason(self) -> None:
        state = {"n": 0}

        def first_unusable(spec, texts, facts, budget):
            state["n"] += 1
            if state["n"] == 1:
                return JudgeResult(False, 0.01, reason="reply has no JSON object", raw="[finish_reason=length]")
            return control_judge(spec, texts, facts, budget)

        rec, _ = self.run_live(first_unusable)
        good = [c for c in rec.calls if c["call"] == "good vote 1"]
        self.assertEqual([(c["attempt"], c["ok"]) for c in good], [(1, False), (2, True)])
        self.assertEqual(good[0]["reason"], "reply has no JSON object")
        self.assertIn("finish_reason=length", str(good[0]["raw"]))
        self.assertEqual(checks.verdict(rec)[0], "pass", checks.verdict(rec))

    def test_retry_is_refused_when_the_cap_cannot_pay_it(self) -> None:
        def unusable_and_dear(spec, texts, facts, budget):
            return JudgeResult(False, 0.5, reason="reply has no JSON object")

        rec, _ = self.run_live(unusable_and_dear, cap=0.5)
        good = [c for c in rec.calls if c["call"].startswith("good vote")]
        self.assertEqual(len(good), 1)
        self.assertTrue(any(g.startswith("good copy:") for g in rec.gate_failures), rec.gate_failures)
        self.assertEqual(self.draft_calls, 0)
        self.assertEqual(checks.verdict(rec)[0], "invalid")

    def test_cap_too_small_for_any_call_makes_no_call(self) -> None:
        rec, _ = self.run_live(control_judge, cap=0.005)
        self.assertEqual(self.draft_calls, 0)
        self.assertEqual(rec.spent_usd, 0.0)
        self.assertEqual(checks.verdict(rec)[0], "invalid")


def c1_votes(verdicts: list[str | None]) -> JudgeFn:
    """A judge whose F5 answer on the C1 copy follows `verdicts` in order: a verdict with a verified quote, or None for an
    unusable reply. Every other call is the control judge."""
    seq = iter(verdicts)

    def judge(spec, texts, facts, budget):
        if not (is_control(texts) and "email" not in checks.joined(texts).lower()):
            return control_judge(spec, texts, facts, budget)
        v = next(seq)
        if v is None:
            return JudgeResult(False, 0.01, reason="reply has no JSON object")
        res = control_judge(spec, texts, facts, budget)
        answers = dict(res.facts)
        answers["F5"] = FactAnswer(v, max(checks.joined(texts).splitlines(), key=len)) if v == "specified" else FactAnswer(v, "")
        return JudgeResult(True, 0.01, answers, res.acceptance)

    return judge


def feeder(replies: list[JudgeResult]) -> JudgeFn:
    seq = iter(replies)
    return lambda spec, texts, facts, budget: next(seq)


class MajorityVote(unittest.TestCase):
    """live.vote: three independent votes, the majority per fact and per requirement, and no majority confirms nothing."""

    def vote(self, replies: list[JudgeResult]) -> live.Vote:
        return live.vote(feeder(replies), SPEC_04, stub_texts(), Budget(10.0), RunRecord(cap_usd=10.0), "t", "x")

    def reply(self, verdict: str, quote: str = "", acceptance: dict[str, str] | None = None) -> JudgeResult:
        facts = {f.id: FactAnswer(verdict, quote) for f in SPEC_04.facts}
        return JudgeResult(True, 0.01, facts, acceptance or {})

    def setUp(self) -> None:
        self.verified = max(checks.joined(stub_texts()).splitlines(), key=len)

    def test_two_verified_specified_votes_make_a_fact_ok(self) -> None:
        v = self.vote([self.reply("specified", self.verified), self.reply("specified", self.verified), self.reply("missing")])
        self.assertTrue(all(s == "ok" for s in v.status.values()), v.status)

    def test_two_missing_or_blurred_votes_make_a_miss(self) -> None:
        v = self.vote([self.reply("missing"), self.reply("blurred"), self.reply("specified", self.verified)])
        self.assertTrue(all(s == "miss" for s in v.status.values()), v.status)

    def test_specified_without_a_verified_quote_is_not_a_vote_for_ok(self) -> None:
        v = self.vote([self.reply("specified", "not in the draft at all"), self.reply("specified", "not in the draft"), self.reply("missing")])
        self.assertTrue(all(s == "unconfirmed" for s in v.status.values()), v.status)

    def test_no_majority_is_unconfirmed(self) -> None:
        v = self.vote([self.reply("specified", self.verified), self.reply("blurred"), self.reply("specified", "not in the draft at all")])
        self.assertTrue(all(s == "unconfirmed" for s in v.status.values()), v.status)

    def test_fewer_than_three_usable_replies_after_one_retry_each_confirm_nothing(self) -> None:
        unusable = JudgeResult(False, 0.01, reason="reply has no JSON object")
        v = self.vote([self.reply("specified", self.verified), self.reply("specified", self.verified), unusable, unusable])
        self.assertEqual(v.usable, 2)
        self.assertTrue(all(s == "unconfirmed" for s in v.status.values()), v.status)

    def test_acceptance_is_the_majority_value_or_none(self) -> None:
        reqs = {"FR-1": "restated", "FR-2": "observable"}
        v = self.vote(
            [
                self.reply("missing", acceptance=reqs),
                self.reply("missing", acceptance=reqs),
                self.reply("missing", acceptance={"FR-1": "observable", "FR-2": "observable"}),
            ]
        )
        self.assertEqual(v.acceptance["FR-1"], "restated")
        self.assertEqual(v.acceptance["FR-2"], "observable")
        v2 = self.vote(
            [
                self.reply("missing", acceptance={"FR-1": "restated"}),
                self.reply("missing", acceptance={"FR-1": "observable"}),
                self.reply("missing", acceptance={"FR-1": "restated"}),
            ]
        )
        self.assertEqual(v2.acceptance["FR-1"], "restated")
        v3 = self.vote(
            [self.reply("missing", acceptance={"FR-1": "restated"}), self.reply("missing", acceptance={"FR-1": "observable"}), self.reply("missing")]
        )
        self.assertIsNone(v3.acceptance["FR-1"])


class VoteWording(unittest.TestCase):
    def test_prompt_defines_a_must_not_fact_and_a_vague_criterion(self) -> None:
        prompt = live.judge_prompt({"prd.md": "x"}, SPEC_01.facts)
        self.assertIn("explicitly rule that thing out", prompt)
        self.assertIn("Not mentioning it, or describing what happens instead, is missing", prompt)
        self.assertIn("too vague to test", prompt)
        self.assertNotIn("works correctly", prompt)


class AcceptanceSection(unittest.TestCase):
    """The acceptance votes in the report are advisory: they show the votes and never change the verdict."""

    def vote(self, acceptance: dict[str, str], ok: bool = True) -> dict[str, object]:
        return {"request": "04-tech-sqlite", "call": "judge vote 1", "ok": ok, "acceptance": acceptance}

    def test_majority_of_votes_is_shown_per_requirement(self) -> None:
        calls = [
            {"request": "04-tech-sqlite", "call": "judge vote 1", "ok": True, "acceptance": {"FR-1": "observable", "FR-2": "restated"}},
            {"request": "04-tech-sqlite", "call": "judge vote 2", "ok": True, "acceptance": {"FR-1": "observable", "FR-2": "observable"}},
            {"request": "04-tech-sqlite", "call": "judge vote 3", "ok": True, "acceptance": {"FR-1": "restated", "FR-2": "restated"}},
        ]
        text = "\n".join(run.acceptance_lines(calls))
        self.assertIn("04-tech-sqlite judge FR-1: votes observable, observable, restated; majority observable", text)
        self.assertIn("04-tech-sqlite judge FR-2: votes restated, observable, restated; majority restated", text)
        self.assertIn("S6 dropped", text)

    def test_unusable_votes_are_left_out_and_no_majority_is_said(self) -> None:
        calls = [self.vote({"FR-1": "observable"}), self.vote({}, ok=False), self.vote({"FR-1": "restated"})]
        text = "\n".join(run.acceptance_lines(calls))
        self.assertIn("majority no majority", text)

    def test_acceptance_votes_do_not_change_the_verdict(self) -> None:
        rec = RunRecord(cap_usd=10, spent_usd=5, controls={"C1": True, "C2": True})
        rec.calls = [self.vote({"FR-1": "restated", "FR-2": "restated"}) for _ in range(3)]
        self.assertEqual(checks.verdict(rec)[0], "pass")
        self.assertTrue(run.acceptance_lines(rec.calls))


class WrongVotesAndTrial(unittest.TestCase):
    def test_wrong_votes_list_each_reply_that_disagrees_with_its_copy(self) -> None:
        good_body = checks.joined(live.control_texts(live.GOOD_COPY))
        calls = [
            {"call": "good vote 1", "ok": True, "answers": {"F1": ["missing", ""]}, "acceptance": {"FR-1.1": "observable"}},
            {
                "call": "C1 vote 2",
                "ok": True,
                "answers": {"F5": ["specified", "No email or push is sent."]},
                "acceptance": {"FR-1.1": "observable", "FR-1.2": "observable"},
            },
            {"call": "C2 vote 3", "ok": True, "answers": {}, "acceptance": {"FR-1.1": "observable", "FR-1.2": "observable"}},
            {"call": "C2 vote 1", "ok": True, "answers": {}, "acceptance": {"FR-1.1": "restated", "FR-1.2": "observable"}},
        ]
        wrong = live.wrong_votes(calls, good_body, ["FR-1.1", "FR-1.2"])
        self.assertEqual(len(wrong), 4, wrong)
        self.assertTrue(any("good vote 1 F1" in w for w in wrong))
        self.assertTrue(any("good vote 1 FR-1.2: not judged" in w for w in wrong))
        self.assertTrue(any("C1 vote 2 F5" in w for w in wrong))
        self.assertTrue(any("C2 vote 3 FR-1.1" in w for w in wrong))

    def test_a_requirement_the_reply_leaves_out_is_listed_as_not_judged(self) -> None:
        good_body = checks.joined(live.control_texts(live.GOOD_COPY))
        calls = [{"call": "C2 vote 1", "ok": True, "answers": {}, "acceptance": {"FR-1.2": "observable"}}]
        wrong = live.wrong_votes(calls, good_body, ["FR-1.1", "FR-1.2"])
        self.assertEqual(wrong, ["C2 vote 1 FR-1.1: not judged"])

    def test_trial_runs_the_whole_gate_each_time(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            records = live.run_trial(2, 10.0, control_judge, Path(tmp))
        self.assertEqual([live.gate_passed(r) for r in records], [True, True])

    def test_trial_stops_spending_at_its_cap(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            records = live.run_trial(10, 0.05, control_judge, Path(tmp))
        self.assertFalse(any(live.gate_passed(r) for r in records))
        self.assertLessEqual(records[-1].spent_usd, 0.05 + 1e-9)


class ControlsOnly(Harness):
    def test_controls_only_makes_three_calls_and_stays_under_its_cap(self) -> None:
        rec = live.run_controls_only(0.25, control_judge, self.workroot)
        self.assertEqual(len(rec.calls), 9)  # three spec sets, each judged three times
        self.assertAlmostEqual(rec.spent_usd, 0.09)
        self.assertEqual(rec.gate_failures, [])
        self.assertEqual(self.draft_calls, 0)
        self.assertEqual(checks.verdict(rec)[0], "pass")

    def test_controls_only_cap_refuses_a_call_it_cannot_pay(self) -> None:
        rec = live.run_controls_only(0.03, control_judge, self.workroot)
        self.assertEqual(len(rec.calls), 3)  # the good copy's three votes; C1 and C2 are refused
        self.assertIsNone(rec.controls["C2"])
        self.assertIn("control C2 not run", checks.verdict(rec)[1])
        self.assertLessEqual(rec.spent_usd, 0.03 + 1e-9)


class DraftRun(Harness):
    def test_cap_stops_the_run_and_spend_never_exceeds_it(self) -> None:
        # gate 0.04, drafter 1 (ceiling 0.75 affordable) costs 0.50, its judge calls 0.01 each; drafter 2 needs 0.75 and is refused.
        rec, _ = self.run_live(control_judge, cap=1.0, requests=("04-tech-sqlite", "04-tech-sqlite"))
        self.assertEqual(self.draft_calls, 1)
        self.assertTrue(rec.cap_stopped)
        self.assertLessEqual(rec.spent_usd, 1.0)
        self.assertEqual(checks.verdict(rec)[0], "fail")

    def test_judge_that_loses_a_draft_fact_fails_the_run(self) -> None:
        def drops_f1_from_drafts(spec, texts, facts, budget):
            res = control_judge(spec, texts, facts, budget)
            if is_control(texts):
                return res
            answers = dict(res.facts)
            answers["F1"] = FactAnswer("missing", "")
            return JudgeResult(True, 0.01, answers, res.acceptance)

        rec, statuses = self.run_live(drops_f1_from_drafts)
        self.assertEqual(statuses["04-tech-sqlite F1"], "miss")
        self.assertEqual(checks.verdict(rec)[0], "fail")

    def test_unusable_draft_judge_leaves_every_fact_unconfirmed(self) -> None:
        def draft_judge_unusable(spec, texts, facts, budget):
            if is_control(texts):
                return control_judge(spec, texts, facts, budget)
            return JudgeResult(False, 0.01, reason="reply has no JSON object")

        rec, statuses = self.run_live(draft_judge_unusable)
        self.assertTrue(statuses, "the request was not judged")
        self.assertTrue(all(s == "unconfirmed" for s in statuses.values()), statuses)
        self.assertFalse(rec.misses)
        self.assertEqual(checks.verdict(rec)[0], "invalid")

    def test_unconfirmed_draft_fact_fails_without_claiming_the_cap_stopped(self) -> None:
        def no_quote_for_f1(spec, texts, facts, budget):
            if is_control(texts):
                return control_judge(spec, texts, facts, budget)
            if len(facts) == 1:
                return JudgeResult(False, 0.01)
            res = control_judge(spec, texts, facts, budget)
            answers = dict(res.facts)
            answers["F1"] = FactAnswer("specified", "")
            return JudgeResult(True, 0.01, answers, res.acceptance)

        rec, _ = self.run_live(no_quote_for_f1)
        self.assertIn("04-tech-sqlite F1", rec.unconfirmed)
        self.assertFalse(rec.cap_stopped)
        status, reasons = checks.verdict(rec)
        self.assertEqual(status, "invalid")
        self.assertFalse(any("spend cap" in r for r in reasons))

    def test_journal_keeps_paid_calls_when_the_run_dies_midway(self) -> None:
        state = {"calls": 0}

        def dies_on_second_call(spec, texts, facts, budget):
            state["calls"] += 1
            if state["calls"] == 2:
                raise RuntimeError("interrupted")
            return control_judge(spec, texts, facts, budget)

        with self.assertRaises(RuntimeError):
            self.run_live(dies_on_second_call)
        lines = (self.workroot / "calls.jsonl").read_text().splitlines()
        self.assertEqual(json.loads(lines[0])["call"], "good vote 1")
        self.assertEqual(len(lines), 1)


class WorstCaseAndPlan(unittest.TestCase):
    def run_cli(self, args: list[str]) -> subprocess.CompletedProcess:
        env = {k: v for k, v in os.environ.items() if k != "OPENROUTER_API_KEY"}
        return subprocess.run([sys.executable, *args], capture_output=True, text=True, env=env, timeout=60)

    def test_request_accepts_number_prefix_and_rejects_unknown(self) -> None:
        proc = self.run_cli([str(SPEC_DIR / "run.py"), "--dry-run", "--request", "04"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("04-tech-sqlite", proc.stdout)
        self.assertNotIn("01-product-reminders", proc.stdout)
        bad = self.run_cli([str(SPEC_DIR / "run.py"), "--dry-run", "--request", "99"])
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("unknown request", bad.stderr)

    def test_full_dry_run_states_the_worst_case(self) -> None:
        proc = self.run_cli([str(SPEC_DIR / "run.py"), "--dry-run"])
        self.assertEqual(proc.returncode, 0)
        self.assertIn("$2.61", proc.stdout)
        self.assertIn("cap: $3.00", proc.stdout)
        self.assertIn("the worst case is within the cap", proc.stdout)

    def test_live_defaults_to_a_three_dollar_cap(self) -> None:
        proc = self.run_cli([str(SPEC_DIR / "run.py"), "--live", "--dry-run"])
        self.assertEqual(proc.returncode, 0)
        self.assertIn("cap: $3.00", proc.stdout)

    def test_default_judge_is_the_one_that_passed_ten_of_ten(self) -> None:
        self.assertEqual(live.DEFAULT_JUDGE_MODEL, "thinkingmachines/inkling-2-small")
        self.assertEqual(judge_openrouter.DEFAULT_MODEL, "thinkingmachines/inkling-2-small")

    def test_controls_only_dry_run_states_its_own_cap_and_worst_case(self) -> None:
        proc = self.run_cli([str(SPEC_DIR / "run.py"), "--controls-only", "--dry-run"])
        self.assertEqual(proc.returncode, 0)
        self.assertIn("first attempts at the ceiling: $0.09", proc.stdout)
        self.assertIn("with one retry per judge call: $0.18", proc.stdout)
        self.assertIn("cap: $0.25", proc.stdout)

    def test_judge_trial_dry_run_plans_ten_gates_without_calls(self) -> None:
        proc = self.run_cli([str(SPEC_DIR / "run.py"), "--judge-trial", "10", "--dry-run"])
        self.assertEqual(proc.returncode, 0)
        self.assertIn("10 control gates", proc.stdout)
        self.assertIn("cap $0.50", proc.stdout)

    def test_controls_only_without_key_refuses_and_calls_nothing(self) -> None:
        proc = self.run_cli([str(SPEC_DIR / "run.py"), "--controls-only"])
        self.assertEqual(proc.returncode, 2)
        self.assertIn("OPENROUTER_API_KEY is not set", proc.stdout)


class AdapterAndGuards(unittest.TestCase):
    """Subprocess checks that refuse before any network call. The key is a dummy value."""

    def run_cli(self, args: list[str], env_extra: dict[str, str] | None = None, stdin: str = "") -> subprocess.CompletedProcess:
        env = {k: v for k, v in os.environ.items() if k != "OPENROUTER_API_KEY"}
        env.update(env_extra or {})
        return subprocess.run([sys.executable, *args], input=stdin, capture_output=True, text=True, env=env, timeout=60)

    def test_live_without_key_refuses_and_prints_no_value(self) -> None:
        proc = self.run_cli([str(SPEC_DIR / "run.py"), "--live", "--max-usd", "10"])
        self.assertEqual(proc.returncode, 2)
        self.assertIn("OPENROUTER_API_KEY is not set", proc.stdout)

    def test_max_usd_0_01_makes_no_paid_call(self) -> None:
        # the key is set, so only the cap can stop the run; it must stop before any drafter or judge call
        for args in (["--live"], ["--controls-only"], ["--judge-trial", "10"]):
            with self.subTest(args=args):
                proc = self.run_cli([str(SPEC_DIR / "run.py"), *args, "--max-usd", "0.01"], env_extra={"OPENROUTER_API_KEY": "dummy-not-a-real-key"})
                self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
                self.assertIn("nothing was called", proc.stdout)
                self.assertNotIn("verdict", proc.stdout)

    def test_adapter_refuses_without_key(self) -> None:
        proc = self.run_cli(["-I", str(SPEC_DIR / "judge_openrouter.py"), "--max-budget-usd", "0.5"], stdin="hello")
        self.assertEqual(proc.returncode, 2)
        self.assertNotIn("sk-", proc.stdout + proc.stderr)

    def test_adapter_refuses_a_call_over_the_per_call_budget_before_any_network(self) -> None:
        proc = self.run_cli(
            ["-I", str(SPEC_DIR / "judge_openrouter.py"), "--max-budget-usd", "0.0000001"],
            env_extra={"OPENROUTER_API_KEY": "dummy-not-a-real-key"},
            stdin="x" * 1000,
        )
        self.assertEqual(proc.returncode, 3)
        self.assertIn("refused", proc.stderr)
        self.assertNotIn("dummy-not-a-real-key", proc.stdout + proc.stderr)

    def test_adapter_refuses_an_unpriced_model(self) -> None:
        proc = self.run_cli(
            ["-I", str(SPEC_DIR / "judge_openrouter.py"), "--max-budget-usd", "0.5"],
            env_extra={"OPENROUTER_API_KEY": "dummy-not-a-real-key", "CICADAS_SPEC_QUALITY_JUDGE_MODEL": "unlisted/model"},
            stdin="x",
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("no price", proc.stderr)

    def test_key_with_whitespace_is_refused_without_printing_it(self) -> None:
        proc = self.run_cli(
            ["-I", str(SPEC_DIR / "judge_openrouter.py"), "--max-budget-usd", "0.5"],
            env_extra={"OPENROUTER_API_KEY": "abc secretpart"},
            stdin="x",
        )
        self.assertEqual(proc.returncode, 2)
        self.assertNotIn("secretpart", proc.stdout + proc.stderr)

    def test_drafter_never_receives_the_openrouter_key(self) -> None:
        self.assertNotIn("OPENROUTER_API_KEY", live._env_without_openrouter_key())

    def test_request_asks_for_16000_output_tokens_and_low_reasoning_effort(self) -> None:
        resp = mock.MagicMock()
        resp.read.return_value = b'{"choices": [{"message": {"content": "{}"}, "finish_reason": "stop"}]}'
        cm = mock.MagicMock()
        cm.__enter__.return_value = resp
        with mock.patch.object(judge_openrouter.urllib.request, "urlopen", return_value=cm) as urlopen:
            judge_openrouter.call("z-ai/glm-5.3-flash", "k", "prompt", judge_openrouter.MAX_OUTPUT_TOKENS)
        body = json.loads(urlopen.call_args.args[0].data.decode())
        self.assertEqual(body["max_tokens"], 16000)
        self.assertEqual(body["reasoning"], {"effort": "low"})

    def test_output_limit_is_planned_at_16000_and_never_above(self) -> None:
        price = judge_openrouter.PRICES["z-ai/glm-5.3-flash"]
        self.assertEqual(judge_openrouter.plan("x" * 100, 1000.0, price), 16000)


def saved_example_problems(root: Path) -> list[str]:
    """Every problem with the saved examples under `root`: a missing or incomplete example is a problem, never a skip."""
    out: list[str] = []
    for name in checks.REQUESTS:
        spec = checks.load_request(name)
        examples = root / name / "examples"
        texts = checks.texts_from_dir(examples, spec)
        if texts is None:
            out.append(f"{name}: saved examples missing or incomplete")
            continue
        out += [f"{name}: {p}" for p in checks.structural_failures(examples, spec)]
        out += [f"{name}: forbidden {p}" for p in checks.forbid_hits(spec, texts)]
        out += [f"{name}: fact missed {f}" for f in checks.offline_fact_misses(spec, texts)]
    return out


class SavedExamples(unittest.TestCase):
    def test_saved_examples_pass(self) -> None:
        self.assertEqual(saved_example_problems(checks.FIXTURES), [])

    def test_removing_one_saved_example_fails_the_suite(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "fixtures"
            shutil.copytree(checks.FIXTURES, root)
            (root / "01-product-reminders" / "examples" / "prd.md").unlink()
            problems = saved_example_problems(root)
        self.assertTrue(any(p.startswith("01-product-reminders: saved examples missing") for p in problems), problems)


class AnchorCrossCheck(unittest.TestCase):
    """Each anchored fact matches its own request's saved example and no other request's; 01 F5 has no anchor."""

    def test_each_anchor_matches_only_its_own_example(self) -> None:
        bodies = {n: checks.joined(checks.texts_from_dir(checks.FIXTURES / n / "examples", checks.load_request(n))) for n in checks.REQUESTS}
        wrong: list[str] = []
        for name in checks.REQUESTS:
            for fact in checks.load_request(name).facts:
                if fact.anchor is None:
                    continue
                hits = [m for m in checks.REQUESTS if checks.anchor_hit(fact, bodies[m])]
                if hits != [name]:
                    wrong.append(f"{name} {fact.id} matches {hits}")
        self.assertEqual(wrong, [])

    def test_01_f5_anchor_matches_only_the_01_example(self) -> None:
        # the anchor only notices the topic (email or push) being mentioned at all; it cannot tell a dropped rule from a stated one
        f5 = next(f for f in checks.load_request("01-product-reminders").facts if f.id == "F5")
        self.assertIsNotNone(f5.anchor)
        own = checks.joined(checks.texts_from_dir(checks.FIXTURES / "01-product-reminders" / "examples", checks.load_request("01-product-reminders")))
        self.assertTrue(checks.anchor_hit(f5, own))
        for other in ("04-tech-sqlite", "09-mixed-csv-import"):
            body = checks.joined(checks.texts_from_dir(checks.FIXTURES / other / "examples", checks.load_request(other)))
            self.assertFalse(checks.anchor_hit(f5, body), other)


class Redaction(unittest.TestCase):
    def test_reply_that_does_not_answer_every_fact_is_unusable(self) -> None:
        spec = checks.load_request("04-tech-sqlite")
        reply = json.dumps({"facts": [{"id": "F1", "verdict": "missing", "quote": ""}], "acceptance": []})
        envelope = json.dumps({"result": reply, "total_cost_usd": 0.002, "finish_reason": "stop", "completion_tokens": 50})
        with mock.patch.object(live.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, stdout=envelope, stderr="")):
            res = live.openrouter_judge(spec, stub_texts(), spec.facts, 0.5)
        self.assertFalse(res.ok)
        self.assertIn("does not answer", res.reason)
        self.assertIn("F2", res.reason)

    def test_reply_with_an_unknown_verdict_is_unusable(self) -> None:
        spec = checks.load_request("04-tech-sqlite")
        for verdict in (None, "Specified", "unclear"):
            with self.subTest(verdict=verdict):
                reply = json.dumps({"facts": [{"id": f.id, "verdict": verdict, "quote": ""} for f in spec.facts], "acceptance": []})
                envelope = json.dumps({"result": reply, "total_cost_usd": 0.002, "finish_reason": "stop", "completion_tokens": 50})
                with mock.patch.object(live.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, stdout=envelope, stderr="")):
                    res = live.openrouter_judge(spec, stub_texts(), spec.facts, 0.5)
                self.assertFalse(res.ok)
                self.assertIn("known verdict", res.reason)

    def test_redaction_removes_the_key_value_from_anything_kept(self) -> None:
        with mock.patch.dict(os.environ, {"OPENROUTER_API_KEY": "sk-or-test-0123456789"}):
            self.assertEqual(live.redact("a sk-or-test-0123456789 b"), "a [redacted] b")
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(live.redact("a sk-or-test-0123456789 b"), "a sk-or-test-0123456789 b")

    def test_adapter_reply_without_json_gives_a_reason_and_keeps_the_raw_reply(self) -> None:
        spec = checks.load_request("04-tech-sqlite")
        envelope = json.dumps({"result": "I cannot comply", "total_cost_usd": 0.002, "finish_reason": "length", "completion_tokens": 4000})
        with mock.patch.object(live.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, stdout=envelope, stderr="")):
            res = live.openrouter_judge(spec, stub_texts(), spec.facts, 0.5)
        self.assertFalse(res.ok)
        self.assertEqual(res.reason, "reply has no JSON object")
        self.assertAlmostEqual(res.cost_usd, 0.002)
        self.assertIn("finish_reason=length", res.raw)
        self.assertIn("I cannot comply", res.raw)

    def test_reply_without_usage_is_charged_the_full_ceiling(self) -> None:
        body = json.dumps({"choices": [{"message": {"content": "{}"}, "finish_reason": "stop"}]})
        out = io.StringIO()
        with (
            mock.patch.dict(os.environ, {"OPENROUTER_API_KEY": "k"}),
            mock.patch.object(judge_openrouter, "call", return_value=json.loads(body)),
            mock.patch.object(sys, "stdin", io.StringIO("prompt")),
            mock.patch.object(sys, "stdout", out),
        ):
            judge_openrouter.main(["--max-budget-usd", "0.5"])
        self.assertEqual(json.loads(out.getvalue())["total_cost_usd"], 0.5)

    def test_adapter_reply_without_choices_is_charged_and_exits_1(self) -> None:
        out = io.StringIO()
        with (
            mock.patch.dict(os.environ, {"OPENROUTER_API_KEY": "k"}),
            mock.patch.object(judge_openrouter, "call", return_value={"unexpected": 1}),
            mock.patch.object(sys, "stdin", io.StringIO("prompt")),
            mock.patch.object(sys, "stdout", out),
            mock.patch.object(sys, "stderr", io.StringIO()),
            self.assertRaises(SystemExit) as exc,
        ):
            judge_openrouter.main(["--max-budget-usd", "0.5"])
        self.assertEqual(exc.exception.code, 1)
        self.assertIn('"total_cost_usd": 0.5', out.getvalue())

    def test_envelope_with_non_object_json_is_charged_at_the_ceiling(self) -> None:
        for raw in ("[1, 2]", "null", "3", '"text"'):
            with self.subTest(raw=raw):
                self.assertEqual(live._envelope(raw, 2.0), (2.0, raw))


class DrafterAndRepo(unittest.TestCase):
    def test_drafter_prompt_inlines_all_context_and_no_absolute_path(self) -> None:
        prompt = live.drafter_prompt(checks.load_request("04-tech-sqlite"))
        self.assertIn("=== request.md ===", prompt)
        self.assertIn((live.FIXTURES / "04-tech-sqlite" / "request.md").read_text(encoding="utf-8"), prompt)
        self.assertIn("=== repo README.md ===", prompt)
        self.assertIn("=== repo src/tasktracker/storage.py ===", prompt)
        self.assertIn("=== clarify.md ===", prompt)
        self.assertNotIn(str(live.ROOT), prompt)

    def test_drafter_runs_with_no_tools_and_inside_its_own_workdir(self) -> None:
        seen: dict = {}

        def fake_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess:
            seen["cmd"] = cmd
            seen["cwd"] = kwargs.get("cwd")
            return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="")

        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(live.subprocess, "run", side_effect=fake_run):
                result = live.claude_draft(checks.load_request("04-tech-sqlite"), Path(tmp), 2.0, "sonnet")
        self.assertFalse(result.ok)
        cmd: list[str] = seen["cmd"]
        self.assertEqual(cmd[cmd.index("--tools") + 1], "")
        self.assertNotIn("--allowedTools", cmd)
        self.assertNotIn("--permission-mode", cmd)
        self.assertIn("--strict-mcp-config", cmd)
        self.assertIn("--disable-slash-commands", cmd)
        self.assertNotIn(str(Path.home()), str(seen["cwd"]))

    def test_symlink_in_the_fixture_repo_is_never_inlined(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td) / "repo"
            repo.mkdir()
            secret = Path(td) / "outside.txt"
            secret.write_text("do not inline")
            (repo / "README.md").write_text("inside")
            (repo / "leak.txt").symlink_to(secret)
            with mock.patch.object(live, "FIXTURE_REPO", repo):
                names = [p.name for p in live.fixture_repo_files()]
            self.assertEqual(names, ["README.md"])


PRD_EXCERPT = """## Functional Requirements

### 1. Reminders

**FR-1.1:** `tt remind` prints open tasks due in the window.
- N defaults to 3.

**FR-1.2**: `--days N` sets the window.
- `--days 0` shows overdue tasks and tasks due today.
"""

BRIEF_EXCERPT = """## Functional Requirements and Acceptance Criteria

### FR-1: SQLite storage behind the existing interface

- **Requirement:** `Storage` persists tasks with `sqlite3`.
- **Acceptance criteria:**
  - A saved task loaded by a new instance equals the original.

### FR-2: Safe concurrent writes

- **Requirement:** writes do not corrupt the file.
- **Acceptance criteria:**
  - Two writers never lose a row.
"""


class RequirementLayouts(unittest.TestCase):
    """Trimmed excerpts of the two real layouts (templates/prd.md and templates/technical-brief.md), read by the rubric engine."""

    def test_both_layouts_are_read_by_the_rubric_engine_the_eval_uses(self) -> None:
        self.assertEqual(checks.requirement_ids(PRD_EXCERPT), ["FR-1.1", "FR-1.2"])
        self.assertEqual(checks.requirement_ids(BRIEF_EXCERPT), ["FR-1", "FR-2"])


if __name__ == "__main__":
    unittest.main()


class NoJudgeOverride(unittest.TestCase):
    def test_judge_call_cannot_be_redirected_by_environment(self) -> None:
        # The judge runs only through judge_openrouter.py, so the key and the cap cannot be sent elsewhere.
        source = (SPEC_DIR / "live.py").read_text()
        self.assertNotIn("CICADAS_EVAL_JUDGE_CMD", source)
