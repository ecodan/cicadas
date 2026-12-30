"""Offline tier of the spec-quality smoke check: harness proof with stubs, no model calls.

The stub spec set (tests/fixtures/spec_quality_stub) is hand-written for request 04 to prove
the checks and the pass rule. It is not a saved example. Saved examples come from an
approved live run and are tested in test_saved_examples_pass.
"""

from __future__ import annotations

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
sys.path.insert(0, str(SPEC_DIR))
sys.path.insert(0, str(ROOT / "src" / "cicadas" / "scripts"))

import checks  # noqa: E402
import judge_openrouter  # noqa: E402
import live  # noqa: E402
from checks import FactAnswer, RunRecord  # noqa: E402
from live import CallResult, JudgeResult, LiveConfig  # noqa: E402

SPEC_04: checks.RequestSpec = checks.load_request("04-tech-sqlite")


def stub_copy(tmp: Path) -> Path:
    dest: Path = tmp / "stub"
    shutil.copytree(STUB, dest)
    return dest


def stub_texts() -> dict[str, str]:
    return checks.texts_from_dir(STUB, SPEC_04) or {}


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
        f5 = SPEC_04.fact("F5")
        mutated = checks.blur_fact(stub_texts(), f5)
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

    def test_forbidden_install_line_is_reported(self) -> None:
        mutated = checks.add_forbidden_line(stub_texts(), "pip install tt-sqlite")
        self.assertTrue(checks.forbid_hits(SPEC_04, mutated))

    def test_blur_acceptance_names_the_changed_requirement(self) -> None:
        mutated, fr_id = checks.blur_acceptance(stub_texts(), "technical-brief.md")
        self.assertEqual(fr_id, "FR-1")
        self.assertIn("- works correctly", mutated["technical-brief.md"])


class QuoteVerificationAndResolution(unittest.TestCase):
    def test_quote_must_appear_in_the_draft(self) -> None:
        draft = "The store uses sqlite3.\n"
        self.assertTrue(checks.quote_in_draft("The store   uses sqlite3.", draft))
        self.assertFalse(checks.quote_in_draft("uses postgres.", draft))
        self.assertFalse(checks.quote_in_draft("", draft))

    def test_specified_without_a_real_quote_is_not_confirmed(self) -> None:
        draft = "The store uses sqlite3."
        answer = FactAnswer("specified", "uses postgres")
        self.assertEqual(checks.resolve_facts({"F1": answer}, draft, lambda fid: None), {"F1": "unconfirmed"})

    def test_failed_first_answer_then_confirming_rejudge_is_ok(self) -> None:
        draft = "Rows are skipped and reported by line number."
        first = {"F3": FactAnswer("blurred", "")}
        status = checks.resolve_facts(first, draft, lambda fid: FactAnswer("specified", "reported by line number"))
        self.assertEqual(status, {"F3": "ok"})

    def test_missing_fact_that_stays_missing_is_a_miss(self) -> None:
        status = checks.resolve_facts({"F1": FactAnswer("missing", "")}, "nothing here", lambda fid: FactAnswer("missing", ""))
        self.assertEqual(status, {"F1": "miss"})

    def test_no_budget_for_rejudge_leaves_fact_unconfirmed(self) -> None:
        status = checks.resolve_facts({"F1": FactAnswer("missing", "")}, "x", lambda fid: None)
        self.assertEqual(status, {"F1": "unconfirmed"})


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
        self.assertTrue(any("could not be re-judged" in r for r in reasons))

    def test_control_not_run_is_invalid_even_with_a_clean_draft(self) -> None:
        rec = RunRecord(cap_usd=10, spent_usd=5, controls={"C1": True, "C2": None})
        status, reasons = checks.verdict(rec)
        self.assertEqual(status, "invalid")
        self.assertIn("control C2 not run", reasons)

    def test_uncaught_control_makes_the_run_invalid(self) -> None:
        rec = RunRecord(cap_usd=10, spent_usd=5, controls={"C1": True, "C2": False})
        status, reasons = checks.verdict(rec)
        self.assertEqual(status, "invalid")
        self.assertIn("C2", " ".join(reasons))

    def test_control_not_run_is_invalid(self) -> None:
        rec = RunRecord(cap_usd=10, spent_usd=0, controls={"C1": None, "C2": None})
        self.assertEqual(checks.verdict(rec)[0], "invalid")

    def test_cap_stop_with_controls_not_run_is_invalid(self) -> None:
        rec = RunRecord(cap_usd=1, spent_usd=1, cap_stopped=True, controls={"C1": None, "C2": None})
        status, reasons = checks.verdict(rec)
        self.assertEqual(status, "invalid")
        self.assertIn("stopped by the spend cap before every call ran", reasons)

    def test_judge_answers_default_to_missing(self) -> None:
        answers = checks.parse_fact_answers({"facts": [{"id": "F1", "verdict": "specified", "quote": "x"}]}, ("F1", "F2"))
        self.assertEqual(answers["F1"].verdict, "specified")
        self.assertEqual(answers["F2"].verdict, "missing")


