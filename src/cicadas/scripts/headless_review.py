# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""Review-side commands: decide, escalate, acceptance-hashes (and, later, approve/resume)."""

from __future__ import annotations

import argparse
from typing import Any

import headless_driver as drv
import review_policy as rp
import run_state as rs
import spec_hash
from headless_common import EXIT_BLOCKED, EXIT_NEEDS_REVIEW, EXIT_OK, HeadlessError, rel, report
from utils import emit, get_registry_dir, load_json


def _facts_and_decision(run: rs.RunState) -> tuple[rp.Decision, rp.Verdict | None, str, dict[str, Any]]:
    policy: dict[str, Any] = rp.load_policy()
    verdict: rp.Verdict | None = rp.load_verdict(run.folder / "spec-review.json")
    current: str = rs.current_hash(run)
    registry: dict[str, Any] = load_json(get_registry_dir() / "registry.json")
    src_changed: bool = spec_hash.file_hash(drv._source_path(run)) != run.data["source"]["sha256"]
    facts: rp.Facts = rp.collect_facts(run.folder, run.build_type, drv.parse_decisions(run.folder / "decisions.md"), registry, policy, run.name, src_changed)
    return rp.decide(facts, verdict, policy, run.data, current), verdict, current, policy


def cmd_decide(args: argparse.Namespace) -> int:
    name: str = args.name
    with rs.locked(name):
        run: rs.RunState = rs.load(name)
        drv.check_frozen(run)
        if run.phase not in ("drafted", "needs_review"):
            raise HeadlessError("wrong_phase", f"nothing to decide in phase {run.phase}", f"cicadas headless next {name}")
        if run.phase == "needs_review" and not args.evaluate_only:
            raise HeadlessError("wrong_phase", "run is already awaiting review", f"cicadas headless approve {name}")
        decision, verdict, current, _ = _facts_and_decision(run)
        payload: dict[str, Any] = {"ok": True, "decision": decision.value, "reasons": [x.to_dict() for x in decision.reasons], "spec_set_hash": current}
        code: int = {"auto_approve": EXIT_OK, "escalate": EXIT_NEEDS_REVIEW, "blocked": EXIT_BLOCKED}[decision.value]
        if args.evaluate_only:
            return report(args, payload, code, f"[DECIDE] {decision.value} (not recorded)")
        run.data["review"] = {"hash": verdict.spec_set_hash, "verdict": verdict.verdict, "confidence": verdict.confidence} if verdict else None
        run.data["spec_set_hash"] = current
        if decision.value == "blocked":
            rs.transition(run, "blocked", reason="intake_incomplete")
            run.data["blocked_step"] = "intake"
            run.data["decision"] = {"value": "blocked", "reasons": payload["reasons"], "at": rs.now()}
        elif decision.value == "escalate":
            drv.escalate_run(run, payload["reasons"])
            emit(name, "headless.escalated", {"reasons": [x["code"] for x in payload["reasons"]]})
        else:
            run.data["decision"] = {"value": "auto_approve", "reasons": [], "at": rs.now()}
            run.data["approval"] = {"path": "auto", "hash": current, "verdict_confidence": verdict.confidence if verdict else None, "reasons": [], "at": rs.now()}
            rs.transition(run, "auto_approve")
        drv._persist(run, "decide")
        emit(name, "headless.decided", {"decision": decision.value, "reasons": [x["code"] for x in payload["reasons"]]})
        if decision.value == "auto_approve":
            kick(run)
            payload["phase"] = rs.load(name).phase
            payload["kicked_off"] = payload["phase"] == "kicked_off"
        return report(args, payload, code, f"[DECIDE] {decision.value}" + (": " + ", ".join(x.code for x in decision.reasons) if decision.reasons else ""))


def kick(run: rs.RunState) -> None:
    """Run the real `kickoff` for an approved run, then mark the run kicked_off in its new (active) location."""
    import kickoff

    name: str = run.name
    kickoff.kickoff(name, str(run.data.get("intent") or name))
    registry: dict[str, Any] = load_json(get_registry_dir() / "registry.json")
    if name not in registry.get("initiatives", {}):
        rs_run: rs.RunState = rs.load(name)
        rs.transition(rs_run, "fail", reason="kickoff_failed")
        rs_run.data["failure"] = "kickoff did not register the initiative"
        rs.save(rs_run)
        raise HeadlessError("kickoff_failed", "kickoff did not register the initiative", "see kickoff output above")
    after: rs.RunState = rs.load(name)
    rs.transition(after, "kicked_off")
    after.data["outcome"] = "approved"
    rs.save(after)
    rs.git_commit_step(after, "kicked_off", extra=[".cicadas/registry.json", f".cicadas/drafts/{name}"])


def cmd_escalate(args: argparse.Namespace) -> int:
    name: str = args.name
    with rs.locked(name):
        run: rs.RunState = rs.load(name)
        if args.abandon:
            if run.phase not in ("needs_review", "blocked"):
                raise HeadlessError("wrong_phase", f"cannot abandon from phase {run.phase}", f"cicadas headless verify {name}")
            rs.transition(run, "abandon", reason=args.reason)
            run.data["outcome"] = "abandoned"
            drv._persist(run, "abandoned")
            emit(name, "headless.abandoned", {"reason": args.reason})
            return report(args, {"ok": True, "outcome": "abandoned"}, EXIT_OK, "[OK]   run abandoned")
        if run.phase not in ("drafting", "drafted", "revising"):
            raise HeadlessError("wrong_phase", f"cannot escalate from phase {run.phase}", f"cicadas headless verify {name}")
        if args.blocked:
            step: str = run.step_id if run.phase == "drafting" else run.phase
            rs.transition(run, "blocked", reason=args.reason)
            run.data["blocked_step"] = step
            (run.folder / "questions.md").write_text(f"# Questions\n\n- {args.reason}\n\nAnswer in `answers.md`, then run `headless resume {name}`.\n")
            drv._persist(run, "blocked")
            emit(name, "headless.escalated", {"blocked": True, "reason": args.reason})
            return report(args, {"ok": True, "outcome": "blocked", "path": rel(run.folder / "questions.md")}, EXIT_BLOCKED, "[BLOCKED] questions written")
        drv.escalate_run(run, [{"code": "escalation_requested", "detail": args.reason}])
        drv._persist(run, "escalated")
        emit(name, "headless.escalated", {"reason": args.reason})
        return report(args, {"ok": True, "outcome": "needs_review", "path": rel(run.folder / "escalation.md")}, EXIT_NEEDS_REVIEW, "[REVIEW] escalated")


def cmd_acceptance_hashes(args: argparse.Namespace) -> int:
    policy: dict[str, Any] = rp.load_policy()
    payload: dict[str, Any] = {"ok": True, "policy_hash": rp.policy_hash(policy), "skill_hash": rp.skill_hash(), "engine_hash": rp.engine_hash()}
    return report(args, payload, EXIT_OK, "\n".join(f"{k}: {v}" for k, v in payload.items() if k.endswith("hash")))

