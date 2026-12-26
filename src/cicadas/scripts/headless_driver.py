# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""Driver commands: start, next, check, scope, verify."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

import headless_workspace as hw
import rubric
import run_state as rs
import spec_hash
from headless_common import (
    EXIT_BLOCKED,
    EXIT_CHECK_FAILED,
    EXIT_FAILED,
    EXIT_NEEDS_REVIEW,
    EXIT_OK,
    SKILL_DIR,
    HeadlessError,
    rel,
    report,
    resolve_source,
)
from headless_config import load_presets, spec_folder, validate_presets
from utils import emit, get_project_root

MODULE_FOR_DOC: dict[str, str] = {
    "prd.md": "clarify.md", "technical-brief.md": "clarify.md", "ux.md": "ux.md", "operator-experience.md": "ux.md",
    "tech-design.md": "tech-design.md", "approach.md": "approach.md", "tasks.md": "tasks.md",
    "tweaklet.md": "tweak.md", "buglet.md": "bug-fix.md",
}
DEFAULT_MAX_ATTEMPTS: int = 3
DECISION_LINE: re.Pattern[str] = re.compile(r"^-\s*kind:\s*(assumption|scope|dependency|migration|directive|other)\s*(?:[—:|-]+\s*(.+))?$")


def build_plan(build_type: str, profile: str | None) -> list[str]:
    if build_type == "auto":
        return ["intake", "scope"]
    docs: list[str] = spec_hash.required_docs(build_type, profile)
    plan: list[str] = ["intake"] + [f"draft:{d}" for d in docs]
    if build_type == "initiative":
        plan.append("consistency")
    return plan


def first_heading(text: str) -> str:
    for line in text.splitlines():
        if line.startswith("#"):
            return line.lstrip("# ").strip()
    return text.strip().splitlines()[0][:80] if text.strip() else ""


def decisions_errors(path: Path) -> list[str]:
    """Validate decisions.md: heading present, every bullet is `- kind: <kind> — text` or `- none`."""
    if not path.exists():
        return ["decisions.md is missing; create it from templates/decisions.md"]
    body: str | None = rubric.section(path.read_text(), "Decisions", level=1)
    if body is None:
        return ["decisions.md has no `# Decisions` heading"]
    errs: list[str] = []
    for line in body.splitlines():
        if line.startswith("-") and line.strip() != "- none" and not DECISION_LINE.match(line.strip()):
            errs.append(f"malformed decision entry: {line.strip()[:70]}")
    return errs


