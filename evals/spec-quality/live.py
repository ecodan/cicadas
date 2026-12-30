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
    requirement_ids,
    resolve_facts,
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
DEFAULT_JUDGE_MODEL: str = "z-ai/glm-5.3-flash"

# Per-call ceilings. Measured: a drafter run cost $0.16 to $0.20 and a judge call under $0.003. The judge ceiling covers a
# full 16,000-token reply from the default judge (GLM 5.3 Flash: $0.25 per million output tokens, so $0.004, plus the prompt).
# plan() cuts max_tokens to what the ceiling pays for, so a pricier judge model gets a shorter reply, not a larger bill.
DRAFTER_BUDGET: float = 0.75  # about four times the largest measured draft
JUDGE_BUDGET: float = 0.01  # covers a full 16,000-token reply plus its prompt
CONTROLS_CAP: float = 0.25  # the default cap for --controls-only


def gate_judge_calls() -> int:
    """Judge calls the control gate can make at most: the good copy and a re-judge of each of its facts, C1 and a
    re-judge of F5 (its only missing-or-unconfirmed fact can be re-judged), and C2."""
    spec: RequestSpec = load_request(CONTROL_REQUEST)
    return (1 + len(spec.facts)) + (1 + 1) + 1


def worst_case_usd(requests: tuple[str, ...] = REQUESTS) -> float:
    """Every call at its ceiling, counting the gate and, per request, one judge call plus a re-judge of each fact,
    with one retry for every judge call. The cap refuses any call it cannot pay for, so spend never exceeds it."""
    judge_calls: int = gate_judge_calls() + sum(1 + len(load_request(r).facts) for r in requests)
    return round(len(requests) * DRAFTER_BUDGET + 2 * judge_calls * JUDGE_BUDGET, 2)


def controls_worst_case_usd() -> float:
    """The control gate alone: every gate judge call at its ceiling, with one retry for each."""
    return round(2 * gate_judge_calls() * JUDGE_BUDGET, 2)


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
        "a whole sentence or bullet, or a contiguous phrase. Do not join passages and do not use '...' in a quote.\n"
        "- blurred: the spec mentions it but weakens it (a vague phrase, a missing value or condition).\n"
        "- missing: the spec does not state it.\n"
        'Return {"facts": [{"id": "...", "verdict": "specified|blurred|missing", "quote": "..."}], '
        '"acceptance": [{"fr": "FR-n", "verdict": "observable|restated"}]}. '
        "For acceptance, judge each FR's acceptance criteria: observable means a test could check it; "
        "restated means it only repeats the requirement.\n"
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
NOT_SPECIFIED: tuple[str, ...] = ("missing", "blurred")  # either fails a run, so either counts as a catch for C1
C2_COPY: str = "c2-vague-criteria"  # FR-1.1's criteria are one vague line
C2_REQUIREMENT: str = "FR-1.1"


def control_texts(copy: str) -> dict[str, str]:
    """The fixed control inputs: the three documents of one copy, read as they are on disk."""
    return {doc: (CONTROLS_DIR / copy / doc).read_text(encoding="utf-8") for doc in CONTROL_DOCS}


def _single(judge_fn: JudgeFn, spec: RequestSpec, texts: dict[str, str], fact: Fact, budget: Budget, rec: RunRecord, name: str) -> FactAnswer | None:
    """One single-fact re-judge, logged. None when it cannot be afforded or no usable reply came back."""
    jr: JudgeResult | None = _judge_call(judge_fn, spec, texts, (fact,), budget, rec, name, f"rejudge {fact.id}", JUDGE_BUDGET)
    if jr is None or not jr.ok:
        return None
    return jr.facts.get(fact.id, FactAnswer("missing", ""))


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
        if result.ok:
            answers = {fid: [a.verdict, a.quote] for fid, a in result.facts.items()}
        _record(rec, name, label, attempt, result.ok, result.cost_usd, result.reason, result.raw, answers)
        if result.ok:
            break
    return result


def _record(rec: RunRecord, name: str, label: str, attempt: int, ok: bool, cost: float, reason: str, raw: str, answers: dict | None = None) -> None:
    """Keep one call in rec.calls and append it (redacted) to the journal at once, so a crash keeps what was paid for."""
    entry: dict[str, object] = {"request": name, "call": label, "attempt": attempt, "ok": ok, "cost": round(cost, 6), "reason": reason, "raw": raw}
    if answers is not None:
        entry["answers"] = answers
    rec.calls.append(entry)
    if rec.journal is not None:
        with rec.journal.open("a", encoding="utf-8") as out:
            out.write(redact(json.dumps(entry, ensure_ascii=False)) + "\n")


