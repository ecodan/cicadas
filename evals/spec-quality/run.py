# Copyright 2026 Cicadas Contributors
# SPDX-License-Identifier: Apache-2.0
"""Spec-quality smoke check.

    python3 evals/spec-quality/run.py                       offline tier over saved examples (free)
    python3 evals/spec-quality/run.py --dry-run             plan and worst-case cost (free)
    python3 evals/spec-quality/run.py --live --max-usd 10   live run (paid, capped)

Exit codes: 0 pass, 1 fail, 2 configuration error, 3 invalid (a planted control was not caught; the judge
cannot be trusted), and for the offline tier 3 also means pending (some requests have no saved examples).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

HERE: Path = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from checks import (  # noqa: E402
    FIXTURES,
    REQUESTS,
    RequestSpec,
    RunRecord,
    forbid_hits,
    load_request,
    offline_fact_misses,
    structural_failures,
    texts_from_dir,
    verdict,
)
from live import (  # noqa: E402
    DRAFTER_BUDGET,
    JUDGE_BUDGET,
    CallResult,
    JudgeResult,
    LiveConfig,
    claude_draft,
    drafter_model,
    judge_model,
    openrouter_judge,
    redact,
    run_live,
    worst_case_usd,
)

RUNS_DIR: Path = HERE / "runs"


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
    for name in requests:
        print(f"  {name}: 1 drafter call (<= ${DRAFTER_BUDGET:.2f}, Claude Code), 1 judge call (<= ${JUDGE_BUDGET:.2f}, OpenRouter)")
    print("  controls C1, C2: 2 judge calls, plus re-judges drawn from the same pool")
    print("  an unusable judge reply is retried once from the same cap, only while both controls stay affordable;")
    print("  the worst case above counts first attempts, and the cap refuses anything past $" + f"{cap:.2f}")
    print(f"  drafter model: {drafter_model()}   judge model: {judge_model()}")
    wc: float = worst_case_usd(len(requests))
    print(f"  worst case: ${wc:.2f}   cap: ${cap:.2f}   {'within cap' if wc <= cap + 1e-9 else 'EXCEEDS cap'}")


def live(requests: tuple[str, ...], cap: float) -> int:
    if not (os.environ.get("OPENROUTER_API_KEY") or "").strip():
        print("OPENROUTER_API_KEY is not set; the judge cannot run. Nothing was called.")
        return 2
    if cap <= 0:
        print("--max-usd must be positive.")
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
    write_calls(run_dir, rec.calls)
    write_report(run_dir, cfg, rec, statuses, status, reasons, spend)
    print(f"verdict: {status}")
    for r in reasons:
        print(f"  - {r}")
    print(f"spend: Claude ${spend['claude']:.2f}, OpenRouter ${spend['openrouter']:.4f}, total ${rec.spent_usd:.2f} of ${cap:.2f}")
    print(f"report: {run_dir / 'report.md'}")
    return {"pass": 0, "fail": 1, "invalid": 3}[status]


def write_calls(run_dir: Path, calls: list[dict[str, object]]) -> None:
    """Every paid call with its raw reply, one JSON object per line. The key is redacted again here as a last check."""
    with (run_dir / "calls.jsonl").open("w") as out:
        for call in calls:
            out.write(redact(json.dumps(call, ensure_ascii=False)) + "\n")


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
        *[f"- {c}: {'caught' if v else ('not caught' if v is False else 'not run')}" for c, v in rec.controls.items()],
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
    ]
    for c in rec.calls:
        answers = c.get("answers")
        if not isinstance(answers, dict):
            continue
        for fid, (v, q) in answers.items():
            if v != "specified":
                lines.append(f"- {c['request']} {fid}: judge said `{v}`; quote: {q!r}")
    (run_dir / "report.md").write_text("\n".join(lines) + "\n")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Spec-quality smoke check (see evals/spec-quality/README.md).")
    ap.add_argument("--live", action="store_true", help="draft and judge live (paid)")
    ap.add_argument("--dry-run", action="store_true", help="print the plan and worst-case cost; no calls")
    ap.add_argument("--max-usd", type=float, default=10.0, help="total spend cap for a live run (default 10)")
    ap.add_argument("--request", action="append", choices=REQUESTS, help="run only this request (repeatable)")
    args = ap.parse_args(argv)
    requests: tuple[str, ...] = tuple(args.request) if args.request else REQUESTS
    if args.dry_run:
        plan(requests, args.max_usd)
        return 0
    if args.live:
        return live(requests, args.max_usd)
    return offline(requests)


if __name__ == "__main__":
    sys.exit(main())
