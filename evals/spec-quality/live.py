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
    ROOT,
    SUPPORT_DOCS,
    Budget,
    Fact,
    FactAnswer,
    RequestSpec,
    RunRecord,
    blur_acceptance,
    drop_fact,
    forbid_hits,
    joined,
    load_request,
    parse_drafts,
    parse_fact_answers,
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

# Per-call ceilings. Fixed in advance; see the technical brief (FR-4).
DRAFTER_BUDGET: float = 2.00
JUDGE_BUDGET: float = 0.50
REJUDGE_BUDGET: float = 0.50
REJUDGE_RESERVE_CALLS: int = 3
CONTROL_JUDGE_CALLS: int = 2


def worst_case_usd(n_requests: int = 3) -> float:
    """Every planned call spends its full ceiling: drafts, judges, controls and the re-judge reserve."""
    total: float = (
        n_requests * DRAFTER_BUDGET + n_requests * JUDGE_BUDGET + CONTROL_JUDGE_CALLS * JUDGE_BUDGET + REJUDGE_RESERVE_CALLS * REJUDGE_BUDGET
    )
    return round(total, 2)


@dataclass(frozen=True)
class CallResult:
    ok: bool
    cost_usd: float
    text: str


@dataclass(frozen=True)
class JudgeResult:
    ok: bool
    cost_usd: float
    facts: dict[str, FactAnswer] = field(default_factory=dict)
    acceptance: dict[str, str] = field(default_factory=dict)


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
        "- specified: the spec states the fact in substance. Quote the exact sentence or phrase from the specs, copied verbatim.\n"
        "- blurred: the spec mentions it but weakens it (a vague phrase, a missing value or condition).\n"
        "- missing: the spec does not state it.\n"
        'Return {"facts": [{"id": "...", "verdict": "specified|blurred|missing", "quote": "..."}], '
        '"acceptance": [{"fr": "FR-n", "verdict": "observable|restated"}]}. '
        "For acceptance, judge each FR's acceptance criteria: observable means a test could check it; "
        "restated means it only repeats the requirement.\n"
        f"Facts:\n{listing}\n\n{body}"
    )


# --- real calls (paid; reached only through --live) -----------------------------------------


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
    except (subprocess.TimeoutExpired, OSError):
        return CallResult(False, budget, "")  # unknown cost: charged at the full ceiling
    cost, text = _envelope(proc.stdout, budget)
    docs: dict[str, str] | None = parse_drafts(text, (CLARIFY_DOC[spec.path], *SUPPORT_DOCS))
    if proc.returncode != 0 or docs is None:
        return CallResult(False, cost, text)
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, body in docs.items():
        (out_dir / name).write_text(body)
    return CallResult(True, cost, text)


def openrouter_judge(spec: RequestSpec, texts: dict[str, str], facts: tuple[Fact, ...], budget: float) -> JudgeResult:
    """One judge call through judge_openrouter.py. The override CICADAS_EVAL_JUDGE_CMD, if set, replaces it
    with a command that prints bare JSON (no cost), which is then charged at the full ceiling."""
    override: str | None = os.environ.get("CICADAS_EVAL_JUDGE_CMD")
    cmd: list[str] = override.split() if override else [sys.executable, "-I", str(JUDGE_ADAPTER), "--max-budget-usd", f"{budget:.2f}"]
    try:
        proc = subprocess.run(cmd, input=judge_prompt(texts, facts), capture_output=True, text=True, timeout=900)
    except (subprocess.TimeoutExpired, OSError):
        return JudgeResult(False, budget)
    if override:
        cost, text = budget, proc.stdout
    else:
        cost, text = _envelope(proc.stdout, budget)
    start, end = text.find("{"), text.rfind("}")
    if proc.returncode != 0 or start < 0 or end < 0:
        return JudgeResult(False, cost)
    try:
        obj: dict = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return JudgeResult(False, cost)
    answers: dict[str, FactAnswer] = parse_fact_answers(obj, tuple(f.id for f in facts))
    acceptance: dict[str, str] = {str(a.get("fr", "")): str(a.get("verdict", "")) for a in obj.get("acceptance", []) if isinstance(a, dict)}
    return JudgeResult(True, cost, answers, acceptance)


# --- orchestration: no paid call is made here directly -----------------------------------


