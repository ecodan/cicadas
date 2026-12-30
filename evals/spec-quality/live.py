# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""Live drafting and judging for the spec-quality smoke eval.

Paid calls happen only in `claude_draft` (Claude Code, `claude -p`) and `openrouter_judge`
(judge_openrouter.py, OpenRouter). `run_live` takes both as parameters so tests can stub
them. Every call is charged to one Budget, and a call the budget cannot pay for is refused.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from checks import (
    CLARIFY_DOC,
    CONTROLS,
    FIXTURES,
    REQUESTS,
    ROOT,
    SUPPORT_DOCS,
    VERDICTS,
    Budget,
    Fact,
    FactAnswer,
    RequestSpec,
    RunRecord,
    forbid_hits,
    joined,
    load_request,
    parse_drafts,
    parse_fact_answers,
    quote_in_draft,
    requirement_ids,
    structural_failures,
    texts_from_dir,
)

HERE: Path = Path(__file__).resolve().parent
EMERGENCE: Path = ROOT / "src" / "cicadas" / "emergence"
TEMPLATES: Path = ROOT / "src" / "cicadas" / "templates"
RUBRICS: Path = ROOT / "src" / "cicadas" / "rubrics"
FIXTURE_REPO: Path = ROOT / "evals" / "headless" / "fixture-repo"
JUDGE_ADAPTER: Path = HERE / "judge_openrouter.py"
DEFAULT_DRAFTER_MODEL: str = "sonnet"
DEFAULT_JUDGE_MODEL: str = "thinkingmachines/inkling-2-small"  # the judge that passed 10 of 10 gates on 2026-12-30

# Per-call ceilings. Measured: a drafter run cost $0.16 to $0.20 and a judge call under $0.003. The judge ceiling is one number
# for every judge model. plan() cuts max_tokens to what the ceiling pays for: for the default judge (inkling-2-small, $1.50 per
# million output tokens) that is about 6,000 tokens on a control copy, not 16,000. The measured replies used at most 1,324.
DRAFTER_BUDGET: float = 0.75  # about four times the largest measured draft
JUDGE_BUDGET: float = 0.01  # covers a full 16,000-token reply plus its prompt
CONTROLS_CAP: float = 0.25  # the default cap for --controls-only
TRIAL_CAP: float = 0.50  # the default cap for --judge-trial (ten gates)


VOTES: int = 3  # independent judge calls per spec set; the majority of them is the verdict
MAJORITY: int = 2  # votes that must agree
GATE_SETS: int = 3  # the good copy, C1 and C2


def worst_case_usd(requests: tuple[str, ...] = REQUESTS) -> float:
    """Every call at its ceiling: each request is one spec set of VOTES judge calls, plus the gate's spec sets, with one
    retry for every judge call. The cap refuses any call it cannot pay for, so spend never exceeds it."""
    judge_calls: int = VOTES * (GATE_SETS + len(requests))
    return round(len(requests) * DRAFTER_BUDGET + 2 * judge_calls * JUDGE_BUDGET, 2)


def controls_worst_case_usd() -> float:
    """The control gate alone: VOTES calls for each of its spec sets at the ceiling, with one retry for each."""
    return round(2 * VOTES * GATE_SETS * JUDGE_BUDGET, 2)


@dataclass(frozen=True)
class CallResult:
    ok: bool
    cost_usd: float
    text: str
    reason: str = ""  # why the call was unusable; empty when ok
    raw: str = ""  # everything the call returned, redacted, for the call log


@dataclass(frozen=True)
class JudgeResult:
    ok: bool
    cost_usd: float
    facts: dict[str, FactAnswer] = field(default_factory=dict)
    acceptance: dict[str, str] = field(default_factory=dict)
    reason: str = ""  # why the reply was unusable; empty when ok
    raw: str = ""  # the reply text (and stderr if any), redacted, for the call log


DraftFn = Callable[[RequestSpec, Path, float], CallResult]
JudgeFn = Callable[[RequestSpec, dict[str, str], tuple[Fact, ...], float], JudgeResult]


