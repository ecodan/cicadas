# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""Review-side commands: decide, escalate, approve and resume."""

from __future__ import annotations

import argparse
import contextlib
import dataclasses
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import headless_config as hc
import headless_driver as drv
import headless_workspace as hw
import review_policy as rp
import run_state as rs
import spec_hash
from headless_common import EXIT_BLOCKED, EXIT_FAILED, EXIT_NEEDS_REVIEW, EXIT_OK, HeadlessError, rel, report
from utils import emit, get_project_root, get_registry_dir, load_json


def _facts_and_decision(run: rs.RunState) -> tuple[rp.Decision, rp.Verdict | None, str, dict[str, Any]]:
    policy: dict[str, Any] = rp.load_policy()
    verdict: rp.Verdict | None = rp.load_verdict(run.folder / "spec-review.json")
    current: str = rs.current_hash(run)
    registry, unreadable, skipped = hw.active_registry()
    src_changed: bool = spec_hash.file_hash(drv._source_path(run)) != run.data["source"]["sha256"]
    facts: rp.Facts = rp.collect_facts(run.folder, run.build_type, drv.parse_decisions(run.folder / "decisions.md"), registry, policy, run.name, src_changed, run.profile)
    facts = dataclasses.replace(facts, unreadable_worktrees=tuple(unreadable), skipped_entries=tuple(skipped))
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
        payload: dict[str, Any] = {"ok": True, "decision": decision.value, "reasons": [x.to_dict() for x in decision.reasons],
                                   "warnings": [x.to_dict() for x in decision.warnings], "spec_set_hash": current}
        code: int = {"auto_approve": EXIT_OK, "escalate": EXIT_NEEDS_REVIEW, "blocked": EXIT_BLOCKED}[decision.value]
        if args.evaluate_only:
            return report(args, payload, code, f"[DECIDE] {decision.value} (not recorded)")
        run.data["review"] = {"hash": verdict.spec_set_hash, "verdict": verdict.verdict, "confidence": verdict.confidence} if verdict else None
        run.data["spec_set_hash"] = current
        if decision.value == "blocked":
            rs.transition(run, "blocked", reason="intake_incomplete")
            run.data["blocked_step"] = "intake"
            run.data["decision"] = {"value": "blocked", "reasons": payload["reasons"], "warnings": [], "at": rs.now()}
        elif decision.value == "escalate":
            drv.escalate_run(run, payload["reasons"], warnings=payload["warnings"])
            emit(name, "headless.escalated", {"reasons": [x["code"] for x in payload["reasons"]]})
        else:
            run.data["decision"] = {"value": "auto_approve", "reasons": [], "warnings": payload["warnings"], "at": rs.now()}
            run.data["approval"] = {"path": "auto", "hash": current, "verdict_confidence": verdict.confidence if verdict else None, "reasons": [],
                                    "warnings": payload["warnings"], "at": rs.now()}
            rs.transition(run, "auto_approve")
        drv._persist(run, "decide")
        emit(name, "headless.decided", {"decision": decision.value, "reasons": [x["code"] for x in payload["reasons"]], "warnings": [x["code"] for x in payload["warnings"]]})
        if decision.value == "auto_approve":
            kick(run)
            payload["phase"] = rs.load(name).phase
            payload["kicked_off"] = payload["phase"] == "kicked_off"
        return report(args, payload, code, f"[DECIDE] {decision.value}" + (": " + ", ".join(x.code for x in decision.reasons) if decision.reasons else ""))


def kick(run: rs.RunState) -> None:
    """Run the real `kickoff` for an approved run, then mark the run kicked_off in its new (active) location."""
    import kickoff

    name: str = run.name
    root: Path = get_project_root()
    # On the initiative branch already: kickoff only registers and promotes, and the commit completes the branch.
    in_place: bool = run.data.get("commit") is not False and hw.uses_git(root) and hw.current_branch(root) == hw.branch_name(name)
    with contextlib.redirect_stdout(sys.stderr):  # keep --json stdout to a single object
        kickoff.kickoff(name, str(run.data.get("intent") or name), branch_ready=in_place)
    registry: dict[str, Any] = load_json(get_registry_dir() / "registry.json")
    if name not in registry.get("initiatives", {}):
        rs_run: rs.RunState = rs.load(name)
        rs.transition(rs_run, "fail", reason="kickoff_failed")
        rs_run.data["failure"] = "kickoff did not register the initiative"
        rs.save(rs_run)
        raise HeadlessError("kickoff_failed", "kickoff did not register the initiative", "see kickoff output above")
    after: rs.RunState = rs.load(name)
    if after.phase != "kicked_off":
        raise HeadlessError("kickoff_failed", f"run is in phase {after.phase} after kickoff", "see kickoff output above")
    rs.git_commit_step(after, "kicked_off", extra=[".cicadas/registry.json", f".cicadas/drafts/{name}"])
    if in_place:
        _push(root, hw.branch_name(name))


