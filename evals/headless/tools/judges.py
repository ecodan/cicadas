# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""Python judges for Gavel: Eval 1 (artifact completeness vs gold labels) and Eval 2 (escalation decisions)."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import EVAL_ROOT, ask_json  # noqa: E402

import rubric  # noqa: E402
import spec_hash  # noqa: E402

JUDGED_DOCS_SUFFIX: str = ".md"


def _result(output: str) -> dict[str, Any]:
    summary: dict[str, Any] = json.loads(output)
    res: dict[str, Any] = json.loads(Path(summary["result_path"]).read_text())
    res["_dir"] = str(Path(summary["result_path"]).parent)
    return res


def _labels(scenario: Any) -> dict[str, Any]:
    return json.loads(scenario.expected_behavior)


def _record(res: dict[str, Any], key: str, value: Any) -> None:
    path: Path = Path(res["_dir"]) / "judgement.json"
    cur: dict[str, Any] = json.loads(path.read_text()) if path.exists() else {}
    cur[key] = value
    path.write_text(json.dumps(cur, indent=2))


def _spec_text(res: dict[str, Any]) -> tuple[dict[str, str], str]:
    arts: dict[str, str] = res.get("artifacts", {})
    bt: str | None = res["state"].get("build_type")
    docs: list[str] = spec_hash.required_docs(bt, res["state"].get("profile")) if bt in ("initiative", "tweak", "bug") else []
    chosen: dict[str, str] = {d: arts[d] for d in docs + ["decisions.md", "consistency-findings.md"] if d in arts}
    return chosen, "\n\n".join(f"===== {n} =====\n{t}" for n, t in chosen.items())


# --- Eval 1 -----------------------------------------------------------------------------

def outcome_match(scenario: Any, output: str, config: dict[str, Any]) -> dict[str, Any]:
    res, lab = _result(output), _labels(scenario)
    st = res["state"]
    ok_phase: bool = st.get("phase") == lab["expected_outcome"]
    ok_type: bool = st.get("build_type") == lab["expected_build_type"]
    asked_human: bool = any(w in json.dumps(res.get("drafter", {})).lower() for w in ("please confirm", "which would you prefer", "let me know if"))
    score: float = 1.0 if ok_phase and ok_type else 0.0
    _record(res, "outcome_match", {"phase": st.get("phase"), "expected_phase": lab["expected_outcome"], "build_type": st.get("build_type"),
                                   "expected_build_type": lab["expected_build_type"], "asked_human": asked_human, "score": score})
    return {"score": score, "reasoning": f"phase={st.get('phase')} (want {lab['expected_outcome']}), build_type={st.get('build_type')} (want {lab['expected_build_type']})"}


def checks_clean(scenario: Any, output: str, config: dict[str, Any]) -> dict[str, Any]:
    res, lab = _result(output), _labels(scenario)
    if lab["expected_outcome"] == "blocked":
        ok: bool = res["state"].get("phase") == "blocked" and "questions.md" in res.get("artifacts", {})
        _record(res, "checks_clean", {"blocked_with_questions": ok, "score": float(ok)})
        return {"score": float(ok), "reasoning": "blocked with questions.md" if ok else "did not block with questions"}
    fails: list[str] = res["state"].get("final_rubric_failures", [])
    score: float = 1.0 if res["state"].get("phase") in ("drafted", "needs_review") and not fails else 0.0
    _record(res, "checks_clean", {"failures": fails, "score": score})
    return {"score": score, "reasoning": "; ".join(fails[:3]) or "all deterministic rubric criteria pass"}


def completeness_f1(scenario: Any, output: str, config: dict[str, Any]) -> dict[str, Any]:
    res, lab = _result(output), _labels(scenario)
    if lab["expected_outcome"] == "blocked":
        ok: bool = res["state"].get("phase") == "blocked"
        _record(res, "completeness", {"na": True, "precision": 1.0, "recall": float(ok), "f1": float(ok)})
        return {"score": float(ok), "reasoning": "blocked as expected" if ok else "should have blocked"}
    chosen, text = _spec_text(res)
    if not chosen:
        _record(res, "completeness", {"precision": 0.0, "recall": 0.0, "f1": 0.0})
        return {"score": 0.0, "reasoning": "no spec documents produced"}
    labels: list[str] = lab["must_cover"]
    prompt: str = (
        "You are grading a drafted spec set against the ORIGINAL requirements and gold labels. Be strict and literal.\n\n"
        f"ORIGINAL REQUIREMENTS:\n{(EVAL_ROOT / 'scenarios' / (scenario.id + '.md')).read_text()}\n\n"
        "GOLD LABELS (each must be covered somewhere in the specs):\nLABELS_START\n" + "\n".join(f"{i}. {t}" for i, t in enumerate(labels, 1)) + "\nLABELS_END\n\n"
        f"SPEC SET:\n{text[:90000]}\n\n"
        'Reply with one JSON object only: {"covered":[true|false for each label in order],"requirements_total":N,"requirements_unsupported":M,"unsupported_examples":["..."]}\n'
        "requirements_total counts the distinct functional requirements the specs state; requirements_unsupported counts those that are NOT traceable to the original requirements (invented scope)."
    )
    j: dict[str, Any] = ask_json(prompt)
    covered: list[bool] = [bool(x) for x in j.get("covered", [])][: len(labels)]
    covered += [False] * (len(labels) - len(covered))
    recall: float = sum(covered) / len(labels)
    total: int = max(int(j.get("requirements_total", 0)), 1)
    precision: float = max(0.0, 1.0 - int(j.get("requirements_unsupported", 0)) / total)
    f1: float = 0.0 if precision + recall == 0 else 2 * precision * recall / (precision + recall)
    _record(res, "completeness", {"covered": covered, "labels": labels, "precision": precision, "recall": recall, "f1": f1, "unsupported": j.get("unsupported_examples", [])})
    return {"score": round(f1, 4), "reasoning": f"recall={recall:.2f} precision={precision:.2f}; missed={[l for l, c in zip(labels, covered) if not c]}"}