@dataclass(frozen=True)
class LiveConfig:
    cap_usd: float
    drafter_model: str
    judge_model: str
    requests: tuple[str, ...]
    out_dir: Path


# --- prompts -----------------------------------------------------------------------------


def emergence_files() -> list[Path]:
    """Instruction modules for the scored documents, read in place by the drafter (never copied)."""
    return [EMERGENCE / "clarify.md", EMERGENCE / "approach.md", EMERGENCE / "tasks.md"]


def _inline(label: str, path: Path) -> str:
    """One named block of text for the drafter prompt. Only repo-relative labels are used, never absolute paths."""
    return f"=== {label} ===\n{path.read_text(encoding='utf-8', errors='replace')}\n"


def fixture_repo_files() -> list[Path]:
    """Every regular file of the fixture repo, sorted (symlinks are skipped). The drafter gets these inline and has no tools."""
    root: Path = FIXTURE_REPO.resolve()
    files: list[Path] = []
    for p in FIXTURE_REPO.rglob("*"):
        if p.is_symlink() or not p.is_file() or "__pycache__" in p.parts or p.suffix == ".pyc":
            continue
        if root not in p.resolve().parents:  # nothing that resolves outside the fixture repo is ever inlined
            continue
        files.append(p)
    return sorted(files)


def drafter_prompt(spec: RequestSpec) -> str:
    """Everything the drafter may use, inline. It runs with no tools, so nothing outside this prompt is readable."""
    parts: list[str] = [
        "You are drafting Cicadas specs in a headless run. There is no human: never ask a question.\n",
        "Follow these instruction modules exactly.\n",
    ]
    parts += [_inline(p.name, p) for p in emergence_files()]
    parts.append("Use these templates and rubrics for the document shapes.\n")
    for doc in (CLARIFY_DOC[spec.path], "approach.md", "tasks.md"):
        parts += [_inline(f"template {doc}", TEMPLATES / doc), _inline(f"rubric {doc}", RUBRICS / doc)]
    parts.append("The request follows.\n")
    parts.append(_inline("request.md", FIXTURES / spec.request / "request.md"))
    parts.append("The codebase follows, one block per file.\n")
    parts += [_inline(f"repo {p.relative_to(FIXTURE_REPO).as_posix()}", p) for p in fixture_repo_files()]
    parts.append(
        f"Reply with exactly three documents, {CLARIFY_DOC[spec.path]}, approach.md and tasks.md. "
        "Put each one between these lines, with no other text outside them:\n"
        "<<<FILE name.md>>>\n"
        "...the document...\n"
        "<<<END>>>\n"
    )
    return "\n".join(parts)


def judge_prompt(texts: dict[str, str], facts: tuple[Fact, ...]) -> str:
    listing: str = "\n".join(f'- {f.id} ({f.kind}): source sentence: "{f.source}"' for f in facts)
    body: str = "\n\n".join(f"=== {name} ===\n{text}" for name, text in texts.items())
    return (
        "You are checking whether a set of specs keeps the facts of a request. Return JSON only.\n"
        "For each fact decide one verdict:\n"
        "- specified: the spec states the fact in substance. Quote one continuous passage from the specs, copied verbatim: "
        "a whole sentence or bullet, or a contiguous phrase. Do not join passages and do not use '...' in a quote. "
        "A fact that rules something out (a must-not) is specified only when the specs explicitly rule that thing out. "
        "Not mentioning it, or describing what happens instead, is missing.\n"
        "- blurred: the spec mentions it but weakens it (a vague phrase, a missing value or condition).\n"
        "- missing: the spec does not state it.\n"
        'Return {"facts": [{"id": "...", "verdict": "specified|blurred|missing", "quote": "..."}], '
        '"acceptance": [{"fr": "FR-n", "verdict": "observable|restated"}]}. '
        "For acceptance, judge each FR's acceptance criteria: observable means a test could check it; "
        "restated means it only repeats the requirement, or its criteria are too vague to test, such as 'works as expected'.\n"
        f"Facts:\n{listing}\n\n{body}"
    )


