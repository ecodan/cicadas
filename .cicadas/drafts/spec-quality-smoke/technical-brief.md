---
summary: "Add evals/spec-quality/: an offline tier that protects the Cicadas checks and rubrics (free, in the normal unittest run) and a live tier that drafts three requests with the real emergence instructions and judges every must-survive fact against its source sentence (hard cap $10 per run). Any confirmed lost or blurred requirement fails the run. Reuses rubric.run_deterministic and the headless scenarios. Nothing is built yet."
phase: "clarify"
when_to_load:
  - "When implementing, reviewing or running the spec-quality smoke eval, its runner, or its pass/fail rule."
  - "When deciding whether Cicadas drafting instructions, templates or rubrics have regressed."
depends_on: []
modules:
  - "evals/spec-quality/ (new)"
  - "tests/test_spec_quality.py (new)"
  - "src/cicadas/scripts/rubric.py (read only, reused)"
  - "src/cicadas/emergence/ (read only, passed to the drafter)"
index:
  problem: "## Problem Statement"
  goals_non_goals: "## Goals and Non-Goals"
  affected_modules: "## Affected Modules"
  success_criteria: "## Success Criteria"
  requirements: "## Functional Requirements and Acceptance Criteria"
  risks_rollback: "## Risks and Rollback"
  observability_testing: "## Observability and Testing Expectations"
  salvage: "## Salvage from Long-Specs"
  not_told: "## What This Will Not Tell You"
  open_questions: "## Open Questions"
next_section: "Problem Statement"
---

# Technical Brief: Spec-Quality Smoke Check

## Problem Statement

Nothing checks that Cicadas drafts keep what a request asked for. The Long-Specs trial found averaged judge scores barely moved while specific requirements disappeared (95 requirements in 11 briefs became 76 under lean templates). Its judges were never checked against human labels, and it cost about $160. We need a small, repeatable check that answers: do the Cicadas drafting instructions, templates and rubrics still produce solid specs?

## Goals and Non-Goals

Goals: define "solid" as checkable properties; a few fixed requests with facts that must survive (see `fixture-plan.md`); an offline tier and a live tier with a hard cap; a pass rule fixed before the first live run; seeded defects that prove the eval can fail; one command per tier.

Non-goals: testing whether agents follow the interactive workflow; new frameworks or dependencies (stdlib only); CI; changing templates, rubrics, emergence instructions or SKILL.md; measuring whether specs lead to working code; pushing, kicking off, or any paid run while drafting.

## Affected Modules

- `evals/spec-quality/` (new): `run.py` (runner), `checks.py` (offline checks), `fixtures/<request>/` (`request.md`, `facts.json`, later `examples/`), `README.md`.
- `tests/test_spec_quality.py` (new): the offline tier as unittest.
- Read only: `src/cicadas/scripts/rubric.py`, `src/cicadas/emergence/` (clarify, approach, tasks), `src/cicadas/templates/`, `src/cicadas/rubrics/`, `evals/headless/scenarios/`, `evals/headless/fixture-repo/`.

## Success Criteria

- The offline tier passes on saved examples and fails on each seeded defect, with no network or model call, in under a minute.
- A live run stays within its cap, prints each fact's verdict with its quote, and ends with pass or fail under the fixed rule.

## Functional Requirements and Acceptance Criteria

### FR-1 "Solid" as checkable properties

| ID | Property | Kind |
|---|---|---|
| S1 | Structure: every blocking rubric criterion passes for the clarify document, approach and tasks | deterministic |
| S2 | Must-survive facts: each fact is stated in the spec set, with a quote | judged, every fact, quote verified |
| S3 | Must-not constraints kept | `forbid` regex offline; judged live |
| S4 | Coverage: every `FR-n` or `FR-X.Y` has acceptance criteria and a task citing it | deterministic |
| S5 | Acceptance criteria are observable, not restatements | judged; advisory until hand labels |
| S6 | Nothing invented beyond the request | judged; advisory until hand labels |

Acceptance criteria:
- Each row names one check a test can call. S1 and S4 never call a model.

