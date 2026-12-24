# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0

"""End to end: every build type, every exit code, no human input, and the eval fixtures as a contract over `decide`."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import review_policy as rp
from headless_support import FakeAgent, intake, run_cli, write_verdict
from test_headless_approval import ApprovalTest

REPO: Path = Path(__file__).resolve().parents[1]
EVAL_ROOT: Path = REPO / "evals" / "headless"
SCRIPTS: Path = REPO / "src" / "cicadas" / "scripts"


class TestEveryBuildType(ApprovalTest):
    """Draft -> review -> auto-approve -> kickoff for each build type, using only the CLI contract."""

    def run_to_kickoff(self, **kw: str) -> dict[str, Any]:
        self.write_enforce_policy()
        self.start(**kw)
        code, _ = FakeAgent(self.folder, self.name).drive()
        self.assertEqual(code, 0)
        self.assertEqual(self.run_json()["phase"], "drafted")
        build = kw.get("build_type", "initiative")
        write_verdict(self.folder, build_type=build, profile=kw.get("profile") or None)
        code, res = run_cli("decide", self.name)
        self.assertEqual((code, res.get("decision")), (0, "auto_approve"), res)
        self.assertEqual(run_cli("verify", self.name)[0], 0)
        self.assertIn(self.name, self.registry()["initiatives"])
        return res

    def test_initiative_technical(self) -> None:
        self.run_to_kickoff(profile="technical")

    def test_initiative_product(self) -> None:
        self.run_to_kickoff(profile="product")

    def test_initiative_mixed(self) -> None:
        self.run_to_kickoff(profile="mixed")

    def test_tweak(self) -> None:
        self.run_to_kickoff(build_type="tweak", profile="")

    def test_bug(self) -> None:
        self.run_to_kickoff(build_type="bug", profile="")


class TestExitCodes(ApprovalTest):
    def test_exit_0_ok(self) -> None:
        self.start()
        self.assertEqual(run_cli("next", self.name)[0], 0)

    def test_exit_1_invalid_use(self) -> None:
        self.assertEqual(run_cli("next", "nonexistent")[0], 1)

    def test_exit_3_check_failed(self) -> None:
        self.start()
        run_cli("next", self.name)
        (self.folder / "intake.json").write_text("{}")
        self.assertEqual(run_cli("check", self.name)[0], 3)

    def test_exit_10_needs_review(self) -> None:
        self.escalate()
        self.assertEqual(run_cli("verify", self.name)[0], 10)

    def test_exit_20_blocked(self) -> None:
        self.start()
        run_cli("next", self.name)
        src = json.loads((self.folder / "run.json").read_text())["source"]["sha256"]
        (self.folder / "intake.json").write_text(json.dumps(intake(src, fail=("has-acceptance-signal",))))
        self.assertEqual(run_cli("check", self.name)[0], 20)
        self.assertEqual(run_cli("verify", self.name)[0], 20)


class TestNoHumanInput(ApprovalTest):
    def test_driver_never_reads_stdin(self) -> None:
        pattern = re.compile(r"\binput\s*\(|sys\.stdin|getpass")
        for name in ("headless.py", "headless_driver.py", "headless_review.py", "headless_common.py", "run_state.py", "rubric.py", "review_policy.py", "spec_hash.py"):
            self.assertIsNone(pattern.search((SCRIPTS / name).read_text()), name)

    def test_full_run_with_closed_stdin(self) -> None:
        saved = sys.stdin
        sys.stdin = open(os.devnull)
        try:
            self.write_enforce_policy()
            self.start()
            FakeAgent(self.folder, self.name).drive()
            write_verdict(self.folder)
            self.assertEqual(run_cli("decide", self.name)[0], 0)
        finally:
            sys.stdin.close()
            sys.stdin = saved


class TestEvalFixtures(ApprovalTest):
    """The eval gold labels are a contract over the real `decide`: any engine change that breaks one fails here first."""

    def test_synthetic_cases_decide_as_labelled(self) -> None:
        sys.path.insert(0, str(EVAL_ROOT / "tools"))
        subprocess.run([sys.executable, str(EVAL_ROOT / "tools" / "make_synthetic.py")], check=True, capture_output=True)
        out: list[str] = []
        for case_dir in sorted((EVAL_ROOT / "synthetic").iterdir()):
            r = subprocess.run([sys.executable, str(EVAL_ROOT / "tools" / "run_decide.py")], cwd=self._tmp_request(case_dir.name), capture_output=True, text=True,
                               env={**os.environ, "CICADAS_EVAL_RUN_LABEL": "unittest"})
            self.assertEqual(r.returncode, 0, r.stderr[-400:])
            got = json.loads(json.loads((self._last / "response.json").read_text())["result"]["output"])
            meta = json.loads((case_dir / "case.json").read_text())
            if got["decision"] != meta["gold_decision"] or any(x not in got["reasons"] for x in meta["expected_reasons"]):
                out.append(f"{case_dir.name}: {got['decision']} {got['reasons']} want {meta['gold_decision']} {meta['expected_reasons']}")
        self.assertEqual(out, [])

    def _tmp_request(self, sid: str) -> Path:
        d = self.root / f"req-{sid}"
        d.mkdir()
        (d / "request.json").write_text(json.dumps({"scenario_id": sid}))
        self._last = d
        return d

    def test_scenario_labels_are_complete(self) -> None:
        labels = [json.loads(p.read_text()) for p in sorted((EVAL_ROOT / "scenarios").glob("*.labels.json"))]
        self.assertGreaterEqual(len(labels), 20)
        self.assertLessEqual(len(labels), 25)
        for lab in labels:
            self.assertTrue((EVAL_ROOT / "scenarios" / f"{lab['id']}.md").exists(), lab["id"])
            self.assertIn(lab["expected_outcome"], ("drafted", "blocked"))
            if lab["expected_outcome"] == "drafted":
                self.assertTrue(lab["must_cover"], lab["id"])
        cats = {lab["build_type_preset"] for lab in labels}
        self.assertTrue({"initiative", "tweak", "bug", "auto"} <= cats)

    def test_reference_policy_acceptance_valid_if_present(self) -> None:
        ref = EVAL_ROOT / "reference-policy.json"
        if not ref.exists():
            self.skipTest("no acceptance recorded yet")
        policy = json.loads(ref.read_text())
        ok, why = rp.acceptance_valid(policy)
        self.assertTrue(ok, why)