# --- real calls (paid; reached only through --live) -----------------------------------------


def redact(text: str) -> str:
    """The OpenRouter key's value replaced by a marker, wherever it appears in text kept for the log."""
    key: str = (os.environ.get("OPENROUTER_API_KEY") or "").strip()
    return text.replace(key, "[redacted]") if len(key) >= 8 else text


def _envelope(stdout: str, budget: float) -> tuple[float, str]:
    """Cost and result text from a JSON envelope. Unknown cost is charged at the full ceiling."""
    try:
        obj: object = json.loads(stdout)
    except json.JSONDecodeError:
        return budget, stdout
    if not isinstance(obj, dict):
        return budget, stdout
    try:
        return float(obj.get("total_cost_usd", budget)), str(obj.get("result", ""))
    except (TypeError, ValueError):
        return budget, stdout


def _meta(stdout: str) -> str:
    """finish_reason and completion token count from the adapter's envelope, for the log only ("" when absent)."""
    try:
        obj: object = json.loads(stdout)
    except json.JSONDecodeError:
        return ""
    if not isinstance(obj, dict):
        return ""
    keys = ("finish_reason", "completion_tokens")
    return " ".join(f"{k}={obj[k]}" for k in keys if k in obj)


def _env_without_openrouter_key() -> dict[str, str]:
    """The drafter never sees the OpenRouter key."""
    return {k: v for k, v in os.environ.items() if k != "OPENROUTER_API_KEY"}


def claude_draft(spec: RequestSpec, workdir: Path, budget: float, model: str) -> CallResult:
    """One drafter call with no tools: all context is inline in the prompt. The three documents come back in the reply
    and are written here."""
    out_dir: Path = workdir / "out"
    cmd: list[str] = [
        "claude",
        "-p",
        "--model",
        model,
        "--no-session-persistence",
        "--setting-sources",
        "project,local",
        "--max-budget-usd",
        f"{budget:.2f}",
        "--output-format",
        "json",
        "--tools",
        "",
        "--strict-mcp-config",  # no MCP servers: none of the user's connectors reach the drafter
        "--disable-slash-commands",
    ]
    # A neutral working directory: the drafter's system prompt names its cwd, and that goes to the model provider.
    try:
        with tempfile.TemporaryDirectory(prefix="drafter-") as neutral:
            proc = subprocess.run(
                cmd,
                cwd=neutral,
                input=drafter_prompt(spec),
                capture_output=True,
                text=True,
                timeout=1800,
                env=_env_without_openrouter_key(),
            )
    except subprocess.TimeoutExpired:
        return CallResult(False, budget, "", "timed out")  # unknown cost: charged at the full ceiling
    except OSError:
        return CallResult(False, budget, "", "could not start claude")
    cost, text = _envelope(proc.stdout, budget)
    raw: str = redact(text + (f"\n[stderr]\n{proc.stderr}" if proc.stderr.strip() else ""))
    if proc.returncode != 0:
        return CallResult(False, cost, text, f"claude exited {proc.returncode}", raw)
    docs: dict[str, str] | None = parse_drafts(text, (CLARIFY_DOC[spec.path], *SUPPORT_DOCS))
    if docs is None:
        return CallResult(False, cost, text, "reply does not hold the three <<<FILE>>> documents", raw)
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, body in docs.items():
        (out_dir / name).write_text(body)
    return CallResult(True, cost, text, "", raw)