### FR-2 Fixed requests

Three live requests, each with its facts in `fixture-plan.md`: 01 (`prd.md`), 04 (`technical-brief.md`), 09 (`prd.md`). Spare request 07 is listed and not run.

Acceptance criteria:
- Each fact has a source quote from `request.md`, a kind (`must` or `must-not`) and an offline anchor.
- Anchors match their own request's example only (checked offline).

### FR-3 Offline tier protects checks and rubrics, not drafting

`python3 -m unittest discover -s tests/` runs `rubric.run_deterministic` (S1, S4), the offline anchors and `forbid` (S2 and S3, loosely) over saved examples. Because it reads saved examples, a worse template or worse instructions would not fail it. Only the live run tests drafting.

Acceptance criteria:
- Saved examples pass; a missing example or unreadable rubric fails the suite.
- No network, key or model call; under one minute.

### FR-4 Live tier drafts with the real instructions and judges every fact

`python3 evals/spec-quality/run.py --live --max-usd 10`:
- The drafter gets the emergence modules for the scored documents, read from `src/cicadas/emergence/` rather than copied: `clarify.md` (which writes `prd.md` or `technical-brief.md` per profile), `approach.md` and `tasks.md`. It also gets the matching templates and rubrics and the fixture repo read only. It runs non-interactively with no human, as headless runs do.
- The judge, one call per request, checks every fact against its source sentence. It returns `specified`, `blurred` or `missing`, and for `specified` a quote. The runner verifies the quote appears in the draft after whitespace normalization. A quote that does not appear counts as unverified.
- Re-judge: each `blurred`, `missing` or unverified fact is re-judged once, alone, with a single-fact call. A fact still not `specified` with a verified quote after that is a confirmed miss.
- Budget: when the reserve is exhausted, a fact that could not be re-judged is a confirmed miss. The run never exceeds the cap.

Spend, worst case (estimate of the ceiling, the budget flags set it):

| Item | Calls | Per call | Total |
|---|---|---|---|
| Drafter (3 requests) | 3 | $2.00 | $6.00 |
| Judge (3 requests) | 3 | $0.50 | $1.50 |
| Controls C1, C2 | 2 | $0.50 | $1.00 |
| Re-judge reserve | up to 3 | $0.50 | $1.50 |
| **Worst case** | | | **$10.00** |

Four requests do not fit: the same arithmetic with a fourth drafter call and judge call gives $12.50. So three requests, and the cap stays at $10. Expected cost, an estimate: the emergence modules add about 6,000 input tokens per drafter call, so $1.00 to $1.50 per drafter call is plausible; the expected total is about $4 to $6. The Long-Specs ledger averaged about $0.19 per call on a lighter workload. The first approved run measures the real figure.

Acceptance criteria:
- `--dry-run` prints planned calls and the worst case with no model call.
- `--max-usd 0.01` exits before any call.
- The report prints each call's cost and the total, which never exceeds `--max-usd`.
- A drafter stopped by its budget is an incomplete draft and fails the run.

### FR-5 Pass/fail rule fixed in advance

A live run passes only if all hold. Constants live in one block in `run.py`, committed before the first live run:
1. Zero blocking S1 failures on every draft.
2. Zero S4 failures on every draft.
3. Zero `forbid` hits.
4. Zero confirmed misses across all facts (S2 and judged S3 must-nots), after re-judge.
5. Both controls (FR-6) caught.
6. Spend within `--max-usd`, and no incomplete draft.

S5 and S6 are reported and gate only after the hand labels in Open Questions exist.

Noise: one sample per request, with no automatic rerun, since a rerun after a failure picks the better of two draws. The re-judge absorbs one judge flip; a fact flagged twice is a real miss. A failed run is reported as failed. The one residual risk is a judge that says `specified` for a blurred fact, which the quote check and the hand labels are meant to catch.

Acceptance criteria:
- The rule is a pure function over recorded verdicts, unit-tested: a confirmed miss fails; an unconfirmed fact (no budget) fails; a re-judge that confirms `specified` with a verified quote passes.