def parse_decisions(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    body: str = rubric.section(path.read_text(), "Decisions", level=1) or ""
    out: list[dict[str, str]] = []
    for line in body.splitlines():
        m = DECISION_LINE.match(line.strip())
        if m:
            out.append({"kind": m.group(1), "text": (m.group(2) or "").strip()})
    return out


def _source_path(run: rs.RunState) -> Path:
    return resolve_source(run.folder, run.data["source"]["path"])


def _refs(run: rs.RunState) -> list[str]:
    """Reference inputs as usable paths; one that is not a file in the repository is returned as given."""
    out: list[str] = []
    for ref in run.data["source"].get("references", []):
        try:
            out.append(rel(resolve_source(run.folder, str(ref))))
        except HeadlessError:
            out.append(str(ref))
    return out


def check_frozen(run: rs.RunState) -> None:
    """While needs_review the specs are frozen; detect modification by hash."""
    frozen: str | None = run.data.get("frozen_hash")
    if run.phase == "needs_review" and frozen and rs.current_hash(run) != frozen:
        raise HeadlessError("spec_frozen_modified", "specs changed while awaiting review", "restore the files, or `headless resume` after feedback")


def _step_checks(step: str) -> list[str]:
    if step == "intake":
        return [c.id for c in rubric.load("requirements-intake")]
    if step.startswith("draft:"):
        t: str = rubric.doc_type_of(step[6:])
        return [c.id for c in rubric.load(t) if c.kind == "deterministic"]
    return []


def intake_schema(run: rs.RunState) -> dict[str, Any]:
    """The exact intake.json shape `check` accepts, with one entry per rubric criterion."""
    return {"schema_version": 1, "source_hash": run.data["source"]["sha256"], "met": "true only if every blocking criterion passes",
            "criteria": [{"id": c.id, "severity": "blocking", "pass": "true|false", "note": "short evidence", "question": "required only when pass is false"}
                         for c in rubric.load("requirements-intake")]}


def step_payload(run: rs.RunState) -> dict[str, Any]:
    step: str = run.step_id
    folder: Path = run.folder
    inputs: list[str] = [rel(_source_path(run))] + _refs(run)
    for extra in ("answers.md",):
        if (folder / extra).exists():
            inputs.append(rel(folder / extra))
    out: dict[str, Any] = {"step": step, "attempts": run.data["step"]["attempts"], "phase": run.phase}
    if step == "intake":
        out |= {"document": "intake.json", "output_path": rel(folder / "intake.json"), "instructions": rel(rubric.rubric_path("requirements-intake")),
                "inputs": inputs, "checks": _step_checks(step),
                "source_sha256": run.data["source"]["sha256"], "schema": intake_schema(run),
                "note": "Apply every criterion to the source; write intake.json exactly in the shape given in `schema`, then run `headless check`."}
    elif step == "scope":
        out |= {"document": None, "inputs": inputs, "note": "Decide the build type, then run `headless scope --type T --reason ...`."}
    elif step.startswith("draft:"):
        doc: str = step[6:]
        prior: list[str] = [rel(folder / d) for d in spec_hash.required_docs(run.build_type, run.profile) if d != doc and (folder / d).exists()]
        out |= {"document": doc, "output_path": rel(folder / doc), "template": rel(SKILL_DIR / "templates" / doc),
                "instructions": rel(SKILL_DIR / "emergence" / MODULE_FOR_DOC[doc]), "rubric": rel(rubric.rubric_path(rubric.doc_type_of(doc))),
                "inputs": inputs + prior + ([rel(folder / "decisions.md")] if (folder / "decisions.md").exists() else []),
                "decisions_path": rel(folder / "decisions.md"), "decisions_template": rel(SKILL_DIR / "templates" / "decisions.md"),
                "checks": _step_checks(step)}
        if run.build_type in ("tweak", "bug"):
            out["note"] = ("Before drafting: if the change renames a stored field, alters the file layout, needs compatibility handling for existing data, "
                           "adds a dependency or touches architecture, run `headless scope --type initiative --reason ...` instead of drafting this document.")
    elif step == "consistency":
        out |= {"document": "consistency-findings.md", "output_path": rel(folder / "consistency-findings.md"),
                "instructions": rel(SKILL_DIR / "emergence" / "consistency-check.md"), "template": rel(SKILL_DIR / "templates" / "consistency-findings.md"),
                "rubric": rel(rubric.rubric_path("consistency-findings")), "inputs": [rel(folder / d) for d in spec_hash.required_docs(run.build_type, run.profile) if (folder / d).exists()]}
    return out


def _persist(run: rs.RunState, label: str) -> None:
    rs.git_preflight(run)
    rs.save(run)
    rs.git_commit_step(run, label)


def _failures_json(fails: list[rubric.Failure]) -> list[dict[str, str]]:
    return [f.to_dict() for f in fails]


# --- start -----------------------------------------------------------------------------

def _start_checks(name: str, restart: bool) -> tuple[Path, dict[str, Any], Path, str]:
    """Everything `start` can refuse, without writing: (run folder, presets, source file, source text)."""
    folder: Path = spec_folder(name)
    presets: dict[str, Any] = load_presets(name)
    validate_presets(presets)
    if presets.get("headless") is not True:
        raise HeadlessError("invalid_preset", "headless must be true", f"cicadas headless configure {name} headless=true build_type=initiative requirements=FILE")
    if not presets.get("build_type") or not presets.get("requirements"):
        raise HeadlessError("invalid_preset", "build_type and requirements are required", f"cicadas headless configure {name} build_type=initiative requirements=FILE")
    if (folder / "run.json").exists():
        try:
            old: rs.RunState | None = rs.load(name)
        except rs.RunStateError:
            if not restart:
                raise
            old = None
        if old is not None and old.phase == "kicked_off":
            raise HeadlessError("already_kicked_off", f"{name} is already kicked off", "nothing to do")
        if old is not None and old.phase not in rs.TERMINAL:
            raise HeadlessError("run_live", f"a run is live in phase {old.phase}", f"cicadas headless resume {name}")
        if not restart:
            raise HeadlessError("run_failed", "a previous run ended; use --restart", f"cicadas headless start {name} --restart")
    src: Path = resolve_source(folder, str(presets["requirements"]))
    text: str = src.read_text()
    if not text.strip():
        raise HeadlessError("source_empty", "requirements source is empty", "write the requirements first")
    return folder, presets, src, text


def cmd_start(args: argparse.Namespace) -> int:
    name: str = args.name
    if not hw.settled():
        _, presets, _, _ = _start_checks(name, args.restart)
        root: Path = get_project_root()
        if presets.get("commit", True) and hw.uses_git(root) and hw.current_branch(root) != hw.branch_name(name):
            hw.open_workspace(name)
    with rs.locked(name):
        folder, presets, src, text = _start_checks(name, args.restart)
        existing: Path = folder / "run.json"
        if existing.exists():
            n: int = len(list(folder.glob("run.failed.*.json"))) + 1
            existing.rename(folder / f"run.failed.{n}.json")
        if args.restart:
            print(f"[INFO] requirements: {src}", file=sys.stderr)
        profile: str | None = presets.get("initiative_profile") or ("product" if presets["build_type"] in ("initiative", "auto") else None)
        run = rs.RunState(name, {
            "schema_version": rs.SCHEMA_VERSION, "run_id": rs.new_run_id(), "name": name, "build_type": presets["build_type"],
            "initiative_profile": profile, "intent": presets.get("intent") or first_heading(text),
            "source": {"path": str(presets["requirements"]), "sha256": spec_hash.file_hash(src), "references": list(presets.get("references", []))},
            "phase": "configured", "step": {"index": 0, "id": "intake", "attempts": 0}, "plan": build_plan(presets["build_type"], profile),
            "intake": None, "frozen_hash": None, "spec_set_hash": None, "review": None, "decision": None, "escalated_once": False,
            "feedback_rounds": [], "approval": None, "outcome": None, "failure": None, "history": [],
            "commit": presets.get("commit", True), "max_check_attempts": presets.get("max_check_attempts", DEFAULT_MAX_ATTEMPTS),
        })
        rs.transition(run, "start")
        _persist(run, "start")
        emit(name, "headless.started", {"run_id": run.data["run_id"], "build_type": run.build_type})
        payload: dict[str, Any] = {"ok": True, "run_id": run.data["run_id"], "build_type": run.build_type, "phase": run.phase,
                                   "documents": spec_hash.required_docs(run.build_type, profile) if run.build_type != "auto" else [],
                                   "step": step_payload(run)}
        return report(args, payload, EXIT_OK, f"[OK]   run started: {run.data['run_id']} ({run.build_type}); next step: intake")


# --- next ------------------------------------------------------------------------------

def cmd_next(args: argparse.Namespace) -> int:
    run: rs.RunState = rs.load(args.name)
    check_frozen(run)
    phase: str = run.phase
    if args.role == "reviewer":
        if phase not in ("drafted", "needs_review"):
            raise HeadlessError("wrong_phase", f"nothing to review in phase {phase}", f"cicadas headless next {args.name}")
        files: list[str] = [rel(p) for p in spec_hash.hashed_files(run.folder, run.build_type, run.profile)]
        payload = {"ok": True, "role": "reviewer", "spec_set_hash": rs.current_hash(run), "files": files, "output_path": rel(run.folder / "spec-review.json"),
                   "instructions": rel(SKILL_DIR / "emergence" / "spec-review.md"), "rubrics": sorted({rel(rubric.rubric_path(rubric.doc_type_of(Path(f).name))) for f in files if Path(f).suffix == ".md"}),
                   "source": rel(_source_path(run))}
        return report(args, payload, EXIT_OK)
    if phase == "blocked":
        return report(args, {"ok": True, "step": "blocked", "phase": phase, "questions": rel(run.folder / "questions.md")}, EXIT_BLOCKED, "[BLOCKED] answer questions.md, then `headless resume`")
    if phase == "needs_review":
        return report(args, {"ok": True, "step": "awaiting_review", "phase": phase, "escalation": rel(run.folder / "escalation.md")}, EXIT_NEEDS_REVIEW, "[REVIEW] awaiting an approver")
    if phase in ("drafted", "approved", "kicked_off"):
        return report(args, {"ok": True, "step": "drafting_complete", "phase": phase}, EXIT_OK, "[OK]   drafting_complete")
    if phase not in ("drafting", "revising"):
        raise HeadlessError("wrong_phase", f"no step in phase {phase}", f"cicadas headless verify {args.name}")
    if phase == "revising":
        rounds: list[Any] = run.data["feedback_rounds"]
        files = [rel(get_project_root() / f) for f in rounds[-1]["files"]] if rounds else []
        payload = {"ok": True, "step": "revise", "phase": phase, "inputs": files, "documents": [rel(run.folder / d) for d in spec_hash.required_docs(run.build_type, run.profile)],
                   "note": "Revise the documents to address the feedback, then run `headless check`."}
        return report(args, payload, EXIT_OK)
    payload = step_payload(run)
    payload["ok"] = True
    return report(args, payload, EXIT_OK, f"[NEXT] {payload['step']}")


# --- check -----------------------------------------------------------------------------

def _check_intake(run: rs.RunState) -> tuple[list[rubric.Failure], bool]:
    """Returns (failures, blocked). Failures are schema errors (retry); blocked means a blocking criterion failed."""
    path: Path = run.folder / "intake.json"
    fails: list[rubric.Failure] = []
    if not path.exists():
        return [rubric.Failure("intake.exists", "blocking", "intake.json was not written", rel(path))], False
    try:
        data: Any = json.loads(path.read_text())
    except json.JSONDecodeError as e:
        return [rubric.Failure("intake.schema", "blocking", f"intake.json is not valid JSON: {e}", rel(path))], False
    crit: dict[str, rubric.Criterion] = {c.id: c for c in rubric.load("requirements-intake")}
    if not isinstance(data, dict) or not isinstance(data.get("criteria"), list):
        return [rubric.Failure("intake.schema", "blocking", "intake.json needs a `criteria` list", rel(path))], False
    if data.get("source_hash") != run.data["source"]["sha256"]:
        fails.append(rubric.Failure("intake.source-hash", "blocking", "source_hash does not match the requirements source", rel(path)))
    seen: list[str] = [str(c.get("id")) for c in data["criteria"] if isinstance(c, dict)]
    for cid in crit:
        if seen.count(cid) != 1:
            fails.append(rubric.Failure("intake.criteria", "blocking", f"criterion {cid} must appear exactly once", rel(path)))
    for cid in set(seen) - set(crit):
        fails.append(rubric.Failure("intake.criteria", "blocking", f"unknown criterion {cid}", rel(path)))
    for c in data["criteria"]:
        if not isinstance(c, dict) or not isinstance(c.get("pass"), bool):
            fails.append(rubric.Failure("intake.schema", "blocking", "each criterion needs a boolean `pass`", rel(path)))
            break
    if fails:
        return fails, False
    failed: list[dict[str, Any]] = [c for c in data["criteria"] if not c["pass"] and crit[c["id"]].severity == "blocking"]
    run.data["intake"] = {"met": not failed, "failed_criteria": [c["id"] for c in failed]}
    if failed:
        lines: list[str] = ["# Questions", "", f"Intake for `{run.name}` cannot proceed. Answer each question in `answers.md`, then run `headless resume`.", ""]
        for c in failed:
            q: str = str(c.get("question") or crit[c["id"]].question or crit[c["id"]].statement)
            lines.append(f"- **{c['id']}**: {q}" + (f" (note: {c['note']})" if c.get("note") else ""))
        (run.folder / "questions.md").write_text("\n".join(lines) + "\n")
        return [], True
    return [], False


def _all_docs_failures(run: rs.RunState, through: int | None = None) -> list[rubric.Failure]:
    fails: list[rubric.Failure] = []
    for d in spec_hash.required_docs(run.build_type, run.profile):
        if d in spec_hash.OPTIONAL_DOCS and not (run.folder / d).exists():
            continue
        fails += rubric.run_deterministic(run.folder / d, rubric.doc_type_of(d), run.folder)
    return fails


def _decision_failures(run: rs.RunState) -> list[rubric.Failure]:
    fails: list[rubric.Failure] = [rubric.Failure("decisions.valid", "blocking", m, rel(run.folder / "decisions.md")) for m in decisions_errors(run.folder / "decisions.md")]
    if (run.folder / "decisions.md").exists():
        fails += rubric.run_deterministic(run.folder / "decisions.md", "decisions", run.folder)
    return fails


def escalate_run(run: rs.RunState, reasons: list[dict[str, str]], extra: str = "", warnings: list[dict[str, str]] | None = None) -> None:
    """Move the run to needs_review, write escalation.md and freeze the specs by hash."""
    rs.transition(run, "escalate")
    run.data["escalated_once"] = True
    run.data["frozen_hash"] = rs.current_hash(run)
    lines: list[str] = ["# Escalation", "", f"Run `{run.data['run_id']}` for `{run.name}` needs a decision.", "", f"Spec-set hash under review: `{run.data['frozen_hash']}`", "", "## Reasons", ""]
    lines += [f"- `{r['code']}`: {r['detail']}" for r in reasons]
    if warnings:
        lines += ["", "## Warnings (did not cause the escalation)", ""] + [f"- `{w['code']}`: {w['detail']}" for w in warnings]
    if extra:
        lines += ["", extra]
    lines += ["", "## Next", "", f"Approve with `headless approve {run.name}` or write feedback to `feedback/round-N/*.md` and run `headless resume {run.name}`.", ""]
    (run.folder / "escalation.md").write_text("\n".join(lines))
    run.data["decision"] = {"value": "escalate", "reasons": reasons, "warnings": warnings or [], "at": rs.now()}


def cmd_check(args: argparse.Namespace) -> int:
    name: str = args.name
    with rs.locked(name):
        run: rs.RunState = rs.load(name)
        check_frozen(run)
        if run.phase == "needs_review":
            return report(args, {"ok": False, "phase": run.phase, "failures": []}, EXIT_NEEDS_REVIEW, "[REVIEW] awaiting an approver")
        if run.phase == "blocked":
            return report(args, {"ok": False, "phase": run.phase, "failures": []}, EXIT_BLOCKED, "[BLOCKED] answer questions.md")
        if run.phase not in ("drafting", "revising"):
            raise HeadlessError("wrong_phase", f"nothing to check in phase {run.phase}", f"cicadas headless verify {name}")
        step: str = run.step_id if run.phase == "drafting" else "revise"
        fails: list[rubric.Failure] = []
        src: Path = _source_path(run)
        if spec_hash.file_hash(src) != run.data["source"]["sha256"]:
            fails.append(rubric.Failure("source_changed", "blocking", "the requirements source changed after start", rel(src)))
        blocked: bool = False
        if step == "intake":
            f2, blocked = _check_intake(run)
            fails += f2
        elif step == "scope":
            fails.append(rubric.Failure("scope.required", "blocking", "run `headless scope --type T --reason ...` instead of check", ""))
        elif step.startswith("draft:"):
            fails += rubric.run_deterministic(run.folder / step[6:], rubric.doc_type_of(step[6:]), run.folder)
            if run.build_type != "initiative" or run.plan[-1] == step:
                fails += _decision_failures(run)
        elif step == "consistency":
            fails += rubric.run_deterministic(run.folder / "consistency-findings.md", "consistency-findings", run.folder)
            fails += _decision_failures(run)
        elif step == "revise":
            fails += _all_docs_failures(run) + _decision_failures(run)
            if run.build_type == "initiative":
                fails += rubric.run_deterministic(run.folder / "consistency-findings.md", "consistency-findings", run.folder)
        blocking: list[rubric.Failure] = [f for f in fails if f.severity == "blocking"]
        advisory: list[dict[str, str]] = _failures_json([f for f in fails if f.severity != "blocking"])
        if blocked:
            rs.transition(run, "blocked", step=step)
            run.data["blocked_step"] = step
            _persist(run, f"{step}:blocked")
            emit(name, "headless.checked", {"step": step, "ok": False, "blocked": True})
            return report(args, {"ok": False, "phase": run.phase, "blocked": True, "reasons": run.data["intake"]["failed_criteria"], "questions": rel(run.folder / "questions.md"), "failures": []},
                          EXIT_BLOCKED, f"[BLOCKED] intake incomplete; see {rel(run.folder / 'questions.md')}")
        if blocking:
            run.data["step"]["attempts"] += 1
            attempts: int = run.data["step"]["attempts"]
            emit(name, "headless.checked", {"step": step, "ok": False, "attempts": attempts})
            if attempts >= int(run.data["max_check_attempts"]):
                escalate_run(run, [{"code": "check_retries_exhausted", "detail": f"step {step} failed check {attempts} times"}],
                             "## Last failures\n\n" + "\n".join(f"- {f.criterion}: {f.message}" for f in blocking))
                _persist(run, f"{step}:escalated")
                emit(name, "headless.escalated", {"reason": "check_retries_exhausted", "step": step})
                return report(args, {"ok": False, "phase": run.phase, "failures": _failures_json(blocking), "reasons": ["check_retries_exhausted"]}, EXIT_NEEDS_REVIEW,
                              "[REVIEW] check retries exhausted; escalated")
            _persist(run, f"{step}:failed")
            return report(args, {"ok": False, "phase": run.phase, "attempts": attempts, "failures": _failures_json(blocking), "advisory": advisory}, EXIT_CHECK_FAILED,
                          "[FAIL] " + "; ".join(f"{f.criterion}: {f.message}" for f in blocking[:5]))
        # success
        if run.phase == "revising":
            run.data["step"]["attempts"] = 0
            rs.transition(run, "plan_done")
            run.data["spec_set_hash"] = rs.current_hash(run)
            run.data["frozen_hash"] = None
        else:
            run.data["step"]["attempts"] = 0
            run.data["step"]["index"] += 1
            if run.data["step"]["index"] >= len(run.plan):
                rs.transition(run, "plan_done")
                run.data["spec_set_hash"] = rs.current_hash(run)
            run.data["step"]["id"] = run.step_id
        _persist(run, f"{step}:ok")
        emit(name, "headless.checked", {"step": step, "ok": True})
        emit(name, "headless.step", {"step": run.step_id, "phase": run.phase})
        return report(args, {"ok": True, "phase": run.phase, "failures": [], "advisory": advisory, "next_step": run.step_id if run.phase == "drafting" else "drafting_complete"}, EXIT_OK,
                      f"[OK]   {step} passed; next: {run.step_id if run.phase == 'drafting' else 'drafting_complete'}")


# --- scope -----------------------------------------------------------------------------

def cmd_scope(args: argparse.Namespace) -> int:
    name: str = args.name
    with rs.locked(name):
        run: rs.RunState = rs.load(name)
        restarted: bool = False
        if run.phase != "drafting":
            raise HeadlessError("wrong_phase", f"scope is not valid in phase {run.phase}", f"cicadas headless next {name}")
        if run.build_type == "auto" and run.step_id == "scope":
            pass
        elif run.build_type in ("tweak", "bug") and args.type == "initiative":
            restarted = True
        else:
            raise HeadlessError("scope_invalid", f"cannot rescope a {run.build_type} run to {args.type} at step {run.step_id}", f"cicadas headless next {name}")
        run.data["build_type"] = args.type
        if args.type == "initiative":
            run.data["initiative_profile"] = args.profile or run.profile or "product"
        else:
            run.data["initiative_profile"] = None
        rest: list[str] = build_plan(args.type, run.profile)[1:]
        run.data["plan"] = ["intake", "scope"] + rest
        run.data["step"] = {"index": 2, "id": run.data["plan"][2], "attempts": 0}
        run.data["scope"] = {"type": args.type, "reason": args.reason, "restarted": restarted}
        _persist(run, "scope")
        emit(name, "headless.step", {"step": run.step_id, "scope": args.type, "restarted": restarted})
        return report(args, {"ok": True, "build_type": args.type, "restarted": restarted, "next_step": run.step_id}, EXIT_OK, f"[OK]   scope: {args.type}")


# --- verify ----------------------------------------------------------------------------

def cmd_verify(args: argparse.Namespace) -> int:
    run: rs.RunState = rs.load(args.name)
    phase: str = run.phase
    extra: dict[str, Any] = {"reasons": rs.decision_reasons(run.data), "warnings": rs.decision_warnings(run.data)}
    if phase == "needs_review":
        return report(args, {**extra, "ok": False, "outcome": "needs_review", "failures": []}, EXIT_NEEDS_REVIEW, "[REVIEW] needs review")
    if phase == "blocked":
        return report(args, {**extra, "ok": False, "outcome": "blocked", "failures": []}, EXIT_BLOCKED, "[BLOCKED] blocked on answers")
    if phase == "failed":
        return report(args, {**extra, "ok": False, "outcome": "failed", "failures": [str(run.data.get("failure"))]}, EXIT_FAILED, "[ERR]  run failed")
    if phase != "kicked_off":
        raise HeadlessError("run_incomplete", f"run is in phase {phase}; it has not finished", f"cicadas headless next {args.name}")
    failures: list[dict[str, str]] = []
    check = rs.approval_valid_after_kickoff(args.name)
    if not check.ok:
        failures.append({"rule": check.code, "message": check.message})
    failures += _failures_json(_all_docs_failures(run) + _decision_failures(run))
    if failures:
        return report(args, {**extra, "ok": False, "outcome": "failed_verification", "failures": failures}, EXIT_FAILED, "[ERR]  verification failed: " + failures[0]["message"])
    run.data["outcome"] = "approved"
    return report(args, {**extra, "ok": True, "outcome": "approved", "failures": []}, EXIT_OK, "[OK]   approved and kicked off")