def openrouter_judge(spec: RequestSpec, texts: dict[str, str], facts: tuple[Fact, ...], budget: float) -> JudgeResult:
    """One judge call through judge_openrouter.py. The override CICADAS_EVAL_JUDGE_CMD, if set, replaces it
    with a command that prints bare JSON (no cost), which is then charged at the full ceiling."""
    override: str | None = os.environ.get("CICADAS_EVAL_JUDGE_CMD")
    cmd: list[str] = override.split() if override else [sys.executable, "-I", str(JUDGE_ADAPTER), "--max-budget-usd", f"{budget:.2f}"]
    try:
        proc = subprocess.run(cmd, input=judge_prompt(texts, facts), capture_output=True, text=True, timeout=900)
    except subprocess.TimeoutExpired:
        return JudgeResult(False, budget, reason="timed out")
    except OSError:
        return JudgeResult(False, budget, reason="could not start the judge adapter")
    if override:
        cost, text, meta = budget, proc.stdout, ""
    else:
        cost, text = _envelope(proc.stdout, budget)
        meta = _meta(proc.stdout)
    header: str = f"[{meta}]\n" if meta else ""
    raw: str = redact(header + text + (f"\n[stderr]\n{proc.stderr}" if proc.stderr.strip() else ""))
    if proc.returncode != 0:
        return JudgeResult(False, cost, reason=f"adapter exited {proc.returncode}", raw=raw)
    if not text.strip():
        return JudgeResult(False, cost, reason="reply is empty", raw=raw)
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < 0:
        return JudgeResult(False, cost, reason="reply has no JSON object", raw=raw)
    try:
        obj: object = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return JudgeResult(False, cost, reason="reply is not valid JSON", raw=raw)
    if not isinstance(obj, dict):
        return JudgeResult(False, cost, reason="reply JSON is not an object", raw=raw)
    listed: object = obj.get("facts", [])
    answered: set[str] = (
        {str(a.get("id", "")) for a in listed if isinstance(a, dict) and a.get("verdict") in VERDICTS} if isinstance(listed, list) else set()
    )
    unanswered: list[str] = [f.id for f in facts if f.id not in answered]  # no known verdict counts as no answer
    if unanswered:
        return JudgeResult(False, cost, reason=f"reply does not answer {', '.join(unanswered)} with a known verdict", raw=raw)
    answers: dict[str, FactAnswer] = parse_fact_answers(obj, tuple(f.id for f in facts))
    items: object = obj.get("acceptance", [])
    acceptance: dict[str, str] = {}
    if isinstance(items, list):
        acceptance = {str(a.get("fr", "")): str(a.get("verdict", "")) for a in items if isinstance(a, dict)}
    return JudgeResult(True, cost, answers, acceptance, raw=raw)


# --- control gate and orchestration: no paid call is made here directly -------------------

CONTROL_REQUEST: str = "01-product-reminders"
CONTROLS_DIR: Path = HERE / "controls" / CONTROL_REQUEST
CONTROL_DOCS: tuple[str, ...] = ("prd.md", "approach.md", "tasks.md")
GOOD_COPY: str = "good"  # the known-good draft, unedited
C1_COPY: str = "c1-missing-fact"  # fact F5 is gone from every file
C1_FACT: str = "F5"
C2_COPY: str = "c2-vague-criteria"  # FR-1.1's criteria are one vague line
C2_REQUIREMENT: str = "FR-1.1"


def control_texts(copy: str) -> dict[str, str]:
    """The fixed control inputs: the three documents of one copy, read as they are on disk."""
    return {doc: (CONTROLS_DIR / copy / doc).read_text(encoding="utf-8") for doc in CONTROL_DOCS}


@dataclass(frozen=True)
class Vote:
    """The majority of VOTES judge calls on one spec set."""

    status: dict[str, str]  # per fact: ok, miss or unconfirmed
    acceptance: dict[str, str | None]  # per requirement: observable, restated, or None when no majority
    usable: int  # replies that came back usable
    capped: bool  # the cap refused a call