### FR-6 Seeded defects prove the eval can fail

Offline, each applied to a copy of a clean example in a temp directory:
- M1 delete one fact's sentence: the offline anchor reports a miss.
- M2 remove acceptance criteria from one `FR-n`: `frs-have-acceptance` fails.
- M3 remove one requirement citation from all tasks: `tasks.cover-requirements` fails.
- M4 insert a banned placeholder marker: `no-placeholders` fails.
- M5 remove one partition's `**Modules**` line: `partitions-have-modules` fails.
- M6 add `pip install` to the SQLite spec: `forbid` reports it.
- M7 blur one fact to a vague phrase: the offline anchor misses it.

Live, once per run, on the first accepted draft:
- C1 delete one fact's sentence: the judge must return `missing`, and the re-judge must confirm it.
- C2 replace one requirement's acceptance with "works correctly": S5 must fail.

Acceptance criteria:
- Every M case is caught by its target. If the judge passes C1 or C2, the run is invalid, not passed.

### FR-7 Commands and when to run

- Offline: `python3 -m unittest discover -s tests/`, automatic and free.
- Live: `python3 evals/spec-quality/run.py --live --max-usd 10`. Add `--dry-run` or `--request 04` as needed.

Run the live tier before a change to emergence instructions, templates, rubrics or SKILL.md, before a release that changes drafting, and on request. Not per commit, not in CI.

Acceptance criteria: `evals/spec-quality/README.md` names both commands in under 15 lines.

### FR-8 Salvage from Long-Specs

Keep, committed to `evals/headless/reports/` before the worktree is deleted: `lean-templates-trial.md`, `spec-length.md`, `section-ablation.md`. Keep `lean-templates-trial.patch` as a record only. Use `evals/spec-length/tools/prepare.py`'s deleted-fact control as an idea only. Discard the rest, including the 264 unreviewed labels and the `lean-tech-specs` drafts. The `.env` is not read. Full table in the report file.

Acceptance criteria: the three reports are committed before the worktree is deleted.

## Risks and Rollback

- **Spend overrun:** per-call budgets, a running total, and a refusal of unaffordable calls. Rollback: delete `evals/spec-quality/runs/`.
- **Judge drift:** a model change moves S2. Controls run every time; each report records the judge model.
- **Drafter ignores instructions:** shows as structural or fact failures, the signal wanted. Fix the instructions or the request, not the rubric, unless the owner decides.
- **Examples go stale:** refresh only by an approved live run, and say so in the report.
- **Estimate wrong:** the $4 to $6 is an estimate until measured.

## Observability and Testing Expectations

- Each live run writes `evals/spec-quality/runs/<timestamp>/` with drafts, judge JSON with quotes, re-judge records, `report.md` and cost. Add `runs/` to `.gitignore`.
- Tests use real temp directories and files.

## Salvage from Long-Specs

Worktree: `/Users/dan/orca/workspaces/cicadas/Long-Specs`. Its `.env` is not read. Full table in the report file.

## What This Will Not Tell You

- Whether specs lead to working code (no build runs).
- Whether judges agree with humans until about 40 hand labels exist; S5 and S6 stay advisory until then.
- Whether the interactive workflow is followed. The live drafter runs the three phases in one non-interactive call, so it does not test the owner dialogue.
- Drafting quality beyond three requests, one sample each.
- Whether the spend estimate holds before the first approved run.

## Open Questions

1. **Fourth request.** Stay at three (recommended, fits $10), or raise the cap to about $12.50 to add 04 and 07 both (not recommended without your approval).
2. **Request mix.** Two PRD requests and one brief request (recommended). Swapping 09 for spare 07 gives two briefs and one PRD.
3. **Judge model.** A Sonnet-class model, different from the drafter (recommended). The first run prints both model names.
4. **Hand labels.** About 40 judgments from the saved drafts before S5 and S6 gate (recommended; costs no money).
5. **Drafter's dialogue.** The live drafter does not hold the owner dialogue. Accept that limit (recommended) or add a scripted approval step later.
6. **Push.** Only on approval.