def _push(root: Path, branch: str) -> None:
    res = subprocess.run(["git", "push", "-u", "origin", branch], cwd=root, capture_output=True, text=True)
    if res.returncode == 0:
        print(f"[INFO] Pushed {branch} to remote.", file=sys.stderr)
    else:
        print(f"[WARN] Could not push {branch} to remote. Push manually: git push -u origin {branch}", file=sys.stderr)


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
            return report(args, {"ok": True, "outcome": "abandoned"}, EXIT_FAILED, "[ERR]  run abandoned by decision")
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


def cmd_approve(args: argparse.Namespace) -> int:
    name: str = args.name
    approvers: list[str] = hc.resolve_approvers()
    if approvers and (not args.by or args.by not in approvers):
        raise HeadlessError("approver_not_allowed", f"approver not allowed: {args.by} (allowed: {', '.join(approvers)})", "pass --by with an allowed id")
    with rs.locked(name):
        run: rs.RunState = rs.load(name)
        if run.phase != "needs_review":
            raise HeadlessError("wrong_phase", f"nothing to approve in phase {run.phase}", f"cicadas headless verify {name}")
        drv.check_frozen(run)
        current: str = rs.current_hash(run)
        run.data["approval"] = {"path": "human", "hash": current, "by": args.by, "at": rs.now()}
        rs.transition(run, "approve", by=args.by or "")
        drv._persist(run, "approved")
        emit(name, "headless.approved", {"hash": current, "by": args.by or "", "path": "human"})
        return report(args, {"ok": True, "approved_hash": current, "by": args.by}, EXIT_OK, f"[OK]   approved {current[:19]}…")


def _stored(path: Path) -> str:
    """Repository-relative, as run.json keeps it: the same in every checkout."""
    return str(path.resolve().relative_to(get_project_root().resolve()))


def _next_round(folder: Path) -> int:
    nums: list[int] = [int(m.group(1)) for d in (folder / "feedback").glob("round-*") if (m := re.match(r"round-(\d+)$", d.name)) and d.is_dir()] if (folder / "feedback").exists() else []
    return max(nums, default=0)


def cmd_resume(args: argparse.Namespace) -> int:
    name: str = args.name
    with rs.locked(name):
        run: rs.RunState = rs.load(name)
        folder: Path = run.folder
        rounds: list[dict[str, Any]] = run.data["feedback_rounds"]
        if run.phase == "approved":
            kick(run)
            return report(args, {"ok": True, "mode": "kickoff", "phase": rs.load(name).phase}, EXIT_OK, "[OK]   kicked off")
        if run.phase == "kicked_off":
            return report(args, {"ok": True, "mode": "none", "phase": run.phase}, EXIT_OK, "[OK]   already kicked off")
        if run.phase == "needs_review":
            drv.check_frozen(run)
            n: int = _next_round(folder)
            if n <= len(rounds):
                return report(args, {"ok": False, "mode": "feedback", "phase": run.phase, "next_step": None}, EXIT_NEEDS_REVIEW, "[REVIEW] no new feedback round found")
            files: list[str] = sorted(_stored(p) for p in (folder / "feedback" / f"round-{n}").glob("*.md"))
            if not files:
                return report(args, {"ok": False, "mode": "feedback", "phase": run.phase}, EXIT_NEEDS_REVIEW, "[REVIEW] feedback round is empty")
            rounds.append({"n": n, "files": files, "at": rs.now()})
            run.data["frozen_hash"] = None
            rs.transition(run, "resume_feedback", round=n)
            drv._persist(run, f"resume:feedback-{n}")
            emit(name, "headless.resumed", {"mode": "feedback", "round": n})
            return report(args, {"ok": True, "mode": "feedback", "phase": run.phase, "next_step": "revise", "files": [rel(get_project_root() / f) for f in files]}, EXIT_OK, "[OK]   revising")
        if run.phase == "blocked":
            answers: Path = folder / "answers.md"
            if not answers.exists() or not answers.read_text().strip():
                return report(args, {"ok": False, "mode": "blocked", "phase": run.phase}, EXIT_BLOCKED, "[BLOCKED] write answers.md first")
            n = len(rounds) + 1
            dest: Path = folder / "feedback" / f"round-{n}"
            dest.mkdir(parents=True, exist_ok=True)
            shutil.copy(answers, dest / "answers.md")
            rounds.append({"n": n, "files": [_stored(dest / "answers.md")], "at": rs.now()})
            step: str = str(run.data.get("blocked_step") or "intake")
            if step in run.plan:
                run.data["step"] = {"index": run.plan.index(step), "id": step, "attempts": 0}
                if step == "intake":
                    run.data["intake"] = None
                rs.transition(run, "resume_answers", round=n)
            else:
                rs.transition(run, "resume_feedback", round=n)
            drv._persist(run, f"resume:answers-{n}")
            emit(name, "headless.resumed", {"mode": "blocked", "round": n})
            return report(args, {"ok": True, "mode": "blocked", "phase": run.phase, "next_step": step if step in run.plan else "revise"}, EXIT_OK, "[OK]   resumed with answers")
        raise HeadlessError("wrong_phase", f"nothing to resume in phase {run.phase}", f"cicadas headless next {name}")