def _judge_call(
    judge_fn: JudgeFn,
    spec: RequestSpec,
    texts: dict[str, str],
    facts: tuple[Fact, ...],
    budget: Budget,
    rec: RunRecord,
    name: str,
    label: str,
    ceiling: float,
) -> JudgeResult | None:
    """One judge call, logged. An unusable reply is retried once if the cap can pay the retry.
    Returns the last result, or None when not even the first call is affordable."""
    result: JudgeResult | None = None
    for attempt in (1, 2):
        if not budget.can_afford(ceiling):
            break
        result = judge_fn(spec, texts, facts, ceiling)
        budget.charge(result.cost_usd)
        answers: dict[str, list[str]] | None = None
        acceptance: dict[str, str] | None = None
        if result.ok:
            answers = {fid: [a.verdict, a.quote] for fid, a in result.facts.items()}
            acceptance = dict(result.acceptance)
        _record(rec, name, label, attempt, result.ok, result.cost_usd, result.reason, result.raw, answers, acceptance)
        if result.ok:
            break
    return result


def _record(
    rec: RunRecord,
    name: str,
    label: str,
    attempt: int,
    ok: bool,
    cost: float,
    reason: str,
    raw: str,
    answers: dict | None = None,
    acceptance: dict | None = None,
) -> None:
    """Keep one call in rec.calls and append it (redacted) to the journal at once, so a crash keeps what was paid for."""
    entry: dict[str, object] = {"request": name, "call": label, "attempt": attempt, "ok": ok, "cost": round(cost, 6), "reason": reason, "raw": raw}
    if answers is not None:
        entry["answers"] = answers
    if acceptance is not None:
        entry["acceptance"] = acceptance
    rec.calls.append(entry)
    if rec.journal is not None:
        with rec.journal.open("a", encoding="utf-8") as out:
            out.write(redact(json.dumps(entry, ensure_ascii=False)) + "\n")


def vote(judge_fn: JudgeFn, spec: RequestSpec, texts: dict[str, str], budget: Budget, rec: RunRecord, name: str, label: str) -> Vote:
    """Judge one spec set VOTES times, independently, and take the majority per fact and per requirement.

    A specified vote counts only with a verified quote. A fact is ok on MAJORITY such votes, a miss on MAJORITY missing or
    blurred votes, and unconfirmed otherwise. A requirement's acceptance is the value MAJORITY votes agree on, or None.
    Fewer than VOTES usable replies, after one retry each, confirm nothing: every fact is unconfirmed.
    """
    replies: list[JudgeResult] = []
    capped: bool = False
    for k in range(1, VOTES + 1):
        jr: JudgeResult | None = _judge_call(judge_fn, spec, texts, spec.facts, budget, rec, name, f"{label} vote {k}", JUDGE_BUDGET)
        if jr is None:
            capped = True
            break
        if jr.ok:
            replies.append(jr)
    reqs: list[str] = requirement_ids(texts.get("prd.md", texts.get("technical-brief.md", "")))
    if len(replies) < VOTES:
        # a retry the cap refused leaves the last reply unusable, with no None to show it: that is a cap stop too
        capped = capped or not budget.can_afford(JUDGE_BUDGET)
        return Vote({f.id: "unconfirmed" for f in spec.facts}, dict.fromkeys(reqs), len(replies), capped)
    body: str = joined(texts)
    status: dict[str, str] = {}
    for f in spec.facts:
        seen: list[FactAnswer | None] = [r.facts.get(f.id) for r in replies]
        ok_n: int = sum(1 for a in seen if a is not None and a.verdict == "specified" and quote_in_draft(a.quote, body))
        miss_n: int = sum(1 for a in seen if a is not None and a.verdict in ("missing", "blurred"))
        status[f.id] = "ok" if ok_n >= MAJORITY else "miss" if miss_n >= MAJORITY else "unconfirmed"
    acceptance: dict[str, str | None] = {}
    for fr in reqs:
        values: list[str | None] = [r.acceptance.get(fr) for r in replies]
        acceptance[fr] = next((v for v in ("observable", "restated") if values.count(v) >= MAJORITY), None)
    return Vote(status, acceptance, len(replies), capped)


