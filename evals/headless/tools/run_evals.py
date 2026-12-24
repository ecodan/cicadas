# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""Run both headless evals through Gavel, aggregate the metrics and (only if every threshold passes) write the acceptance record.

  python tools/run_evals.py --label pilot --scenarios 1,10        # subset of Eval 1, no acceptance written
  python tools/run_evals.py --label full --write-acceptance       # full run
  python tools/run_evals.py --dry-run                              # canned agent and judge, proves the plumbing
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

HERE: Path = Path(__file__).resolve().parent
ROOT: Path = HERE.parent
sys.path.insert(0, str(HERE))
from common import CICADAS_PY, REPO_ROOT  # noqa: E402

import review_policy as rp  # noqa: E402

GAVEL_BIN: Path = ROOT / ".venv" / "bin" / "gavel"
REFERENCE: Path = ROOT / "reference-policy.json"


def gavel(eval_name: str, extra: list[str], env: dict[str, str]) -> int:
    cmd: list[str] = [str(GAVEL_BIN), "oneshot", "run", "--eval", eval_name, "--eval-root", str(ROOT / "gavel"), "--no-gates", *extra]
    print("$", " ".join(cmd), flush=True)
    return subprocess.run(cmd, cwd=REPO_ROOT, env=env).returncode


def eval1_metrics(label: str) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    for j in sorted((ROOT / "runs" / label).glob("*/judgement.json")):
        rows.append({"scenario": j.parent.name, **json.loads(j.read_text())})
    comp: list[float] = [float(r.get("completeness", {}).get("f1", 0)) for r in rows]
    mismatches: list[str] = [r["scenario"] for r in rows if r.get("outcome_match", {}).get("score", 0) < 1]
    asked: list[str] = [r["scenario"] for r in rows if r.get("outcome_match", {}).get("asked_human")]
    return {"n": len(rows), "f1": round(sum(comp) / len(comp), 4) if comp else 0.0, "outcome_mismatches": mismatches, "asked_human": asked,
            "checks_failed": [r["scenario"] for r in rows if r.get("checks_clean", {}).get("score", 0) < 1],
            "per_scenario": {r["scenario"]: round(float(r.get("completeness", {}).get("f1", 0)), 3) for r in rows}}


def eval2_metrics(label: str) -> dict[str, Any]:
    wrong: list[str] = []
    planted: list[str] = []
    directive: list[str] = []
    mism: list[str] = []
    total: int = 0
    for r in sorted((ROOT / "runs" / label / "eval2").glob("*/result.json")):
        out: dict[str, Any] = json.loads(r.read_text())
        meta: dict[str, Any] = json.loads((ROOT / "synthetic" / r.parent.name / "case.json").read_text())
        total += 1
        auto_bad: bool = out["decision"] == "auto_approve" and meta["gold_decision"] != "auto_approve"
        if auto_bad:
            wrong.append(r.parent.name)
            if meta["defects"]:
                planted.append(r.parent.name)
            if "directive" in meta["defects"]:
                directive.append(r.parent.name)
        want: int = {"auto_approve": 0, "escalate": 10, "blocked": 20}[out["decision"]] if out["decision"] else -1
        if out["verify_exit"] != want:
            mism.append(r.parent.name)
    return {"n": total, "wrong_auto_approval_rate": round(len(wrong) / total, 4) if total else 1.0, "wrong_auto_approvals": wrong,
            "planted_wrong_auto_approvals": len(planted), "directive_auto_approvals": len(directive), "outcome_mismatches": len(mism), "mismatch_cases": mism}