def run_live(cfg: LiveConfig, draft_fn: DraftFn, judge_fn: JudgeFn, workroot: Path) -> tuple[RunRecord, dict[str, str]]:
    """Draft, judge and resolve each request, then run the two controls on the first draft.

    Returns the pass-rule record and each fact's status (ok, miss or unconfirmed).
    """
    budget = Budget(cfg.cap_usd)
    rec = RunRecord(cap_usd=cfg.cap_usd)
    statuses: dict[str, str] = {}
    first: tuple[RequestSpec, dict[str, str]] | None = None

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
        texts: dict[str, str] | None = texts_from_dir(workdir / "out", spec)
        if not draft.ok or texts is None:
            rec.incomplete.append(name)
            continue
        rec.structural += [f"{name}: {m}" for m in structural_failures(workdir / "out", spec)]
        rec.forbid += [f"{name}: {p}" for p in forbid_hits(spec, texts)]
        if not budget.can_afford(JUDGE_BUDGET):
            rec.cap_stopped = True
            rec.incomplete.append(f"{name}: judge not run")
            continue
        jr: JudgeResult = judge_fn(spec, texts, spec.facts, JUDGE_BUDGET)
        budget.charge(jr.cost_usd)
        if not jr.ok:
            rec.incomplete.append(f"{name}: judge failed")
            continue

        def rejudge(fid: str, spec: RequestSpec = spec, texts: dict[str, str] = texts) -> FactAnswer | None:
            return _single(judge_fn, spec, texts, spec.fact(fid), budget)

        status: dict[str, str] = resolve_facts(jr.facts, joined(texts), rejudge)
        for fid, s in status.items():
            statuses[f"{name} {fid}"] = s
            if s == "miss":
                rec.misses.append(f"{name} {fid}")
            elif s == "unconfirmed":
                rec.unconfirmed.append(f"{name} {fid}")
        if first is None:
            first = (spec, texts)

    rec.controls = dict.fromkeys(CONTROLS)
    if first is not None:
        spec, texts = first
        anchored: Fact = next(f for f in spec.facts if f.kind == "must" and f.anchor is not None)
        if budget.can_afford(JUDGE_BUDGET):
            mutated: dict[str, str] = drop_fact(texts, anchored)
            jr = judge_fn(spec, mutated, spec.facts, JUDGE_BUDGET)
            budget.charge(jr.cost_usd)
            if jr.ok:
                first_answer: FactAnswer = jr.facts.get(anchored.id, FactAnswer("missing", ""))
                st: dict[str, str] = resolve_facts(
                    {anchored.id: first_answer},
                    joined(mutated),
                    lambda fid: _single(judge_fn, spec, mutated, anchored, budget),
                )
                c1: str | None = st.get(anchored.id)
                rec.controls["C1"] = None if c1 == "unconfirmed" else (c1 == "miss")
        if budget.can_afford(JUDGE_BUDGET):
            blurred, fr_id = blur_acceptance(texts, CLARIFY_DOC[spec.path])
            if fr_id is not None:
                jr2 = judge_fn(spec, blurred, spec.facts, JUDGE_BUDGET)
                budget.charge(jr2.cost_usd)
                verdict: str | None = jr2.acceptance.get(fr_id) if jr2.ok else None
                rec.controls["C2"] = None if verdict is None else verdict == "restated"
    rec.spent_usd = budget.spent_usd
    return rec, statuses


def _single(judge_fn: JudgeFn, spec: RequestSpec, texts: dict[str, str], fact: Fact, budget: Budget) -> FactAnswer | None:
    """One single-fact re-judge. None when the budget cannot pay for it or the call failed."""
    if not budget.can_afford(REJUDGE_BUDGET):
        return None
    one: JudgeResult = judge_fn(spec, texts, (fact,), REJUDGE_BUDGET)
    budget.charge(one.cost_usd)
    return one.facts.get(fact.id, FactAnswer("missing", "")) if one.ok else None


def judge_model() -> str:
    return os.environ.get("CICADAS_SPEC_QUALITY_JUDGE_MODEL", DEFAULT_JUDGE_MODEL)


def drafter_model() -> str:
    return os.environ.get("CICADAS_SPEC_QUALITY_DRAFTER_MODEL", DEFAULT_DRAFTER_MODEL)