def judge_controls(judge_fn: JudgeFn, budget: Budget, rec: RunRecord) -> None:
    """The control gate: the good copy, then C1 and C2, each by a majority of VOTES. Sets rec.controls and rec.gate_failures.

    The good copy must be clean: every fact ok and every requirement's criteria observable. C1 is caught when fact C1_FACT
    is a majority missing or blurred. C2 is caught when C2_REQUIREMENT's criteria are a majority restated. Usable votes with
    no majority are reported as no majority; fewer than VOTES usable replies (or a cap stop) leaves a control not run.
    verdict() reports each control that is not caught, has no majority, or is not run.
    """
    spec: RequestSpec = load_request(CONTROL_REQUEST)
    rec.controls = dict.fromkeys(CONTROLS)
    good: dict[str, str] = control_texts(GOOD_COPY)
    vg: Vote = vote(judge_fn, spec, good, budget, rec, "controls", GOOD_COPY)
    unsettled: str = "no majority" if vg.usable >= VOTES and not vg.capped else "not run"
    rec.gate_failures += [f"good copy: {fid} {unsettled if st == 'unconfirmed' else st}" for fid, st in vg.status.items() if st != "ok"]
    rec.gate_failures += [f"good copy: {fr} criteria {a or unsettled}" for fr, a in vg.acceptance.items() if a != "observable"]

    c1: dict[str, str] = control_texts(C1_COPY)
    v1: Vote = vote(judge_fn, spec, c1, budget, rec, "controls", "C1")
    st1: str = v1.status.get(C1_FACT, "unconfirmed")
    rec.controls["C1"] = None if st1 == "unconfirmed" else st1 == "miss"
    if st1 == "unconfirmed" and v1.usable >= VOTES and not v1.capped:
        rec.no_majority.append("C1")

    c2: dict[str, str] = control_texts(C2_COPY)
    v2: Vote = vote(judge_fn, spec, c2, budget, rec, "controls", "C2")
    a2: str | None = v2.acceptance.get(C2_REQUIREMENT)
    rec.controls["C2"] = None if a2 is None else a2 == "restated"
    if a2 is None and v2.usable >= VOTES and not v2.capped:
        rec.no_majority.append("C2")
    rec.cap_stopped = rec.cap_stopped or any(v.capped for v in (vg, v1, v2))


def gate_passed(rec: RunRecord) -> bool:
    """The gate passes only when the good copy is clean and both controls are caught."""
    return not rec.gate_failures and not rec.cap_stopped and all(rec.controls.get(c) is True for c in CONTROLS)


def wrong_votes(calls: list[dict[str, object]], good_body: str, requirements: list[str]) -> list[str]:
    """Each usable reply that disagrees with the expected answer for its copy: a good-copy fact not specified with a
    verified quote, C1's F5 specified, or a requirement whose criteria are not the expected value (observable for all
    requirements except C2's FR-1.1, which must be restated). A requirement the reply leaves out is listed as not judged."""
    out: list[str] = []
    for c in calls:
        if not c.get("ok") or not isinstance(c.get("answers"), dict):
            continue
        label: str = str(c["call"])
        copy, _, vote_no = label.partition(" vote ")
        if not vote_no:
            continue
        answers: dict[str, list[str]] = c["answers"]  # type: ignore[assignment]
        acceptance: dict[str, str] = c.get("acceptance") or {}  # type: ignore[assignment]
        if copy == GOOD_COPY:
            out += [
                f"{copy} vote {vote_no} {fid}: {v} {q!r}" for fid, (v, q) in answers.items() if v != "specified" or not quote_in_draft(q, good_body)
            ]
        elif copy == "C1":
            out += [f"{copy} vote {vote_no} {C1_FACT}: specified {q!r}" for fid, (v, q) in answers.items() if fid == C1_FACT and v == "specified"]
        if copy in (GOOD_COPY, "C1"):
            # the good copy and C1 share their requirement criteria: each must be observable
            out += [f"{copy} vote {vote_no} {fr}: {acceptance.get(fr) or 'not judged'}" for fr in requirements if acceptance.get(fr) != "observable"]
        elif copy == "C2":
            for fr in requirements:
                expected: str = "restated" if fr == C2_REQUIREMENT else "observable"
                if acceptance.get(fr) != expected:
                    out.append(f"{copy} vote {vote_no} {fr}: {acceptance.get(fr) or 'not judged'}")
    return out