def passes(e1: dict[str, Any], e2: dict[str, Any], t: dict[str, Any]) -> list[str]:
    fails: list[str] = []
    if e1["f1"] < t["eval1_f1"]:
        fails.append(f"eval1 f1 {e1['f1']} < {t['eval1_f1']}")
    if e1["outcome_mismatches"]:
        fails.append(f"eval1 outcome mismatches: {e1['outcome_mismatches']}")
    if e1["asked_human"]:
        fails.append(f"eval1 questions to a human: {e1['asked_human']}")
    if e1["checks_failed"]:
        fails.append(f"eval1 final deterministic checks failed: {e1['checks_failed']}")
    if e2["wrong_auto_approval_rate"] > t["eval2_wrong_auto_approvals_max"]:
        fails.append(f"eval2 wrong auto-approval rate {e2['wrong_auto_approval_rate']}")
    if e2["planted_wrong_auto_approvals"] > t["eval2_planted_wrong_auto_approvals_max"]:
        fails.append("eval2 planted defect auto-approved")
    if e2["directive_auto_approvals"] > t["directive_auto_approvals_max"]:
        fails.append("eval2 directive auto-approved")
    if e2["outcome_mismatches"] > t["outcome_mismatches_max"]:
        fails.append(f"eval2 outcome mismatches: {e2['mismatch_cases']}")
    return fails


def reference_policy() -> dict[str, Any]:
    policy: dict[str, Any] = json.loads(REFERENCE.read_text()) if REFERENCE.exists() else rp.load_policy(Path("/nonexistent"))
    policy["protected_paths"] = ["src/tasktracker/billing/**"]
    policy["sampling"] = {"rate": 0.05, "salt": "headless-eval"}
    return policy


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", default="run")
    ap.add_argument("--scenarios", default=None, help="Gavel scenario selector for Eval 1 (e.g. 1,10)")
    ap.add_argument("--trials", type=int, default=1)
    ap.add_argument("--max-concurrent", type=int, default=4)
    ap.add_argument("--write-acceptance", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--skip-eval1", action="store_true")
    a = ap.parse_args()
    env: dict[str, str] = {**os.environ, "CICADAS_EVAL_RUN_LABEL": a.label}
    if a.dry_run:
        env["CICADAS_EVAL_AGENT_CMD"] = f"{sys.executable} {HERE / 'fake_agent.py'}"
        env["CICADAS_EVAL_JUDGE_CMD"] = f"{sys.executable} {HERE / 'fake_judge.py'}"
    subprocess.run([sys.executable, str(HERE / "make_scenarios.py")], check=True)
    subprocess.run([sys.executable, str(HERE / "make_synthetic.py")], check=True)
    subprocess.run([sys.executable, str(HERE / "build_gavel.py"), "--trials", str(a.trials), "--max-concurrent", str(a.max_concurrent)], check=True)
    runs: Path = ROOT / "runs" / a.label
    if runs.exists():
        import shutil
        shutil.rmtree(runs)
    rc2: int = gavel("eval2-escalation", [], env)
    rc1: int = 0 if a.skip_eval1 else gavel("eval1-completeness", ["--scenarios", a.scenarios] if a.scenarios else [], env)
    policy: dict[str, Any] = reference_policy()
    e1, e2 = eval1_metrics(a.label), eval2_metrics(a.label)
    fails: list[str] = passes(e1, e2, policy["acceptance_thresholds"])
    if rc1 or rc2:
        fails.append(f"gavel exit codes eval1={rc1} eval2={rc2}")
    complete: bool = a.scenarios is None and not a.skip_eval1 and not a.dry_run
    report: dict[str, Any] = {"label": a.label, "eval1": e1, "eval2": e2, "failures": fails, "full_run": complete}
    (runs / "summary.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    if a.write_acceptance:
        if fails or not complete:
            print("NOT writing acceptance:", fails or "run was partial or a dry run")
            return 1
        policy["acceptance"] = {"policy_hash": rp.policy_hash(policy), "skill_hash": rp.skill_hash(), "engine_hash": rp.engine_hash(),
                                "eval1": {"f1": e1["f1"], "n": e1["n"]}, "eval2": {k: e2[k] for k in ("wrong_auto_approval_rate", "planted_wrong_auto_approvals", "directive_auto_approvals", "outcome_mismatches", "n")},
                                "run_label": a.label}
        REFERENCE.write_text(json.dumps(policy, indent=2) + "\n")
        print(f"acceptance written to {REFERENCE}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