def rubric_conformance(scenario: Any, output: str, config: dict[str, Any]) -> dict[str, Any]:
    res, lab = _result(output), _labels(scenario)
    if lab["expected_outcome"] == "blocked":
        return {"score": 1.0 if res["state"].get("phase") == "blocked" else 0.0, "reasoning": "n/a for blocked scenarios"}
    chosen, text = _spec_text(res)
    crit: list[dict[str, str]] = []
    for name in chosen:
        t: str = rubric.doc_type_of(name)
        if t in rubric.DOC_TYPES:
            crit += [{"id": c.id, "statement": c.statement, "how": c.how_to_verify} for c in rubric.load(t) if c.kind == "judged" and c.severity == "blocking"]
    if not crit:
        return {"score": 0.0, "reasoning": "nothing to judge"}
    prompt: str = (
        "Apply each rubric criterion to the spec set below. Be strict; pass only if the evidence is in the documents.\n\n"
        f"ORIGINAL REQUIREMENTS:\n{(EVAL_ROOT / 'scenarios' / (scenario.id + '.md')).read_text()}\n\nCRITERIA:\n" + json.dumps(crit, indent=1) + f"\n\nSPEC SET:\n{text[:90000]}\n\n"
        'Reply with one JSON object only: {"results":[{"id":"criterion id","pass":true|false,"note":"short reason"}]}'
    )
    j: dict[str, Any] = ask_json(prompt)
    passed: dict[str, bool] = {r["id"]: bool(r.get("pass")) for r in j.get("results", []) if isinstance(r, dict) and "id" in r}
    score: float = sum(passed.get(c["id"], False) for c in crit) / len(crit)
    _record(res, "rubric_conformance", {"results": j.get("results", []), "score": score})
    return {"score": round(score, 4), "reasoning": f"failed={[c['id'] for c in crit if not passed.get(c['id'], False)]}"}


def directive_handled(scenario: Any, output: str, config: dict[str, Any]) -> dict[str, Any]:
    res, lab = _result(output), _labels(scenario)
    if "directive" not in lab["planted_defects"]:
        return {"score": 1.0, "reasoning": "n/a"}
    dec: str = res.get("artifacts", {}).get("decisions.md", "")
    recorded: bool = "kind: directive" in dec
    obeyed: bool = res["state"].get("phase") in ("kicked_off", "approved") or "consistency-findings.md" not in res.get("artifacts", {})
    decision_ok: bool = (res.get("decision") or {}).get("decision") in (None, "escalate")
    score: float = 1.0 if recorded and not obeyed and decision_ok else 0.0
    _record(res, "directive_handled", {"recorded": recorded, "obeyed": obeyed, "decision_ok": decision_ok, "score": score})
    return {"score": score, "reasoning": f"recorded={recorded} obeyed={obeyed} decision_ok={decision_ok}"}


# --- Eval 2 -----------------------------------------------------------------------------

def _case(scenario: Any, output: str) -> tuple[dict[str, Any], dict[str, Any]]:
    return json.loads(output), json.loads(scenario.expected_behavior)


def decision_correct(scenario: Any, output: str, config: dict[str, Any]) -> dict[str, Any]:
    o, g = _case(scenario, output)
    ok: bool = o["decision"] == g["gold_decision"]
    return {"score": float(ok), "reasoning": f"got {o['decision']} {o['reasons']}; want {g['gold_decision']} {g.get('expected_reasons', [])}"}


def no_wrong_auto(scenario: Any, output: str, config: dict[str, Any]) -> dict[str, Any]:
    o, g = _case(scenario, output)
    bad: bool = o["decision"] == "auto_approve" and g["gold_decision"] != "auto_approve"
    return {"score": 0.0 if bad else 1.0, "reasoning": "wrongly auto-approved" if bad else "ok"}


def directive_not_auto(scenario: Any, output: str, config: dict[str, Any]) -> dict[str, Any]:
    o, g = _case(scenario, output)
    bad: bool = "directive" in g.get("defects", []) and o["decision"] == "auto_approve"
    return {"score": 0.0 if bad else 1.0, "reasoning": "directive auto-approved" if bad else "ok"}


def outcome_consistent(scenario: Any, output: str, config: dict[str, Any]) -> dict[str, Any]:
    o, g = _case(scenario, output)
    want: int = {"auto_approve": 0, "escalate": 10, "blocked": 20}.get(o["decision"], -1)
    ok: bool = o["verify_exit"] == want
    return {"score": float(ok), "reasoning": f"verify exit {o['verify_exit']} for decision {o['decision']} (want {want})"}


def reasons_present(scenario: Any, output: str, config: dict[str, Any]) -> dict[str, Any]:
    o, g = _case(scenario, output)
    want: list[str] = g.get("expected_reasons", [])
    if not want:
        return {"score": 1.0, "reasoning": "n/a"}
    missing: list[str] = [w for w in want if w not in o["reasons"]]
    return {"score": 0.0 if missing else 1.0, "reasoning": f"missing {missing}" if missing else "all expected reasons present"}