class Budget(unittest.TestCase):
    def test_worst_case_fits_the_cap(self) -> None:
        self.assertEqual(live.worst_case_usd(3), 10.0)
        self.assertLessEqual(live.worst_case_usd(3), 10.0)

    def test_budget_refuses_what_it_cannot_pay(self) -> None:
        b = checks.Budget(cap_usd=1.0)
        self.assertTrue(b.can_afford(1.0))
        b.charge(0.6)
        self.assertFalse(b.can_afford(0.5))


class FakeRun(unittest.TestCase):
    """run_live with stub draft and judge functions: no subprocess, no network."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.workroot = Path(self._tmp.name)
        self.draft_calls = 0

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def draft_stub(self, spec: checks.RequestSpec, workdir: Path, budget: float, cost: float = 2.0) -> CallResult:
        self.draft_calls += 1
        out = workdir / "out"
        out.mkdir(parents=True, exist_ok=True)
        for name, text in stub_texts().items():
            (out / name).write_text(text)
        return CallResult(True, cost, "")

    def judge_all_specified(self, spec: checks.RequestSpec, texts: dict[str, str], facts: tuple, budget: float) -> JudgeResult:
        """Fake judge: quotes the anchor's own match when the spec has it, and calls a blurred FR restated."""
        body = checks.joined(texts)
        answers: dict[str, FactAnswer] = {}
        for f in facts:
            m = re.search(f.anchor, body, re.IGNORECASE) if f.anchor else None
            line = body[body.rfind("\n", 0, m.start()) + 1 : body.find("\n", m.end())] if m else ""
            answers[f.id] = FactAnswer("specified", line)
        acceptance = {fr: ("restated" if "works correctly" in body and fr == "FR-1" else "observable") for fr in ("FR-1", "FR-2", "FR-3", "FR-4")}
        return JudgeResult(True, 0.05, answers, acceptance)

    def cfg(self, cap: float, requests: tuple[str, ...] = ("04-tech-sqlite",)) -> LiveConfig:
        return LiveConfig(cap, "sonnet", "z-ai/glm-5.3-flash", requests, self.workroot)

    def test_clean_stub_run_passes_under_the_cap(self) -> None:
        rec, statuses = live.run_live(self.cfg(10.0), self.draft_stub, self.judge_all_specified, self.workroot)
        self.assertEqual(self.draft_calls, 1)
        self.assertEqual(checks.verdict(rec)[0], "pass", checks.verdict(rec))
        self.assertTrue(all(s == "ok" for s in statuses.values()))

    def test_judge_that_loses_a_fact_fails_the_run(self) -> None:
        def judge_drops_f1(spec, texts, facts, budget):
            res = self.judge_all_specified(spec, texts, facts, budget)
            answers = dict(res.facts)
            answers["F1"] = FactAnswer("missing", "")
            return JudgeResult(True, 0.05, answers, res.acceptance)

        rec, statuses = live.run_live(self.cfg(10.0), self.draft_stub, judge_drops_f1, self.workroot)
        self.assertEqual(statuses["04-tech-sqlite F1"], "miss")
        self.assertEqual(checks.verdict(rec)[0], "fail")

    def test_cap_stops_the_run_and_spend_never_exceeds_it(self) -> None:
        # Drafter 1 costs 2.00 (cap left 1.00 after it, judge still affordable). Drafter 2 needs 2.00 and is refused.
        rec, _ = live.run_live(self.cfg(2.6, ("04-tech-sqlite", "04-tech-sqlite")), self.draft_stub, self.judge_all_specified, self.workroot)
        self.assertEqual(self.draft_calls, 1)
        self.assertTrue(rec.cap_stopped)
        self.assertLessEqual(rec.spent_usd, 2.6)
        self.assertEqual(checks.verdict(rec)[0], "invalid")

    def test_cap_too_small_for_any_call_makes_no_call(self) -> None:
        rec, _ = live.run_live(self.cfg(0.01), self.draft_stub, self.judge_all_specified, self.workroot)
        self.assertEqual(self.draft_calls, 0)
        self.assertEqual(rec.spent_usd, 0.0)
        self.assertEqual(checks.verdict(rec)[0], "invalid")

    def test_judge_that_quotes_unrelated_text_is_caught_by_control(self) -> None:
        # A judge that returns a real sentence for every fact, even for the dropped one, passes the
        # quote check, so control C1 must catch it and the run is invalid.
        def judge_always_quotes_first_line(spec, texts, facts, budget):
            longest = max(checks.joined(texts).splitlines(), key=len)
            answers = {f.id: FactAnswer("specified", longest) for f in facts}
            return JudgeResult(True, 0.05, answers, {})

        rec, _ = live.run_live(self.cfg(10.0), self.draft_stub, judge_always_quotes_first_line, self.workroot)
        self.assertEqual(rec.controls["C1"], False)
        self.assertEqual(checks.verdict(rec)[0], "invalid")

    def test_judge_that_passes_vague_acceptance_fails_c2_and_is_invalid(self) -> None:
        def judge_says_observable(spec, texts, facts, budget):
            res = self.judge_all_specified(spec, texts, facts, budget)
            return JudgeResult(True, 0.05, res.facts, dict.fromkeys(res.acceptance, "observable"))

        rec, _ = live.run_live(self.cfg(10.0), self.draft_stub, judge_says_observable, self.workroot)
        self.assertEqual(rec.controls["C2"], False)
        self.assertEqual(checks.verdict(rec)[0], "invalid")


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

    def test_dry_run_plans_without_calls(self) -> None:
        proc = self.run_cli([str(SPEC_DIR / "run.py"), "--dry-run", "--max-usd", "10"])
        self.assertEqual(proc.returncode, 0)
        self.assertIn("worst case: $10.00", proc.stdout)
        self.assertIn("within cap", proc.stdout)

    def test_drafter_never_receives_the_openrouter_key(self) -> None:
        env = live._env_without_openrouter_key()
        self.assertNotIn("OPENROUTER_API_KEY", env)