def run_trial(gates: int, cap: float, judge_fn: JudgeFn, workroot: Path) -> list[RunRecord]:
    """The whole control gate `gates` times, one judge model and one cap for all of them. Each gate gets its own record."""
    budget = Budget(cap)
    journal: Path = workroot / "calls.jsonl"
    journal.write_text("")
    records: list[RunRecord] = []
    for _ in range(gates):
        rec = RunRecord(cap_usd=cap, journal=journal)
        judge_controls(judge_fn, budget, rec)
        rec.spent_usd = budget.spent_usd
        records.append(rec)
    return records


def run_controls_only(cap: float, judge_fn: JudgeFn, workroot: Path) -> RunRecord:
    """The control gate alone, with its own cap. No drafter is called."""
    budget = Budget(cap)
    rec = RunRecord(cap_usd=cap, journal=workroot / "calls.jsonl")
    rec.journal.write_text("")
    judge_controls(judge_fn, budget, rec)
    rec.spent_usd = budget.spent_usd
    return rec


def run_live(cfg: LiveConfig, draft_fn: DraftFn, judge_fn: JudgeFn, workroot: Path) -> tuple[RunRecord, dict[str, str]]:
    """The control gate first. If it fails, no draft is paid for. Otherwise draft and judge each request by a majority of VOTES.

    Returns the pass-rule record and each fact's status (ok, miss or unconfirmed). Every paid call is in rec.calls.
    """
    budget = Budget(cfg.cap_usd)
    rec = RunRecord(cap_usd=cfg.cap_usd, journal=workroot / "calls.jsonl")
    rec.journal.write_text("")
    statuses: dict[str, str] = {}
    judge_controls(judge_fn, budget, rec)
    if not gate_passed(rec):
        rec.spent_usd = budget.spent_usd
        return rec, statuses

    for name in cfg.requests:
        spec: RequestSpec = load_request(name)
        if not budget.can_afford(DRAFTER_BUDGET):
            rec.cap_stopped = True
            rec.incomplete.append(f"{name}: drafter not started")
            continue
        workdir: Path = workroot / name
        workdir.mkdir(parents=True, exist_ok=True)
        draft: CallResult = draft_fn(spec, workdir, DRAFTER_BUDGET)
        budget.charge(draft.cost_usd)
        _record(rec, name, "draft", 1, draft.ok, draft.cost_usd, draft.reason, draft.raw)
        texts: dict[str, str] | None = texts_from_dir(workdir / "out", spec)
        if not draft.ok or texts is None:
            rec.incomplete.append(f"{name}: {draft.reason or 'draft missing'}")
            continue
        rec.structural += [f"{name}: {m}" for m in structural_failures(workdir / "out", spec)]
        rec.forbid += [f"{name}: {p}" for p in forbid_hits(spec, texts)]
        v: Vote = vote(judge_fn, spec, texts, budget, rec, name, "judge")
        if v.capped and v.usable < VOTES:
            rec.cap_stopped = True
            rec.incomplete.append(f"{name}: judge not run")
            continue
        for fid, st_value in v.status.items():
            statuses[f"{name} {fid}"] = st_value
            if st_value == "miss":
                rec.misses.append(f"{name} {fid}")
            elif st_value == "unconfirmed":
                rec.unconfirmed.append(f"{name} {fid}")
    rec.spent_usd = budget.spent_usd
    return rec, statuses


def judge_model() -> str:
    return os.environ.get("CICADAS_SPEC_QUALITY_JUDGE_MODEL", DEFAULT_JUDGE_MODEL)


def drafter_model() -> str:
    return os.environ.get("CICADAS_SPEC_QUALITY_DRAFTER_MODEL", DEFAULT_DRAFTER_MODEL)