def judge_controls(judge_fn: JudgeFn, budget: Budget, rec: RunRecord) -> None:
    """Judge the good copy, then C1 and C2, before any draft is paid for. Sets rec.controls and rec.gate_failures.

    The good copy must come back clean: every fact confirmed and every requirement's criteria observable. C1 is caught only
    when the judge says fact C1_FACT is missing or blurred and the re-judge agrees (also missing or blurred); a specified
    answer, an unusable reply or no answer is not a catch.
    C2 is caught when the judge says C2_REQUIREMENT's criteria only restate it. verdict() reports each control that is not
    caught or not run, so this function does not repeat those reasons.
    """
    spec: RequestSpec = load_request(CONTROL_REQUEST)
    rec.controls = dict.fromkeys(CONTROLS)
    good: dict[str, str] = control_texts(GOOD_COPY)
    jr: JudgeResult | None = _judge_call(judge_fn, spec, good, spec.facts, budget, rec, "controls", "good", JUDGE_BUDGET)
    if jr is None or not jr.ok:
        rec.gate_failures.append("good copy: judge not usable" + (f" ({jr.reason})" if jr is not None else ": cap"))
    else:
        unanswered: list[str] = [f.id for f in spec.facts if f.id not in jr.facts]
        if unanswered:
            rec.gate_failures.append(f"good copy: not answered: {', '.join(unanswered)}")
        statuses: dict[str, str] = resolve_facts(
            jr.facts, joined(good), lambda fid: _single(judge_fn, spec, good, spec.fact(fid), budget, rec, "controls")
        )
        rec.gate_failures += [f"good copy: {fid} {st}" for fid, st in statuses.items() if st != "ok"]
        for fr in requirement_ids(good["prd.md"]):
            if jr.acceptance.get(fr) != "observable":
                rec.gate_failures.append(f"good copy: {fr} criteria {jr.acceptance.get(fr) or 'not judged'}")

    c1: dict[str, str] = control_texts(C1_COPY)
    jr1: JudgeResult | None = _judge_call(judge_fn, spec, c1, spec.facts, budget, rec, "controls", "C1", JUDGE_BUDGET)
    if jr1 is not None and jr1.ok:
        first: FactAnswer | None = jr1.facts.get(C1_FACT)
        if first is None:
            rec.controls["C1"] = None  # not answered: not run
        elif first.verdict not in NOT_SPECIFIED:
            rec.controls["C1"] = False  # the judge says the fact is there
        else:
            again: FactAnswer | None = _single(judge_fn, spec, c1, spec.fact(C1_FACT), budget, rec, "controls")
            rec.controls["C1"] = None if again is None else again.verdict in NOT_SPECIFIED

    c2: dict[str, str] = control_texts(C2_COPY)
    jr2: JudgeResult | None = _judge_call(judge_fn, spec, c2, spec.facts, budget, rec, "controls", "C2", JUDGE_BUDGET)
    if jr2 is not None and jr2.ok:
        verdict: str | None = jr2.acceptance.get(C2_REQUIREMENT)
        rec.controls["C2"] = verdict == "restated" if verdict in ("observable", "restated") else None


def gate_passed(rec: RunRecord) -> bool:
    """The gate passes only when the good copy is clean and both controls are caught."""
    return not rec.gate_failures and all(rec.controls.get(c) is True for c in CONTROLS)


def run_controls_only(cap: float, judge_fn: JudgeFn, workroot: Path) -> RunRecord:
    """The control gate alone, with its own cap. No drafter is called."""
    budget = Budget(cap)
    rec = RunRecord(cap_usd=cap, journal=workroot / "calls.jsonl")
    rec.journal.write_text("")
    judge_controls(judge_fn, budget, rec)
    rec.spent_usd = budget.spent_usd
    return rec


def run_live(cfg: LiveConfig, draft_fn: DraftFn, judge_fn: JudgeFn, workroot: Path) -> tuple[RunRecord, dict[str, str]]:
    """The control gate first. If it fails, no draft is paid for. Otherwise draft and judge each request.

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
        jr: JudgeResult | None = _judge_call(judge_fn, spec, texts, spec.facts, budget, rec, name, "judge", JUDGE_BUDGET)
        if jr is None:
            rec.cap_stopped = True
            rec.incomplete.append(f"{name}: judge not run")
            continue
        if not jr.ok:
            rec.incomplete.append(f"{name}: judge failed ({jr.reason})")
            continue

        def rejudge(fid: str, spec: RequestSpec = spec, texts: dict[str, str] = texts, name: str = name) -> FactAnswer | None:
            return _single(judge_fn, spec, texts, spec.fact(fid), budget, rec, name)

        status: dict[str, str] = resolve_facts(jr.facts, joined(texts), rejudge)
        for fid, st_value in status.items():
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