class SavedExamples(unittest.TestCase):
    def test_saved_examples_pass(self) -> None:
        found: list[str] = []
        for name in checks.REQUESTS:
            spec = checks.load_request(name)
            examples = checks.FIXTURES / name / "examples"
            texts = checks.texts_from_dir(examples, spec) if examples.exists() else None
            if texts is None:
                continue
            found.append(name)
            with self.subTest(request=name):
                self.assertEqual(checks.structural_failures(examples, spec), [])
                self.assertEqual(checks.forbid_hits(spec, texts), [])
                self.assertEqual(checks.offline_fact_misses(spec, texts), [])
        if not found:
            self.skipTest("no saved examples yet: the live run has not been approved and reviewed")


class ReviewFixes(unittest.TestCase):
    """Regression tests for defects found in review."""

    def test_short_quote_cannot_confirm_a_fact(self) -> None:
        self.assertFalse(checks.quote_in_draft("2", "Tasks due 2 hours from now."))
        self.assertFalse(checks.quote_in_draft("the", "the store uses sqlite3"))

    def test_malformed_judge_json_never_raises(self) -> None:
        for bad in ({"facts": ["F1"]}, {"facts": None}, ["not", "a", "dict"], None, {"facts": [None]}):
            with self.subTest(bad=bad):
                answers = checks.parse_fact_answers(bad, ("F1",))
                self.assertEqual(answers["F1"].verdict, "missing")

    def test_star_bullets_are_blurred_too(self) -> None:
        texts = dict(stub_texts())
        texts["technical-brief.md"] = texts["technical-brief.md"].replace("- A store built on sqlite3", "* A store built on sqlite3")
        blurred, fr_id = checks.blur_acceptance(texts, "technical-brief.md")
        self.assertEqual(fr_id, "FR-1")
        self.assertNotIn("* A store built on sqlite3", blurred["technical-brief.md"])
        self.assertIn("- works correctly", blurred["technical-brief.md"])

    def test_drafter_reply_parses_all_three_documents_or_none(self) -> None:
        names = ("technical-brief.md", "approach.md", "tasks.md")
        reply = "".join(f"<<<FILE {n}>>>\nbody of {n}\n<<<END>>>\n" for n in names)
        docs = checks.parse_drafts(reply, names)
        self.assertEqual(docs, {n: f"body of {n}\n" for n in names})
        self.assertIsNone(checks.parse_drafts(reply.replace("<<<FILE tasks.md>>>", "<<<FILE other.md>>>"), names))

    def test_failed_rejudge_is_unconfirmed_not_a_judged_miss(self) -> None:
        fake = FakeRun("test_clean_stub_run_passes_under_the_cap")
        fake.setUp()
        self.addCleanup(fake.tearDown)
        try:

            def judge(spec, texts, facts, budget):
                if len(facts) == 1:
                    return JudgeResult(False, 0.05)  # the single-fact re-judge call failed
                acc = {"FR-1": "restated" if "works correctly" in checks.joined(texts) else "observable"}
                return JudgeResult(True, 0.05, {f.id: FactAnswer("missing", "") for f in facts}, acc)

            rec, statuses = live.run_live(fake.cfg(10.0), fake.draft_stub, judge, fake.workroot)
            self.assertTrue(statuses, "the request was not judged")
            self.assertTrue(all(s == "unconfirmed" for s in statuses.values()), statuses)
            self.assertFalse(rec.misses)
            self.assertEqual(checks.verdict(rec)[0], "invalid")
        finally:
            fake.tearDown()

    def test_key_with_whitespace_is_refused_without_printing_it(self) -> None:
        env = {k: v for k, v in os.environ.items() if k != "OPENROUTER_API_KEY"}
        env["OPENROUTER_API_KEY"] = "abc secretpart"
        proc = subprocess.run(
            [sys.executable, "-I", str(SPEC_DIR / "judge_openrouter.py"), "--max-budget-usd", "0.5"],
            input="x",
            capture_output=True,
            text=True,
            env=env,
            timeout=60,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertNotIn("secretpart", proc.stdout + proc.stderr)


class RoundTwoFixes(unittest.TestCase):
    """Regression tests for the second review round: the tool-free drafter, the cost guards and the control rules."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.workroot = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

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

        with mock.patch.object(live.subprocess, "run", side_effect=fake_run):
            result = live.claude_draft(checks.load_request("04-tech-sqlite"), self.workroot, 2.0, "sonnet")
        self.assertFalse(result.ok)
        cmd: list[str] = seen["cmd"]
        self.assertEqual(cmd[cmd.index("--tools") + 1], "")
        self.assertNotIn("--allowedTools", cmd)
        self.assertNotIn("--permission-mode", cmd)
        self.assertIn("--strict-mcp-config", cmd)
        self.assertIn("--disable-slash-commands", cmd)
        self.assertNotIn(str(Path.home()), str(seen["cwd"]))  # the neutral directory, not the repo or home

    def test_envelope_with_non_object_json_is_charged_at_the_ceiling(self) -> None:
        for raw in ("[1, 2]", "null", "3", '"text"'):
            with self.subTest(raw=raw):
                self.assertEqual(live._envelope(raw, 2.0), (2.0, raw))

    def test_blur_skips_indented_continuation_lines_of_a_wrapped_bullet(self) -> None:
        text = "# Spec\n\n### FR-1 Store\n\nAcceptance criteria\n- first bullet\n  continued line\n\n## Next\nkeep me\n"
        blurred, fr_id = checks.blur_acceptance({"technical-brief.md": text}, "technical-brief.md")
        self.assertEqual(fr_id, "FR-1")
        out = blurred["technical-brief.md"]
        self.assertNotIn("continued line", out)
        self.assertIn("- works correctly", out)
        self.assertIn("keep me", out)

    def test_lazy_continuation_is_blurred_but_a_paragraph_after_a_blank_line_is_kept(self) -> None:
        text = "### FR-1 Store\n\nAcceptance criteria\n- first bullet\nlazy unindented continuation\n\nA paragraph after a blank.\n"
        blurred, _ = checks.blur_acceptance({"technical-brief.md": text}, "technical-brief.md")
        out = blurred["technical-brief.md"]
        self.assertNotIn("lazy unindented continuation", out)
        self.assertNotIn("first bullet", out)
        self.assertIn("A paragraph after a blank.", out)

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

    def test_c2_is_not_run_when_the_judge_omits_the_requirement(self) -> None:
        fake = FakeRun("test_clean_stub_run_passes_under_the_cap")
        fake.setUp()
        self.addCleanup(fake.tearDown)

        def judge_without_acceptance(spec, texts, facts, budget):
            res = fake.judge_all_specified(spec, texts, facts, budget)
            return JudgeResult(True, 0.05, res.facts, {})

        rec, _ = live.run_live(
            LiveConfig(10.0, "sonnet", "z-ai/glm-5.3-flash", ("04-tech-sqlite",), self.workroot),
            fake.draft_stub,
            judge_without_acceptance,
            self.workroot,
        )
        self.assertIsNone(rec.controls["C2"])
        verdict, reasons = checks.verdict(rec)
        self.assertEqual(verdict, "invalid")
        self.assertIn("control C2 not run", reasons)

    def test_unconfirmed_fact_fails_without_claiming_the_cap_stopped(self) -> None:
        fake = FakeRun("test_clean_stub_run_passes_under_the_cap")
        fake.setUp()
        self.addCleanup(fake.tearDown)

        def judge_f1_unconfirmable(spec, texts, facts, budget):
            if len(facts) == 1:
                return JudgeResult(False, 0.05)  # the single-fact re-judge fails
            res = fake.judge_all_specified(spec, texts, facts, budget)
            answers = dict(res.facts)
            answers["F1"] = FactAnswer("specified", "")  # no quote: cannot be confirmed
            return JudgeResult(True, 0.05, answers, res.acceptance)

        rec, _ = live.run_live(
            LiveConfig(10.0, "sonnet", "z-ai/glm-5.3-flash", ("04-tech-sqlite",), self.workroot),
            fake.draft_stub,
            judge_f1_unconfirmable,
            self.workroot,
        )
        self.assertIn("04-tech-sqlite F1", rec.unconfirmed)
        self.assertFalse(rec.cap_stopped)
        verdict, reasons = checks.verdict(rec)
        self.assertEqual(verdict, "invalid")
        self.assertFalse(any("spend cap" in r for r in reasons))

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


PRD_EXCERPT = """## Functional Requirements

### 1. Reminders

**FR-1.1:** `tt remind` prints open tasks due in the window.
- N defaults to 3.
- A task due today is upcoming, not overdue.

**FR-1.2**: `--days N` sets the window.
- `--days 0` shows overdue tasks and tasks due today.
"""

BRIEF_EXCERPT = """## Functional Requirements and Acceptance Criteria

### FR-1: SQLite storage behind the existing interface

- **Requirement:** `Storage` persists tasks with `sqlite3`.
- **Acceptance criteria:**
  - A saved task loaded by a new instance equals the original.
  - `load` on a new install returns an empty list.

### FR-2: Safe concurrent writes

- **Requirement:** writes do not corrupt the file.
- **Acceptance criteria:**
  - Two writers never lose a row.
"""


class RealRequirementLayouts(unittest.TestCase):
    """Trimmed excerpts of the two real layouts (templates/prd.md and templates/technical-brief.md)."""

    def test_prd_bold_lines_with_colon_inside_or_outside_the_bold_are_blurred(self) -> None:
        blurred, fr_id = checks.blur_acceptance({"prd.md": PRD_EXCERPT}, "prd.md")
        self.assertEqual(fr_id, "FR-1.1")
        out = blurred["prd.md"]
        self.assertNotIn("- N defaults to 3.", out)
        self.assertNotIn("- A task due today", out)
        self.assertIn("- works correctly", out)
        self.assertIn("**FR-1.2**: `--days N` sets the window.", out)  # the next requirement is not touched
        self.assertIn("- `--days 0` shows overdue tasks", out)

    def test_technical_brief_list_marked_bold_acceptance_label_is_blurred(self) -> None:
        blurred, fr_id = checks.blur_acceptance({"technical-brief.md": BRIEF_EXCERPT}, "technical-brief.md")
        self.assertEqual(fr_id, "FR-1")
        out = blurred["technical-brief.md"]
        self.assertNotIn("A saved task loaded", out)
        self.assertNotIn("returns an empty list", out)
        self.assertIn("- **Requirement:** `Storage` persists tasks", out)  # the requirement line stays
        self.assertIn("Two writers never lose a row.", out)  # FR-2's criteria are untouched

    def test_both_layouts_are_read_by_the_rubric_engine_the_eval_uses(self) -> None:
        from rubric import _requirement_ids

        self.assertEqual(_requirement_ids(PRD_EXCERPT), {"FR-1.1", "FR-1.2"})
        self.assertEqual(_requirement_ids(BRIEF_EXCERPT), {"FR-1", "FR-2"})

    def test_no_requirement_means_no_blur_and_no_control(self) -> None:
        text = "# Notes\n- a bullet\n"
        blurred, fr_id = checks.blur_acceptance({"prd.md": text}, "prd.md")
        self.assertIsNone(fr_id)
        self.assertEqual(blurred["prd.md"], text)


class LiveCallLog(FakeRun):
    """Unusable replies are retried once within the cap, logged with their reason, and never leak the key."""

    def unusable(self, facts: tuple, budget: float, cost: float = 0.05, reason: str = "reply has no JSON object") -> JudgeResult:
        return JudgeResult(False, cost, reason=reason, raw="[finish_reason=length]\nnot json")

    def test_unusable_judge_reply_is_retried_once_and_logged_with_its_reason(self) -> None:
        state = {"n": 0}

        def judge(spec, texts, facts, budget):
            state["n"] += 1
            if state["n"] == 1:
                return self.unusable(facts, budget)
            return self.judge_all_specified(spec, texts, facts, budget)

        rec, _ = live.run_live(self.cfg(10.0), self.draft_stub, judge, self.workroot)
        judge_calls = [c for c in rec.calls if c["call"] == "judge"]
        self.assertEqual([(c["attempt"], c["ok"]) for c in judge_calls], [(1, False), (2, True)])
        self.assertEqual(judge_calls[0]["reason"], "reply has no JSON object")
        self.assertIn("finish_reason=length", str(judge_calls[0]["raw"]))

    def test_retry_is_refused_when_it_would_eat_the_money_left_for_the_controls(self) -> None:
        def judge(spec, texts, facts, budget):
            return self.unusable(facts, budget, cost=0.5)

        # drafter 2.00 + first judge 0.50 leaves 0.50: a retry needs 0.50 plus the 1.00 kept for the two controls.
        rec, _ = live.run_live(self.cfg(3.0), self.draft_stub, judge, self.workroot)
        judge_calls = [c for c in rec.calls if c["call"] == "judge"]
        self.assertEqual(len(judge_calls), 1)
        self.assertEqual(checks.verdict(rec)[0], "invalid")

    def test_control_whose_retry_also_fails_counts_as_not_run(self) -> None:
        state = {"main_done": False}

        def judge(spec, texts, facts, budget):
            if not state["main_done"]:
                state["main_done"] = True
                return self.judge_all_specified(spec, texts, facts, budget)
            return self.unusable(facts, budget)

        rec, _ = live.run_live(self.cfg(10.0), self.draft_stub, judge, self.workroot)
        self.assertIsNone(rec.controls["C1"])
        self.assertIsNone(rec.controls["C2"])
        self.assertEqual([c["attempt"] for c in rec.calls if c["call"] == "C1"], [1, 2])
        status, reasons = checks.verdict(rec)
        self.assertEqual(status, "invalid")
        self.assertIn("control C1 not run", reasons)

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

    def test_redaction_removes_the_key_value_from_anything_kept(self) -> None:
        with mock.patch.dict(os.environ, {"OPENROUTER_API_KEY": "sk-or-test-0123456789"}):
            self.assertEqual(live.redact("a sk-or-test-0123456789 b"), "a [redacted] b")
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(live.redact("a sk-or-test-0123456789 b"), "a sk-or-test-0123456789 b")


class ReviewRoundFour(FakeRun):
    """Second review round on the requirement layouts, the reserves, the journal and the adapter's cost."""

    def test_prd_requirement_prose_is_not_blurred_only_its_criteria(self) -> None:
        text = (
            "**FR-1.1:** first line of the requirement.\nits second line of prose.\n- criterion one\n- criterion two\n\n**FR-1.2:** next.\n- keep\n"
        )
        out = checks.blur_acceptance({"prd.md": text}, "prd.md")[0]["prd.md"]
        self.assertIn("its second line of prose.", out)
        self.assertNotIn("criterion one", out)
        self.assertIn("- keep", out)

    def test_prd_criteria_label_after_a_blank_line_is_blurred(self) -> None:
        text = "**FR-1.1:** first.\n\n**Acceptance criteria:**\n- a\n- b\n\n**FR-1.2:** second.\n- c\n"
        blurred, fr_id = checks.blur_acceptance({"prd.md": text}, "prd.md")
        out = blurred["prd.md"]
        self.assertEqual(fr_id, "FR-1.1")
        self.assertNotIn("- a", out)
        self.assertNotIn("- b", out)
        self.assertIn("- works correctly", out)
        self.assertIn("- c", out)

    def test_empty_acceptance_verdict_is_not_run_not_not_caught(self) -> None:
        def judge(spec, texts, facts, budget):
            res = self.judge_all_specified(spec, texts, facts, budget)
            return JudgeResult(True, 0.05, res.facts, dict.fromkeys(res.acceptance, ""))

        rec, _ = live.run_live(self.cfg(10.0), self.draft_stub, judge, self.workroot)
        self.assertIsNone(rec.controls["C2"])
        self.assertEqual(checks.verdict(rec)[0], "invalid")

    def test_journal_keeps_paid_calls_when_the_run_dies_midway(self) -> None:
        state = {"judge_calls": 0}

        def judge(spec, texts, facts, budget):
            state["judge_calls"] += 1
            if state["judge_calls"] == 2:
                raise RuntimeError("interrupted")
            return self.judge_all_specified(spec, texts, facts, budget)

        with self.assertRaises(RuntimeError):
            live.run_live(self.cfg(10.0), self.draft_stub, judge, self.workroot)
        lines = (self.workroot / "calls.jsonl").read_text().splitlines()
        self.assertEqual(json.loads(lines[0])["call"], "draft")
        self.assertEqual(json.loads(lines[1])["call"], "judge")

    def test_reply_without_usage_is_charged_the_full_ceiling(self) -> None:
        spec = checks.load_request("04-tech-sqlite")
        body = json.dumps({"choices": [{"message": {"content": "{}"}, "finish_reason": "stop"}]})
        out = io.StringIO()
        with (
            mock.patch.dict(os.environ, {"OPENROUTER_API_KEY": "k"}),
            mock.patch.object(judge_openrouter, "call", return_value=json.loads(body)),
            mock.patch.object(sys, "stdin", io.StringIO("prompt")),
            mock.patch.object(sys, "stdout", out),
        ):
            judge_openrouter.main(["--max-budget-usd", "0.5"])
        envelope = json.loads(out.getvalue())
        self.assertEqual(envelope["total_cost_usd"], 0.5)
        self.assertEqual(spec.request, "04-tech-sqlite")

    def test_c1_retry_is_refused_when_it_would_take_the_money_c2_needs(self) -> None:
        # drafter 2.00 + main judge 0.05 leaves 1.05 before C1. C1's first reply costs 0.50 and is unusable, leaving 0.55:
        # enough for C2 (0.50) but not for a retry, which would need 0.50 plus the 0.50 kept for C2. The retry is refused.
        state = {"n": 0}

        def judge(spec, texts, facts, budget):
            state["n"] += 1
            if state["n"] == 2:
                return JudgeResult(False, 0.5, reason="reply has no JSON object")
            return self.judge_all_specified(spec, texts, facts, budget)

        rec, _ = live.run_live(self.cfg(3.10), self.draft_stub, judge, self.workroot)
        self.assertEqual([c["attempt"] for c in rec.calls if c["call"] == "C1"], [1])
        self.assertIsNotNone(rec.controls["C2"])
        self.assertIsNone(rec.controls["C1"])
        self.assertEqual(checks.verdict(rec)[0], "invalid")


if __name__ == "__main__":
    unittest.main()
