# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""Spec-quality smoke check.

    python3 evals/spec-quality/run.py                       offline tier over saved examples (free)
    python3 evals/spec-quality/run.py --dry-run             plan and worst-case cost (free)
    python3 evals/spec-quality/run.py --live                live run (paid, default cap $3)
    python3 evals/spec-quality/run.py --controls-only       the control gate alone (paid, default cap $0.25)

Exit codes: 0 pass, 1 fail, 2 configuration error, 3 invalid (the control gate did not pass: the good copy was
flagged or a planted control was not caught; the judge cannot be trusted), and for the offline tier 3 also means
pending (some requests have no saved examples).
"""

from __future__ import annotations

import argparse
import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

HERE: Path = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import checks  # noqa: E402
from checks import (  # noqa: E402
    CONTROLS,
    FIXTURES,
    REQUESTS,
    RequestSpec,
    RunRecord,
    control_state,
    forbid_hits,
    load_request,
    offline_fact_misses,
    requirement_ids,
    structural_failures,
    texts_from_dir,
    verdict,
)
from live import (  # noqa: E402
    CONTROLS_CAP,
    DRAFTER_BUDGET,
    GOOD_COPY,
    JUDGE_BUDGET,
    MAJORITY,
    TRIAL_CAP,
    VOTES,
    CallResult,
    JudgeResult,
    LiveConfig,
    claude_draft,
    control_texts,
    controls_worst_case_usd,
    drafter_model,
    gate_passed,
    judge_model,
    openrouter_judge,
    run_controls_only,
    run_live,
    run_trial,
    worst_case_usd,
    wrong_votes,
)

RUNS_DIR: Path = HERE / "runs"
LIVE_CAP: float = 3.0  # default --live cap: the worst case is $2.61 (three requests, every call at its ceiling, one retry each)


def offline(requests: tuple[str, ...]) -> int:
    rc: int = 0
    seen: int = 0
    for name in requests:
        spec: RequestSpec = load_request(name)
        examples: Path = FIXTURES / name / "examples"
        texts: dict[str, str] | None = texts_from_dir(examples, spec) if examples.exists() else None
        if texts is None:
            print(f"{name}: PENDING (no saved examples; the live run has not been approved and reviewed)")
            continue
        seen += 1
        problems: list[str] = structural_failures(examples, spec)
        problems += [f"forbidden pattern: {p}" for p in forbid_hits(spec, texts)]
        problems += [f"anchor missing: {fid}" for fid in offline_fact_misses(spec, texts)]
        print(f"{name}: {'PASS' if not problems else 'FAIL'}")
        for p in problems:
            print(f"  - {p}")
        if problems:
            rc = 1
    if rc:
        return 1
    return 0 if seen == len(requests) else 3


def plan(requests: tuple[str, ...], cap: float) -> None:
    print("Plan (no model call is made):")
    print("  gate first: the good copy, control C1 (fact F5 removed) and control C2 (FR-1.1 criteria vague)")
    print("  any gate failure stops the run as invalid before a draft is paid for")
    for name in requests:
        print(f"  {name}: 1 drafter call (<= ${DRAFTER_BUDGET:.2f}, Claude Code), {VOTES} judge calls (<= ${JUDGE_BUDGET:.2f} each, OpenRouter)")
    print(f"  each spec set is judged {VOTES} times and the majority decides; an unusable reply is retried once; all draw from the same cap")
    print(f"  drafter model: {drafter_model()}   judge model: {judge_model()}")
    wc: float = worst_case_usd(requests)
    print(f"  worst case (every call at its ceiling, one retry per judge call): ${wc:.2f}")
    print(f"  cap: ${cap:.2f}   {'the worst case is within the cap' if wc <= cap + 1e-9 else 'the cap refuses calls past it'}")


def plan_controls(cap: float) -> None:
    print("Plan (no model call is made):")
    print(f"  control gate only: good copy, C1, C2, each judged {VOTES} times (<= ${JUDGE_BUDGET:.2f} each, OpenRouter)")
    print(f"  first attempts at the ceiling: ${controls_worst_case_usd() / 2:.2f}; with one retry per judge call: ${controls_worst_case_usd():.2f}")
    print(f"  cap: ${cap:.2f}   the cap refuses any call it cannot pay for, so a retry is paid only if it fits")


def gate_lines(records: list[RunRecord], passes: list[bool]) -> list[str]:
    out: list[str] = []
    for i, (rec, ok) in enumerate(zip(records, passes, strict=True)):
        reasons: list[str] = list(rec.gate_failures) + [f"{c} {control_state(rec, c)}" for c in CONTROLS if rec.controls.get(c) is not True]
        if rec.cap_stopped:
            reasons.append("stopped by the spend cap")
        out.append(f"- gate {i + 1}: pass" if ok else f"- gate {i + 1}: fail ({'; '.join(reasons)})")
    return out


def judge_trial(gates: int, cap: float) -> int:
    """The whole control gate `gates` times on the judge model from the environment. A judge is usable only if every
    one of ten gates passes. Every wrong vote is written to the report."""
    if not _judge_key_set():
        return 2
    if cap <= 0 or gates < 1:
        print("--judge-trial needs a positive number of gates and a positive cap.")
        return 2
    if cap <= JUDGE_BUDGET:
        print(f"--max-usd must be more than one judge call's ceiling (${JUDGE_BUDGET:.2f}); nothing was called.")
        return 2
    stamp: str = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    run_dir: Path = RUNS_DIR / f"{stamp}-trial"
    run_dir.mkdir(parents=True, exist_ok=True)
    spend: dict[str, float] = {"openrouter": 0.0}

    def judge_fn(spec: RequestSpec, texts: dict[str, str], facts: tuple[Any, ...], budget: float) -> JudgeResult:
        res: JudgeResult = openrouter_judge(spec, texts, facts, budget)
        spend["openrouter"] += res.cost_usd
        return res

    records = run_trial(gates, cap, judge_fn, run_dir)
    good_body: str = checks.joined(control_texts(GOOD_COPY))
    passes: list[bool] = [gate_passed(r) for r in records]
    good_texts: dict[str, str] = control_texts(GOOD_COPY)
    reqs: list[str] = requirement_ids(good_texts.get("prd.md", good_texts.get("technical-brief.md", "")))
    wrong: list[tuple[int, str]] = [(i + 1, w) for i, r in enumerate(records) for w in wrong_votes(r.calls, good_body, reqs)]
    capped: bool = any(r.cap_stopped for r in records)
    usable: bool = gates >= 10 and all(passes) and not capped
    spent: float = records[-1].spent_usd
    lines: list[str] = [
        f"# Judge trial {run_dir.name}",
        "",
        f"Judge `{judge_model()}` (OpenRouter). Gates {gates}, cap ${cap:.2f}. Spend ${spent:.4f}.",
        f"Gates passed: {sum(passes)} of {gates}. Usable: {'yes' if usable else 'no'} (the bar is all 10 of 10 gates).",
        f"Stopped by the spend cap: {'yes, so the trial counts as not passing' if capped else 'no'}.",
        "",
        "## Gates",
        "",
        *gate_lines(records, passes),
        "",
        "## Wrong votes",
        "",
        *[f"- gate {g}: {w}" for g, w in wrong],
        "",
    ]
    (run_dir / "report.md").write_text("\n".join(lines) + "\n")
    print(f"gates passed: {sum(passes)} of {gates}; wrong votes: {len(wrong)}; usable: {'yes' if usable else 'no'}")
    print(f"spend: OpenRouter ${spend['openrouter']:.4f} of ${cap:.2f}")
    print(f"report: {run_dir / 'report.md'}")
    return 0 if usable else 1


def _judge_key_set() -> bool:
    if (os.environ.get("OPENROUTER_API_KEY") or "").strip():
        return True
    print("OPENROUTER_API_KEY is not set; the judge cannot run. Nothing was called.")
    return False


def controls_only(cap: float) -> int:
    """The control gate alone: the good copy, C1 and C2 through the judge. No drafter is called."""
    if not _judge_key_set():
        return 2
    if cap <= 0:
        print("--max-usd must be positive.")
        return 2
    if cap <= JUDGE_BUDGET:
        print(f"--max-usd must be more than one judge call's ceiling (${JUDGE_BUDGET:.2f}); nothing was called.")
        return 2
    stamp: str = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    run_dir: Path = RUNS_DIR / f"{stamp}-controls"
    run_dir.mkdir(parents=True, exist_ok=True)
    spend: dict[str, float] = {"openrouter": 0.0}

    def judge_fn(spec: RequestSpec, texts: dict[str, str], facts: tuple[Any, ...], budget: float) -> JudgeResult:
        res: JudgeResult = openrouter_judge(spec, texts, facts, budget)
        spend["openrouter"] += res.cost_usd
        return res

    rec: RunRecord = run_controls_only(cap, judge_fn, run_dir)
    status, reasons = verdict(rec)
    if status == "pass":
        reasons = ["control gate passed: good copy clean, C1 and C2 caught"]
    lines: list[str] = [
        f"# Spec-quality control gate {run_dir.name}",
        "",
        f"Verdict: **{status}**",
        "",
        *[f"- {r}" for r in reasons],
        "",
        f"Judge `{judge_model()}` (OpenRouter). Cap ${cap:.2f}. Spend: OpenRouter ${spend['openrouter']:.4f}, total ${rec.spent_usd:.4f}.",
        "",
        "## Calls",
        "",
        *[f"- {c['request']} {c['call']} attempt {c['attempt']}: ok={c['ok']} cost=${float(str(c['cost'])):.4f}" for c in rec.calls],
        "",
    ]
    (run_dir / "report.md").write_text("\n".join(lines) + "\n")
    print(f"verdict: {status}")
    for r in reasons:
        print(f"  - {r}")
    print(f"spend: OpenRouter ${spend['openrouter']:.4f}, total ${rec.spent_usd:.4f} of ${cap:.2f}")
    print(f"report: {run_dir / 'report.md'}")
    return {"pass": 0, "fail": 1, "invalid": 3}[status]


def live(requests: tuple[str, ...], cap: float) -> int:
    if not _judge_key_set():
        return 2
    if cap <= 0:
        print("--max-usd must be positive.")
        return 2
    if cap <= JUDGE_BUDGET:
        print(f"--max-usd must be more than one judge call's ceiling (${JUDGE_BUDGET:.2f}); nothing was called.")
        return 2
    stamp: str = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    run_dir: Path = RUNS_DIR / stamp
    run_dir.mkdir(parents=True, exist_ok=True)
    cfg: LiveConfig = LiveConfig(cap, drafter_model(), judge_model(), requests, run_dir)

    spend: dict[str, float] = {"claude": 0.0, "openrouter": 0.0}

    def draft_fn(spec: RequestSpec, workdir: Path, budget: float) -> CallResult:
        res: CallResult = claude_draft(spec, workdir, budget, cfg.drafter_model)
        spend["claude"] += res.cost_usd
        return res

    def judge_fn(spec: RequestSpec, texts: dict[str, str], facts: tuple[Any, ...], budget: float) -> JudgeResult:
        res: JudgeResult = openrouter_judge(spec, texts, facts, budget)
        spend["openrouter"] += res.cost_usd
        return res

    rec, statuses = run_live(cfg, draft_fn, judge_fn, run_dir)
    status, reasons = verdict(rec)
    write_report(run_dir, cfg, rec, statuses, status, reasons, spend)
    print(f"verdict: {status}")
    for r in reasons:
        print(f"  - {r}")
    print(f"spend: Claude ${spend['claude']:.2f}, OpenRouter ${spend['openrouter']:.4f}, total ${rec.spent_usd:.2f} of ${cap:.2f}")
    print(f"report: {run_dir / 'report.md'}")
    return {"pass": 0, "fail": 1, "invalid": 3}[status]


def acceptance_lines(calls: list[dict[str, object]]) -> list[str]:
    """Advisory, not part of the verdict: each usable judge vote's acceptance verdict per requirement, and the majority
    (observable or restated on at least MAJORITY votes). S6 (nothing invented) is dropped from this version."""
    groups: dict[tuple[str, str], list[dict[str, object]]] = {}
    for c in calls:
        label: str = str(c.get("call", ""))
        if not c.get("ok") or not isinstance(c.get("acceptance"), dict):
            continue
        copy: str = label.partition(" vote ")[0]
        groups.setdefault((str(c["request"]), copy), []).append(c)
    out: list[str] = ["## Acceptance votes (advisory: not part of the verdict; S6 dropped)", ""]
    for (name, copy), votes in groups.items():
        reqs: list[str] = sorted({fr for v in votes for fr in v["acceptance"]})  # type: ignore[attr-defined]
        for fr in reqs:
            values: list[str] = [str(v["acceptance"].get(fr)) for v in votes]  # type: ignore[attr-defined]
            majority: str = next((x for x in ("observable", "restated") if values.count(x) >= MAJORITY), "no majority")
            out.append(f"- {name} {copy} {fr}: votes {', '.join(values)}; majority {majority}")
    if not groups:
        out.append("- no usable acceptance votes")
    out.append("")
    return out


def write_report(
    run_dir: Path,
    cfg: LiveConfig,
    rec: RunRecord,
    statuses: dict[str, str],
    status: str,
    reasons: list[str],
    spend: dict[str, float],
) -> None:
    lines: list[str] = [
        f"# Spec-quality live run {run_dir.name}",
        "",
        f"Verdict: **{status}**",
        "",
        *[f"- {r}" for r in reasons],
        "",
        f"Models: drafter `{cfg.drafter_model}` (Claude Code), judge `{cfg.judge_model}` (OpenRouter).",
        f"Cap ${cfg.cap_usd:.2f}. Spend: Claude ${spend['claude']:.2f}, OpenRouter ${spend['openrouter']:.4f}, total ${rec.spent_usd:.2f}.",
        "",
        "## Controls",
        "",
        *[f"- {c}: {control_state(rec, c)}" for c in rec.controls],
        "",
        "## Facts",
        "",
        *[f"- {key}: {s}" for key, s in statuses.items()],
        "",
        "## Calls",
        "",
        *[f"- {c['request']} {c['call']} attempt {c['attempt']}: ok={c['ok']} cost=${float(str(c['cost'])):.4f}" for c in rec.calls],
        "",
        "## Unusable replies",
        "",
        *[f"- {c['request']} {c['call']} attempt {c['attempt']}: {c['reason']} (raw reply in calls.jsonl)" for c in rec.calls if not c["ok"]],
        "",
        "## Votes that did not say specified",
        "",
    ]
    for c in rec.calls:
        answers = c.get("answers")
        if not isinstance(answers, dict):
            continue
        for fid, (v, q) in answers.items():
            if v != "specified":
                lines.append(f"- {c['request']} {fid}: judge said `{v}`; quote: {q!r}")
    lines.append("")
    lines.extend(acceptance_lines(rec.calls))
    (run_dir / "report.md").write_text("\n".join(lines) + "\n")


def resolve_request(value: str) -> str:
    """Accept a full request name ("04-tech-sqlite") or its number prefix ("04")."""
    if value in REQUESTS:
        return value
    matches: list[str] = [r for r in REQUESTS if r.split("-", 1)[0] == value]
    if len(matches) != 1:
        raise argparse.ArgumentTypeError(f"unknown request {value!r}; choose from {', '.join(REQUESTS)}")
    return matches[0]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Spec-quality smoke check (see evals/spec-quality/README.md).")
    ap.add_argument("--live", action="store_true", help="draft and judge live (paid)")
    ap.add_argument("--dry-run", action="store_true", help="print the plan and worst-case cost; no calls")
    ap.add_argument("--controls-only", action="store_true", help="run only the control gate (paid, default cap $0.25)")
    ap.add_argument("--max-usd", type=float, default=None, help="total spend cap (default 3 for --live, 0.25 for --controls-only)")
    ap.add_argument("--request", action="append", type=resolve_request, help="run only this request, by name or number, e.g. 04 (repeatable)")
    ap.add_argument("--judge-trial", type=int, metavar="N", help="run the whole control gate N times on the judge model (paid, default cap $0.50)")
    args = ap.parse_args(argv)
    requests: tuple[str, ...] = tuple(args.request) if args.request else REQUESTS
    if args.judge_trial is not None:
        trial_cap: float = args.max_usd if args.max_usd is not None else TRIAL_CAP
        if args.dry_run:
            print(f"Plan: {args.judge_trial} control gates on {judge_model()}; {VOTES} judge calls per spec set; cap ${trial_cap:.2f}; no call made")
            return 0
        return judge_trial(args.judge_trial, trial_cap)
    if args.controls_only:
        cap: float = args.max_usd if args.max_usd is not None else CONTROLS_CAP
        if args.dry_run:
            plan_controls(cap)
            return 0
        return controls_only(cap)
    cap = args.max_usd if args.max_usd is not None else LIVE_CAP
    if args.dry_run:
        plan(requests, cap)
        return 0
    if args.live:
        return live(requests, cap)
    return offline(requests)


if __name__ == "__main__":
    sys.exit(main())
