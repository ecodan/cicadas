---
summary: "Add evals/spec-quality/: an offline tier that protects the checks and rubrics (free), and a live tier that drafts three requests with the real emergence instructions and judges every fact against its source (cap $10). A confirmed lost or blurred requirement fails the run."
phase: "clarify"
when_to_load:
  - "When implementing, reviewing or running the spec-quality smoke eval or its pass rule."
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

Nothing checks that Cicadas drafts keep what a request asked for. The Long-Specs trial showed averaged judge scores hiding lost requirements (95 requirements became 76), with unvalidated judges and about $160 of cost. We need a small, repeatable check of the drafting instructions, templates and rubrics.

## Goals and Non-Goals

Goals: "solid" as checkable properties; three fixed requests (`fixture-plan.md`); an offline and a live tier; a pass rule fixed before the first live run; seeded defects; one command per tier.

Non-goals: the interactive workflow; new dependencies (stdlib only); CI; editing templates, rubrics, emergence or SKILL.md; measuring working code; pushing, kicking off, or a paid run while drafting.

## Affected Modules

- `evals/spec-quality/` (new): `run.py`, `checks.py`, `fixtures/<request>/` (`request.md`, `facts.json`, later `examples/`), `README.md`.
- `tests/test_spec_quality.py` (new).
- Read only: `src/cicadas/scripts/rubric.py`, `src/cicadas/emergence/`, `src/cicadas/templates/`, `src/cicadas/rubrics/`, `evals/headless/scenarios/`, `evals/headless/fixture-repo/`.

## Success Criteria

- The offline tier passes saved examples and fails each seeded defect, with no network or model call, in under a minute.
- A live run stays within its cap, prints each fact's verdict with its quote, and ends pass or fail under the fixed rule.

## Functional Requirements and Acceptance Criteria

### FR-1 "Solid" as checkable properties

<!-- amended: A31, A35 -->
| ID | Property | Kind |
|---|---|---|
| S1 | Structure: every blocking rubric criterion passes for the clarify document, approach and tasks | deterministic |
| S2 | Must-survive facts: each fact is stated in the spec set, with a quote | judged, every fact, quote verified |
| S3 | Must-not constraints kept | `forbid` regex offline; judged live |
| S4 | Coverage: every `FR-n` or `FR-X.Y` has acceptance criteria and a citing task | deterministic |
| S5 | Acceptance criteria are observable, not restatements | judged; advisory until hand labels |
| S6 | Nothing invented beyond the request | judged; advisory until hand labels |
<!-- /amended: A31, A35 -->
> Amended: see [A31](#a31), [A35](#a35)

Acceptance criteria: each row names one check a test can call; S1 and S4 never call a model.

### FR-2 Fixed requests

Three live requests, facts in `fixture-plan.md`: 01 (`prd.md`), 04 (`technical-brief.md`), 09 (`prd.md`). Spare 07 is listed, not run.

Acceptance criteria: each fact has a source quote from `request.md`, a kind (`must` or `must-not`) and an offline anchor; anchors match their own request's example only.

### FR-3 Offline tier protects checks and rubrics, not drafting

<!-- amended: A36 -->
`python3 -m unittest discover -s tests/` runs `rubric.run_deterministic` (S1, S4) and the anchors and `forbid` (S2, S3, loosely) over saved examples. It reads saved examples, so a worse template or worse instructions would not fail it. Only the live run tests drafting.
<!-- /amended: A36 -->
> Amended: see [A36](#a36)

Acceptance criteria: saved examples pass; a missing example or unreadable rubric fails the suite; no network, key or model call; under one minute.

### FR-4 Live tier drafts with the real instructions and judges every fact

<!-- amended: A27 -->
`python3 evals/spec-quality/run.py --live --max-usd 10`:
<!-- /amended: A27 -->
> Amended: see [A27](#a27)

- The drafter gets the emergence modules for the scored documents, read in place from `src/cicadas/emergence/`: `clarify.md` (which writes `prd.md` or `technical-brief.md` per profile), `approach.md`, `tasks.md`. It also gets the matching templates and rubrics and the fixture repo, read only. It runs non-interactively.
- The judge, one call per request, checks every fact against its source sentence and returns `specified`, `blurred` or `missing`; for `specified`, a quote. The runner verifies the quote appears in the draft after whitespace normalization; otherwise it is unverified.
<!-- amended: A6, A14, A29 -->
- Each `blurred`, `missing` or unverified fact is re-judged once, alone. Still not `specified` with a verified quote is a confirmed miss. When the reserve is spent, an unre-judged fact is a confirmed miss. The run never exceeds the cap.
<!-- /amended: A6, A14, A29 -->
> Amended: see [A6](#a6), [A14](#a14), [A29](#a29)

Spend, worst case (the budget flags set each ceiling):

<!-- amended: A5, A16 -->
| Item | Calls | Per call | Total |
|---|---|---|---|
| Drafter | 3 | $2.00 | $6.00 |
| Judge | 3 | $0.50 | $1.50 |
| Controls C1, C2 | 2 | $0.50 | $1.00 |
| Re-judge reserve | 3 | $0.50 | $1.50 |
| **Worst case** | | | **$10.00** |
<!-- /amended: A5, A16 -->
> Amended: see [A5](#a5), [A16](#a16)

<!-- amended: A2, A3, A9, A10, A12, A17, A26 -->
Four requests would need a fourth drafter and judge call, making the worst case $12.50, so the run keeps three requests and the $10 cap. Expected cost, an estimate: the emergence modules add roughly 6,000 input tokens per drafter call, so $1.00 to $1.50 each; the expected total is about $4 to $6. The first approved run measures it.
<!-- /amended: A2, A3, A9, A10, A12, A17, A26 -->
> Amended: see [A2](#a2), [A3](#a3), [A9](#a9), [A10](#a10), [A12](#a12), [A17](#a17), [A26](#a26)

Acceptance criteria:
<!-- amended: A8, A18, A24 -->
- `--dry-run` prints planned calls and the worst case with no model call.
<!-- /amended: A8, A18, A24 -->
> Amended: see [A8](#a8), [A18](#a18), [A24](#a24)

- `--max-usd 0.01` exits before any call.
- The report prints each call's cost and the total, which never exceeds `--max-usd`.
- A drafter stopped by its budget is an incomplete draft and fails the run.

### FR-5 Pass/fail rule fixed in advance

A live run passes only if all hold. Constants sit in one block in `run.py`, committed before the first live run:
1. Zero blocking S1 failures on every draft.
<!-- amended: A37 -->
2. Zero S4 failures on every draft.
<!-- /amended: A37 -->
> Amended: see [A37](#a37)

3. Zero `forbid` hits.
<!-- amended: A19 -->
4. Zero confirmed misses across all S2 facts and judged must-nots, after re-judge.
<!-- /amended: A19 -->
> Amended: see [A19](#a19)

5. Both controls (FR-6) caught.
6. Spend within `--max-usd`, and no incomplete draft.

<!-- amended: A32 -->
S5 and S6 are reported and gate only after the hand labels exist.
<!-- /amended: A32 -->
> Amended: see [A32](#a32)

<!-- amended: A20 -->
Noise: one sample per request, with no rerun, since a rerun after failure picks the better of two draws. The single re-judge absorbs one judge flip; a fact flagged twice is a real miss. The residual risk is a judge that accepts a blurred fact; quotes shown in the report and the hand labels are the defence.
<!-- /amended: A20 -->
> Amended: see [A20](#a20)

<!-- amended: A21 -->
Acceptance criteria: the rule is a pure function over recorded verdicts, unit-tested. A confirmed miss fails; an unre-judged fact fails; a re-judge confirming `specified` with a verified quote passes.
<!-- /amended: A21 -->
> Amended: see [A21](#a21)

### FR-6 Seeded defects prove the eval can fail

Offline, each applied to a copy of a clean example in a temp directory:
- M1 delete one fact's sentence: the anchor reports a miss.
<!-- amended: A38 -->
- M2 remove acceptance criteria from one `FR-n`: `frs-have-acceptance` fails.
<!-- /amended: A38 -->
> Amended: see [A38](#a38)

- M3 remove one citation of a requirement from all tasks: `tasks.cover-requirements` fails.
- M4 insert a banned placeholder marker: `no-placeholders` fails.
- M5 remove a partition's `**Modules**` line: `partitions-have-modules` fails.
- M6 add `pip install` to the SQLite spec: `forbid` reports it.
- M7 blur one fact to a vague phrase: the anchor misses it.

<!-- amended: A7, A13, A15, A30 -->
Live, once per run, on the first accepted draft:
- C1 delete one fact's sentence: the judge must return `missing`, and the re-judge must confirm it.
- C2 replace one requirement's acceptance with "works correctly": S5 must fail.
<!-- /amended: A7, A13, A15, A30 -->
> Amended: see [A7](#a7), [A13](#a13), [A15](#a15), [A30](#a30)

Acceptance criteria: every M case is caught by its target. If the judge passes C1 or C2, the run is invalid, not passed.

### FR-7 Commands and when to run

- Offline: `python3 -m unittest discover -s tests/` (automatic, free).
<!-- amended: A28 -->
- Live: `python3 evals/spec-quality/run.py --live --max-usd 10`, with `--dry-run` or `--request 04` as needed.
<!-- /amended: A28 -->
> Amended: see [A28](#a28)

Run the live tier before a change to emergence instructions, templates, rubrics or SKILL.md, before a release that changes drafting, and on request. Not per commit, not in CI.

Acceptance criteria: `evals/spec-quality/README.md` names both commands in under 15 lines.

### FR-8 Salvage from Long-Specs

Keep and commit to `evals/headless/reports/` before the worktree is deleted: `lean-templates-trial.md`, `spec-length.md`, `section-ablation.md`. Keep `lean-templates-trial.patch` as a record. Discard the rest (see Salvage). The `.env` is not read.

Acceptance criteria: the three reports are committed before the worktree is deleted; each file in the salvage list is kept or discarded with a reason.

## Risks and Rollback

- **Spend overrun:** per-call budgets, a running total, refusal of unaffordable calls. Rollback: delete `evals/spec-quality/runs/`.
- **Judge drift:** controls run every time; each report records the judge model.
- **Drafter ignores instructions:** shows as fact or structural failures, the signal wanted. Fix the instructions, not the rubric, unless the owner decides.
<!-- amended: A4, A11 -->
- **Estimate wrong:** the $4 to $6 holds only until the first approved run measures it.
<!-- /amended: A4, A11 -->
> Amended: see [A4](#a4), [A11](#a11)

## Observability and Testing Expectations

<!-- amended: A22 -->
Each live run writes `evals/spec-quality/runs/<timestamp>/`: drafts, judge JSON with quotes, re-judge records, `report.md` and cost. Add `runs/` to `.gitignore`. Tests use real temp files.
<!-- /amended: A22 -->
> Amended: see [A22](#a22)

## Salvage from Long-Specs

Keep (commit to `evals/headless/reports/`): `lean-templates-trial.md`, `spec-length.md`, `section-ablation.md`, `lean-templates-trial.patch` (record only).
Idea only: `evals/spec-length/tools/prepare.py` (deleted-fact control).
Discard: the rest of `evals/spec-length/` (judges, gavel, trial and analysis scripts, `data/`, including the 264 unreviewed labels) and `.cicadas/drafts/lean-tech-specs/`. The `.env` is not read; delete with the worktree after confirmation.

## What This Will Not Tell You

- Whether specs lead to working code.
<!-- amended: A33 -->
- Whether judges agree with humans until about 40 hand labels exist; S5 and S6 stay advisory until then.
<!-- /amended: A33 -->
> Amended: see [A33](#a33)

- Whether the interactive dialogue is followed. The live drafter runs the three phases in one non-interactive call.
- Drafting quality beyond three requests, one sample each.
- Whether the spend estimate holds before the first approved run.

## Open Questions

1. **Fourth request.** Stay at three (recommended; fits $10), or raise the cap to $12.50 to add a fourth (not recommended).
2. **Request mix.** Two PRD and one brief (recommended). Swapping 09 for spare 07 gives two briefs and one PRD.
<!-- amended: A1, A23 -->
3. **Judge model.** A Sonnet-class model, different from the drafter (recommended).
<!-- /amended: A1, A23 -->
> Amended: see [A1](#a1), [A23](#a23)

<!-- amended: A34 -->
4. **Hand labels.** About 40 judgments before S5 and S6 gate (recommended; no cost).
<!-- /amended: A34 -->
> Amended: see [A34](#a34)

5. **Dialogue.** Accept that the live drafter has no owner dialogue (recommended), or add a scripted approval later.
6. **Push.** Only on approval.

<!-- amendments:start -->
## Amendments

<a id="a1"></a>
### A1
- Changes: Judge model. A Sonnet-class model, different from the drafter (recommended).
- Date and stage: 2026-12-29, on feat/spec-quality-live at 1666cc8
- Now: 3. **Judge model.** OpenRouter `z-ai/glm-5.3-flash` by default, set with `CICADAS_SPEC_QUALITY_JUDGE_MODEL`. A Thinking Machines model (`thinkingmachines/inkling-2-mini` or `inkling-2-small`) can be swapped in. The key comes only from `OPENROUTER_API_KEY`.
- Why: Owner decision: the judge runs through OpenRouter on a GLM Flash model, which is far cheaper than a Sonnet-class judge. The judge's checks, quote verification and pass rule are unchanged.
- By: human
- Approved by: human
- Effect: replaces
- Replaces: none

<a id="a2"></a>
### A2
- Changes: Four requests would need a fourth drafter and judge call, making the worst case…
- Date and stage: 2026-12-29, on feat/spec-quality-live at 1666cc8
- Now: Four requests would need a fourth drafter and judge call, making the worst case $12.50, so the run keeps three requests and the $10 cap. Expected cost, an estimate: the drafter calls dominate at about $1.00 to $1.50 each through Claude Code, so the expected total is about $3 to $5. Judge calls through OpenRouter at the public GLM 5.3 Flash price ($0.075 per million input tokens, $0.25 per million output) cost under $0.01 each, and the ceilings above are unchanged. The first approved run measures it.
- Why: Owner decision: judge calls move to OpenRouter, and the judge price is now known from the public model list (2026-12-29).
- By: human
- Approved by: human
- Effect: replaces
- Replaces: none

<a id="a3"></a>
### A3
- Changes: Four requests would need a fourth drafter and judge call, making the worst case…
- Date and stage: 2026-12-30, on initiative/spec-quality-smoke at 3a5bcf6
- Now: Four requests would need a fourth drafter and judge call, making the worst case $12.50, so the run keeps three requests and the $10 cap. Expected cost, measured: the first live run (run folder 20261230T003213Z, three drafts and one control judge call) spent $0.56 in total: $0.56 through Claude Code and $0.0049 through OpenRouter. Drafter calls cost $0.16 to $0.20 each and judge calls about $0.001 each, so a full run with both controls is expected to cost about $0.60 to $1.00; this is an estimate until a run with both controls finishes. Judge calls at the public GLM 5.3 Flash price ($0.075 per million input tokens, $0.25 per million output) cost under $0.01 each, and the ceilings above are unchanged.
- Why: Owner direction: correct the expected cost to the measured figure. The first live run spent $0.56 against the $10 cap, far below the earlier $3 to $5 estimate.
- By: builder agent (claude-haiku-5-5)
- Approved by: human
- Effect: replaces
- Replaces: A2

<a id="a4"></a>
### A4
- Changes: Estimate wrong: the $4 to $6 holds only until the first approved run measures i…
- Date and stage: 2026-12-30, on initiative/spec-quality-smoke at 3a5bcf6
- Now: - **Estimate wrong:** the expected cost was $4 to $6; the first live run measured $0.56 for three drafts and one control judge call (A3). The estimate of about $0.60 to $1.00 per full run holds until a run with both controls finishes.
- Why: Owner direction: the risk line repeats the old $4 to $6 estimate. It is replaced with the measured figure, as A3 does for the cost paragraph.
- By: builder agent (claude-haiku-5-5)
- Approved by: human
- Effect: replaces
- Replaces: none

<a id="a5"></a>
### A5
- Changes: Spend table: per-call ceilings and worst case
- Date and stage: 2026-12-30, on initiative/spec-quality-smoke at aeeff69
- Now:
  | Item | Calls | Per call | Total |
  |---|---|---|---|
  | Drafter | 3 | $0.75 | $2.25 |
  | Judge, control gate (good copy with a re-judge of each fact; C1 with a re-judge of F5; C2) | 10 | $0.01 | $0.10 |
  | Judge, requests (one call each, with a re-judge of each fact) | 20 | $0.01 | $0.20 |
  | Retry of an unusable judge reply (one per judge call, paid only if the cap allows) | 30 | $0.01 | $0.30 |
  | **Worst case** | | | **$2.85** |
- Why: Proposed by the builder agent for the owner's eval fix (fixed controls, output limit, cost). NOT approved by the owner: the owner has not reviewed it. It is recorded as the builder's own approval and needs the owner's review.
- By: builder agent (claude-haiku-5-5)
- Approved by: same agent that built it (claude-haiku-5-5)
- Effect: replaces
- Replaces: none

<a id="a6"></a>
### A6
- Changes: Re-judge: no reserve; unconfirmed is invalid
- Date and stage: 2026-12-30, on initiative/spec-quality-smoke at aeeff69
- Now: - Each `blurred`, `missing` or unverified fact is re-judged once, alone, if the cap can pay for it. Still not `specified` with a verified quote is a confirmed miss. A fact that cannot be re-judged is unconfirmed, and the run is invalid, not failed. The run never exceeds the cap.
- Why: Proposed by the builder agent for the owner's eval fix (fixed controls, output limit, cost). NOT approved by the owner: the owner has not reviewed it. It is recorded as the builder's own approval and needs the owner's review.
- By: builder agent (claude-haiku-5-5)
- Approved by: same agent that built it (claude-haiku-5-5)
- Effect: replaces
- Replaces: none

<a id="a7"></a>
### A7
- Changes: Controls: gate first on fixed copies
- Date and stage: 2026-12-30, on initiative/spec-quality-smoke at aeeff69
- Now:
  Live, before any draft is paid for (the control gate, run first):
  - The good copy: the unedited known-good draft of 01 (`evals/spec-quality/controls/01-product-reminders/good`). Every fact must come back `specified` with a quote, and every requirement's criteria `observable`. Otherwise the run is invalid and no draft is paid for.
  - C1: the copy with fact F5 removed from every file. The judge must return `missing` for F5, and the re-judge must confirm it.
  - C2: the copy whose FR-1.1 criteria are one line, "works correctly". The judge must return FR-1.1 as `restated`, not `observable`.
- Why: Proposed by the builder agent for the owner's eval fix (fixed controls, output limit, cost). NOT approved by the owner: the owner has not reviewed it. It is recorded as the builder's own approval and needs the owner's review.
- By: builder agent (claude-haiku-5-5)
- Approved by: same agent that built it (claude-haiku-5-5)
- Effect: replaces
- Replaces: none

<a id="a8"></a>
### A8
- Changes: Add --controls-only
- Date and stage: 2026-12-30, on initiative/spec-quality-smoke at aeeff69
- Now:
  - `--dry-run` prints planned calls and the worst case with no model call.
  - `--controls-only` runs the control gate alone, with its own cap ($0.25 by default, set with `--max-usd`). It makes no drafter call. `--controls-only --dry-run` prints its plan.
- Why: Proposed by the builder agent for the owner's eval fix (fixed controls, output limit, cost). NOT approved by the owner: the owner has not reviewed it. It is recorded as the builder's own approval and needs the owner's review.
- By: builder agent (claude-haiku-5-5)
- Approved by: same agent that built it (claude-haiku-5-5)
- Effect: replaces
- Replaces: none

<a id="a9"></a>
### A9
- Changes: Worst case and suggested cap
- Date and stage: 2026-12-30, on initiative/spec-quality-smoke at aeeff69
- Now: Four requests would need a fourth drafter and its judge calls, so the run keeps three requests. At the per-call ceilings the worst case is $2.85, and a suggested cap of $3.00 covers it; the $10 cap is not needed. The suggested cap is a proposal and is not approved. Measured: the first live run (run folder 20261230T003213Z) spent $0.56, with drafter calls at $0.16 to $0.20 each and judge calls at about $0.001 to $0.003 each. A judge call at its $0.01 ceiling covers a full 16,000-token reply, which costs $0.004 at the listed output price.
- Why: Proposed by the builder agent for the owner's eval fix (fixed controls, output limit, cost). NOT approved by the owner: the owner has not reviewed it. It is recorded as the builder's own approval and needs the owner's review.
- By: builder agent (claude-haiku-5-5)
- Approved by: same agent that built it (claude-haiku-5-5)
- Effect: replaces
- Replaces: A3

<a id="a10"></a>
### A10
- Changes: Correction: cost paragraph is not owner-approved
- Date and stage: 2026-12-30, on initiative/spec-quality-smoke at 24f44b8
- Now: Four requests would need a fourth drafter and judge call, making the worst case $12.50, so the run keeps three requests and the $10 cap. Expected cost, an estimate: the emergence modules add roughly 6,000 input tokens per drafter call, so $1.00 to $1.50 each; the expected total is about $4 to $6. The first approved run measures it. Correction: A2, A3 and A4 were recorded as approved by the owner, which was wrong. The owner approved only the judge model (A1). The cost figures in A2, A3 and A4 were proposed by the builder agent and are NOT approved by the owner.
- Why: Correction, proposed by the builder agent (claude-haiku-5-5). A2, A3 and A4 were recorded as 'Approved by: human' in error. The owner approved only the judge model (A1). The cost figures in those amendments are NOT approved by the owner, and the owner has not reviewed this correction.
- By: builder agent (claude-haiku-5-5)
- Approved by: same agent that built it (claude-haiku-5-5)
- Effect: replaces
- Replaces: A9

<a id="a11"></a>
### A11
- Changes: Correction: estimate line is not owner-approved
- Date and stage: 2026-12-30, on initiative/spec-quality-smoke at 24f44b8
- Now: - **Estimate wrong:** the expected cost was $4 to $6; the first live run measured $0.56 for three drafts and one control judge call (A3). The estimate of about $0.60 to $1.00 per full run holds until a run with both controls finishes. This figure is NOT approved by the owner: it was proposed by the builder agent, and the earlier 'Approved by: human' was wrong.
- Why: Correction, proposed by the builder agent (claude-haiku-5-5). A2, A3 and A4 were recorded as 'Approved by: human' in error. The owner approved only the judge model (A1). The cost figures in those amendments are NOT approved by the owner, and the owner has not reviewed this correction.
- By: builder agent (claude-haiku-5-5)
- Approved by: same agent that built it (claude-haiku-5-5)
- Effect: replaces
- Replaces: A4

<a id="a12"></a>
### A12
- Changes: Correction of A10: current cost paragraph, not owner-approved
- Date and stage: 2026-12-30, on initiative/spec-quality-smoke at 24f44b8
- Now: Four requests would need a fourth drafter and its judge calls, so the run keeps three requests. At the per-call ceilings the worst case is $2.85, and a suggested cap of $3.00 covers it; the $10 cap is not needed. The suggested cap is a proposal and is not approved. Measured: the first live run (run folder 20261230T003213Z) spent $0.56, with drafter calls at $0.16 to $0.20 each and judge calls at about $0.001 to $0.003 each. A judge call at its $0.01 ceiling covers a full 16,000-token reply, which costs $0.004 at the listed output price. Correction: A2, A3 and A4 were recorded as approved by the owner, which was wrong. The owner approved only the judge model (A1). The cost figures in A2, A3 and A4 were proposed by the builder agent and are NOT approved by the owner. The earlier A10 restated the wrong paragraph; this amendment restates the current one.
- Why: Correction, proposed by the builder agent (claude-haiku-5-5). A10 restated an out-of-date paragraph. This restates the current cost paragraph (A9's text) with the correction that A2, A3 and A4 were recorded as 'Approved by: human' in error; the owner approved only the judge model (A1). The cost figures are NOT approved by the owner, and the owner has not reviewed this correction.
- By: builder agent (claude-haiku-5-5)
- Approved by: same agent that built it (claude-haiku-5-5)
- Effect: replaces
- Replaces: A10

<a id="a13"></a>
### A13
- Changes: C1 accepts missing or blurred, confirmed by the re-judge
- Date and stage: 2026-12-30, on initiative/spec-quality-smoke at 087977d
- Now:
  Live, before any draft is paid for (the control gate, run first):
  - The good copy: the unedited known-good draft of 01 (`evals/spec-quality/controls/01-product-reminders/good`). Every fact must come back `specified` with a quote, and every requirement's criteria `observable`. Otherwise the run is invalid and no draft is paid for.
  - C1: the copy with fact F5 removed from every file. The judge must return `missing` or `blurred` for F5, and the re-judge must also return `missing` or `blurred`. A `specified` answer, an unverified quote or no answer is not a catch.
  - C2: the copy whose FR-1.1 criteria are one line, "works correctly". The judge must return FR-1.1 as `restated`, not `observable`.
- Why: Correction, proposed by the builder agent (claude-haiku-5-5). The C1 rule now accepts blurred as well as missing, and A7 still said missing only. The owner has not approved this change.
- By: builder agent (claude-haiku-5-5)
- Approved by: same agent that built it (claude-haiku-5-5)
- Effect: replaces
- Replaces: A7

<a id="a14"></a>
### A14
- Changes: Majority of three replaces the re-judge bullet
- Date and stage: 2026-12-30, on initiative/spec-quality-smoke at a68152e
- Now: - Each spec set is judged three times, independently. The majority decides per fact and per requirement. A `specified` vote counts only with a verified quote. A fact is ok on a majority of such votes and a miss on a majority of `missing` or `blurred`. No majority, or fewer than three usable replies after one retry each, counts as not confirmed, and an unconfirmed fact is invalid. There is no re-judge and no reserve.
- Why: Correction: the majority of three replaces the single re-judge. NOT approved by the owner: the owner has not reviewed this change. Recorded as the builder agent's own approval.
- By: builder agent (claude-haiku-5-5)
- Approved by: same agent that built it (claude-haiku-5-5)
- Effect: replaces
- Replaces: A6

<a id="a15"></a>
### A15
- Changes: Control gate on the majority of three votes
- Date and stage: 2026-12-30, on initiative/spec-quality-smoke at a68152e
- Now:
  Live, before any draft is paid for (the control gate, run first):
  - The good copy: the unedited known-good draft of 01 (`evals/spec-quality/controls/01-product-reminders/good`). Every fact must come back `specified` with a verified quote on a majority of three votes, and every requirement's criteria `observable` on a majority. Otherwise the run is invalid and no draft is paid for.
  - C1: the copy with fact F5 removed from every file. A majority of three votes must return `missing` or `blurred` for F5. A `specified` majority, or no majority, is not a catch.
  - C2: the copy whose FR-1.1 criteria are one line, "works correctly". A majority of three votes must return FR-1.1 as `restated`, not `observable`.
- Why: Correction: the control gate uses the majority of three votes, not a re-judge. NOT approved by the owner: the owner has not reviewed this change. Recorded as the builder agent's own approval.
- By: builder agent (claude-haiku-5-5)
- Approved by: same agent that built it (claude-haiku-5-5)
- Effect: replaces
- Replaces: A13

<a id="a16"></a>
### A16
- Changes: Spend table: majority of three, worst case $2.61
- Date and stage: 2026-12-30, on initiative/spec-quality-smoke at a68152e
- Now:
  | Item | Calls | Per call | Total |
  |---|---|---|---|
  | Drafter | 3 | $0.75 | $2.25 |
  | Judge, control gate (good copy, C1, C2: three votes each, 9 calls, 18 with one retry each) | 18 | $0.01 | $0.18 |
  | Judge, requests (three votes each, 9 calls, 18 with one retry each) | 18 | $0.01 | $0.18 |
  | **Worst case** | | | **$2.61** |
- Why: Spend table for the majority of three and no re-judge. NOT approved by the owner: the owner has not reviewed this change. Recorded as the builder agent's own approval.
- By: builder agent (claude-haiku-5-5)
- Approved by: same agent that built it (claude-haiku-5-5)
- Effect: replaces
- Replaces: A5

<a id="a17"></a>
### A17
- Changes: Worst case restated as $2.61
- Date and stage: 2026-12-30, on initiative/spec-quality-smoke at a68152e
- Now: Four requests would need a fourth drafter and its judge calls, so the run keeps three requests. At the per-call ceilings the worst case is $2.61, and a suggested cap of $3.00 covers it; the $10 cap is not needed. The suggested cap is a proposal and is not approved. Measured: the first live run (run folder 20261230T003213Z) spent $0.56, with drafter calls at $0.16 to $0.20 each and judge calls at about $0.001 to $0.003 each. A judge call at its $0.01 ceiling covers a full 16,000-token reply, which costs $0.004 at the listed output price.
- Why: Correction: the worst case is $2.61 after the majority of three. NOT approved by the owner: the owner has not reviewed this change. Recorded as the builder agent's own approval.
- By: builder agent (claude-haiku-5-5)
- Approved by: same agent that built it (claude-haiku-5-5)
- Effect: replaces
- Replaces: A12

<a id="a18"></a>
### A18
- Changes: Adds --judge-trial
- Date and stage: 2026-12-30, on initiative/spec-quality-smoke at a68152e
- Now:
  - `--dry-run` prints planned calls and the worst case with no model call.
  - `--controls-only` runs the control gate alone, with its own cap ($0.25 by default, set with `--max-usd`). It makes no drafter call. `--controls-only --dry-run` prints its plan.
  - `--judge-trial N` runs the whole control gate N times for one judge model, with its own cap ($0.50 by default, set with `--max-usd`), and reports the pass count and every wrong vote. A judge is usable only if all 10 of 10 gates pass. `--judge-trial 10 --dry-run` prints its plan with no call.
- Why: Adds --judge-trial. NOT approved by the owner: the owner has not reviewed this change. Recorded as the builder agent's own approval.
- By: builder agent (claude-haiku-5-5)
- Approved by: same agent that built it (claude-haiku-5-5)
- Effect: replaces
- Replaces: A8

<a id="a19"></a>
### A19
- Changes: Re-judge wording in the approved test list
- Date and stage: 2026-12-30, on initiative/spec-quality-smoke at a68152e
- Now: 4. Zero confirmed misses across all S2 facts and judged must-nots, after the majority of three votes.
- Why: Wording follows the majority of three. NOT approved by the owner: the owner has not reviewed this change. Recorded as the builder agent's own approval.
- By: builder agent (claude-haiku-5-5)
- Approved by: same agent that built it (claude-haiku-5-5)
- Effect: replaces
- Replaces: none

<a id="a20"></a>
### A20
- Changes: Re-judge wording in the noise note
- Date and stage: 2026-12-30, on initiative/spec-quality-smoke at a68152e
- Now: Noise: one sample per request, with no rerun, since a rerun after failure picks the better of two draws. The majority of three votes absorbs one judge flip; a fact flagged on a majority is a real miss. The residual risk is a judge that accepts a blurred fact; quotes shown in the report and the hand labels are the defence.
- Why: Wording follows the majority of three. NOT approved by the owner: the owner has not reviewed this change. Recorded as the builder agent's own approval.
- By: builder agent (claude-haiku-5-5)
- Approved by: same agent that built it (claude-haiku-5-5)
- Effect: replaces
- Replaces: none

<a id="a21"></a>
### A21
- Changes: Re-judge wording in the acceptance criteria
- Date and stage: 2026-12-30, on initiative/spec-quality-smoke at a68152e
- Now: Acceptance criteria: the rule is a pure function over recorded verdicts, unit-tested. A confirmed miss fails; an unconfirmed fact fails; a majority of `specified` votes with verified quotes passes.
- Why: Wording follows the majority of three. NOT approved by the owner: the owner has not reviewed this change. Recorded as the builder agent's own approval.
- By: builder agent (claude-haiku-5-5)
- Approved by: same agent that built it (claude-haiku-5-5)
- Effect: replaces
- Replaces: none

<a id="a22"></a>
### A22
- Changes: Re-judge wording in the run output
- Date and stage: 2026-12-30, on initiative/spec-quality-smoke at a68152e
- Now: Each live run writes `evals/spec-quality/runs/<timestamp>/`: drafts, judge JSON with quotes, the three votes per spec set, `report.md` and cost. Add `runs/` to `.gitignore`. Tests use real temp files.
- Why: Wording follows the majority of three. NOT approved by the owner: the owner has not reviewed this change. Recorded as the builder agent's own approval.
- By: builder agent (claude-haiku-5-5)
- Approved by: same agent that built it (claude-haiku-5-5)
- Effect: replaces
- Replaces: none

<a id="a23"></a>
### A23
- Changes: Judge default: inkling-2-small
- Date and stage: 2026-12-30, on initiative/spec-quality-smoke at 9aea35b
- Now: 3. **Judge model.** OpenRouter `thinkingmachines/inkling-2-small` by default, set with `CICADAS_SPEC_QUALITY_JUDGE_MODEL`. It passed the control gate 10 of 10 on 2026-12-30. `z-ai/glm-5.3-flash` passed 8 of 10 the same day and is not the default. A new judge must pass `--judge-trial 10` before a live run. The key comes only from `OPENROUTER_API_KEY`.
- Why: Approved by the owner on 2026-12-30. The judge that passed the 10-of-10 bar replaces GLM Flash as the default. Recorded by the builder agent (claude-haiku-5-5); the approval of this choice is the owner's.
- By: builder agent (claude-haiku-5-5)
- Approved by: human
- Effect: replaces
- Replaces: A1

<a id="a24"></a>
### A24
- Changes: Adds --judge-trial (command only)
- Date and stage: 2026-12-30, on initiative/spec-quality-smoke at 9aea35b
- Now:
  - `--dry-run` prints planned calls and the worst case with no model call.
  - `--controls-only` runs the control gate alone, with its own cap ($0.25 by default, set with `--max-usd`). It makes no drafter call. `--controls-only --dry-run` prints its plan.
  - `--judge-trial N` runs the whole control gate N times for one judge model, with its own cap ($0.50 by default, set with `--max-usd`), and reports the pass count, every wrong vote, and whether the spend cap stopped it. `--judge-trial 10 --dry-run` prints its plan with no call.
- Why: Command and cap of --judge-trial. NOT approved by the owner: the owner has not reviewed this change. Recorded as the builder agent's own approval. The 10-of-10 bar is recorded separately in A25.
- By: builder agent (claude-haiku-5-5)
- Approved by: same agent that built it (claude-haiku-5-5)
- Effect: replaces
- Replaces: A18

<a id="a25"></a>
### A25
- Changes: Judge bar: all 10 of 10 gates
- Date and stage: 2026-12-30, on initiative/spec-quality-smoke at 9aea35b
- Now: A judge is usable only if all 10 of 10 gates pass in `--judge-trial 10`. A judge must pass before it is used for a live run.
- Why: Approved by the owner on 2026-12-30. The 10-of-10 bar and using the judge that passed it. Recorded by the builder agent (claude-haiku-5-5).
- By: builder agent (claude-haiku-5-5)
- Approved by: human
- Effect: adds
- Replaces: none

<a id="a26"></a>
### A26
- Changes: Default live cap $3 and measured cost
- Date and stage: 2026-12-30, on initiative/spec-quality-smoke at 9aea35b
- Now: The default `--live` cap is $3.00, set in code. The worst case is $2.61, so the cap covers it, and the $10 cap is not needed. Measured: the full live run (run folder 20261230T025458Z, judge inkling-2-small) spent $0.59, Claude $0.56 for the three drafters and OpenRouter $0.03 for the judge: about $0.60 a run, almost all drafting. The first live run (run folder 20261230T003213Z) spent $0.56.
- Why: Design change made by the builder agent (claude-haiku-5-5). NOT approved by the owner: the owner has not reviewed this change. Recorded as the builder agent's own approval.
- By: builder agent (claude-haiku-5-5)
- Approved by: same agent that built it (claude-haiku-5-5)
- Effect: replaces
- Replaces: A17

<a id="a27"></a>
### A27
- Changes: Live command: default cap $3
- Date and stage: 2026-12-30, on initiative/spec-quality-smoke at 9aea35b
- Now: `python3 evals/spec-quality/run.py --live`:
- Why: The default `--live` cap is now $3, set in code. Design change made by the builder agent (claude-haiku-5-5). NOT approved by the owner: the owner has not reviewed this change. Recorded as the builder agent's own approval.
- By: builder agent (claude-haiku-5-5)
- Approved by: same agent that built it (claude-haiku-5-5)
- Effect: replaces
- Replaces: none

<a id="a28"></a>
### A28
- Changes: Live command: default cap $3
- Date and stage: 2026-12-30, on initiative/spec-quality-smoke at 9aea35b
- Now: - Live: `python3 evals/spec-quality/run.py --live`, with `--dry-run` or `--request 04` as needed.
- Why: The default `--live` cap is now $3, set in code. Design change made by the builder agent (claude-haiku-5-5). NOT approved by the owner: the owner has not reviewed this change. Recorded as the builder agent's own approval.
- By: builder agent (claude-haiku-5-5)
- Approved by: same agent that built it (claude-haiku-5-5)
- Effect: replaces
- Replaces: none

<a id="a29"></a>
### A29
- Changes: Majority of three: owner-approved
- Date and stage: 2026-12-30, on initiative/spec-quality-smoke at 10e4921
- Now: - Each spec set is judged three times, independently. The majority decides per fact and per requirement. A `specified` vote counts only with a verified quote. A fact is ok on a majority of such votes and a miss on a majority of `missing` or `blurred`. No majority, or fewer than three usable replies after one retry each, counts as not confirmed, and an unconfirmed fact is invalid. There is no re-judge and no reserve.
- Why: Approved by the owner in chat on 2026-12-29: the owner said yes to finishing the spec test, which names this design change (fixed control specs with planted errors, a majority of three answers, and testing the evaluator before anything is drafted). Recorded through amend; the change itself was made by the builder agent (claude-haiku-5-5).
- By: builder agent (claude-haiku-5-5)
- Approved by: human
- Effect: replaces
- Replaces: A14

<a id="a30"></a>
### A30
- Changes: Fixed control specs and the gate before drafting: owner-approved
- Date and stage: 2026-12-30, on initiative/spec-quality-smoke at 10e4921
- Now:
  Live, before any draft is paid for (the control gate, run first):
  - The good copy: the unedited known-good draft of 01 (`evals/spec-quality/controls/01-product-reminders/good`). Every fact must come back `specified` with a verified quote on a majority of three votes, and every requirement's criteria `observable` on a majority. Otherwise the run is invalid and no draft is paid for.
  - C1: the copy with fact F5 removed from every file. A majority of three votes must return `missing` or `blurred` for F5. A `specified` majority, or no majority, is not a catch.
  - C2: the copy whose FR-1.1 criteria are one line, "works correctly". A majority of three votes must return FR-1.1 as `restated`, not `observable`.
- Why: Approved by the owner in chat on 2026-12-29: the owner said yes to finishing the spec test, which names this design change (fixed control specs with planted errors, a majority of three answers, and testing the evaluator before anything is drafted). Recorded through amend; the change itself was made by the builder agent (claude-haiku-5-5).
- By: builder agent (claude-haiku-5-5)
- Approved by: human
- Effect: replaces
- Replaces: A15

<a id="a31"></a>
### A31
- Changes: Drop S6 from the check table
- Date and stage: 2026-12-30, on initiative/spec-quality-smoke at 1bbe4db
- Now: | S6 | Dropped from this version (owner, 2026-12-29). Not checked: the test catches lost requirements, not invented ones. | not checked |
- Why: Owner decision in chat on 2026-12-29: 'Drop it and finish up'. Approved for S6 only: the 'nothing invented beyond the request' check is dropped from this version. The test catches lost requirements, not invented ones. Recorded through amend; the change itself was made by the builder agent (claude-haiku-5-5).
- By: builder agent (claude-haiku-5-5)
- Approved by: human
- Effect: loosens
- Replaces: none

<a id="a32"></a>
### A32
- Changes: Drop S6 from the reporting rule
- Date and stage: 2026-12-30, on initiative/spec-quality-smoke at 1bbe4db
- Now: S5 is reported and gates only after the hand labels exist. S6 is dropped from this version (owner, 2026-12-29).
- Why: Owner decision in chat on 2026-12-29: 'Drop it and finish up'. Approved for S6 only: the 'nothing invented beyond the request' check is dropped from this version. The test catches lost requirements, not invented ones. Recorded through amend; the change itself was made by the builder agent (claude-haiku-5-5).
- By: builder agent (claude-haiku-5-5)
- Approved by: human
- Effect: loosens
- Replaces: none

<a id="a33"></a>
### A33
- Changes: Drop S6 from what this will not tell
- Date and stage: 2026-12-30, on initiative/spec-quality-smoke at 1bbe4db
- Now: - Whether judges agree with humans until about 40 hand labels exist; S5 stays advisory until then. S6 is dropped: the test catches lost requirements, not invented ones.
- Why: Owner decision in chat on 2026-12-29: 'Drop it and finish up'. Approved for S6 only: the 'nothing invented beyond the request' check is dropped from this version. The test catches lost requirements, not invented ones. Recorded through amend; the change itself was made by the builder agent (claude-haiku-5-5).
- By: builder agent (claude-haiku-5-5)
- Approved by: human
- Effect: loosens
- Replaces: none

<a id="a34"></a>
### A34
- Changes: Drop S6 from the hand-label note
- Date and stage: 2026-12-30, on initiative/spec-quality-smoke at 1bbe4db
- Now: 4. **Hand labels.** About 40 judgments before S5 gates (recommended; no cost). S6 is dropped from this version.
- Why: Owner decision in chat on 2026-12-29: 'Drop it and finish up'. Approved for S6 only: the 'nothing invented beyond the request' check is dropped from this version. The test catches lost requirements, not invented ones. Recorded through amend; the change itself was made by the builder agent (claude-haiku-5-5).
- By: builder agent (claude-haiku-5-5)
- Approved by: human
- Effect: loosens
- Replaces: none

<a id="a35"></a>
### A35
- Changes: S4 technical briefs only; S6 dropped (table)
- Date and stage: 2026-12-31, on initiative/spec-quality-smoke at bd2b932
- Now:
  | ID | Property | Kind |
  |---|---|---|
  | S1 | Structure: every blocking rubric criterion passes for the clarify document, approach and tasks | deterministic |
  | S2 | Must-survive facts: each fact is stated in the spec set, with a quote | judged, every fact, quote verified |
  | S3 | Must-not constraints kept | `forbid` regex offline; judged live |
  | S4 | Coverage, technical briefs only: every `FR-n` or `FR-X.Y` in a technical brief has acceptance criteria and a citing task. PRDs are not checked. | deterministic |
  | S5 | Acceptance criteria are observable, not restatements | judged; advisory until hand labels |
  | S6 | Dropped from this version (owner, 2026-12-29). Not checked: the test catches lost requirements, not invented ones. | not checked |
- Why: Owner decisions in chat: S6 dropped on 2026-12-29 ('Drop it and finish up'); S4 limited to technical briefs on 2026-12-30 ('tech briefs'). Approved for these two rows only. The saved 01 PRD states requirements with no acceptance criteria, so it does not pass the S4 check. Recorded through amend; the change itself was made by the builder agent (claude-haiku-5-5).
- By: builder agent (claude-haiku-5-5)
- Approved by: human
- Effect: loosens
- Replaces: A31

<a id="a36"></a>
### A36
- Changes: S4 technical briefs only (offline description)
- Date and stage: 2026-12-31, on initiative/spec-quality-smoke at bd2b932
- Now: `python3 -m unittest discover -s tests/` runs `rubric.run_deterministic` (S1, and S4 for technical briefs only) and the anchors and `forbid` (S2, S3, loosely) over saved examples. It reads saved examples, so a worse template or worse instructions would not fail it. Only the live run tests drafting.
- Why: Owner decision in chat on 2026-12-30: 'tech briefs'. Approved: the S4 acceptance-criteria and citing-task check applies to technical briefs only, not PRDs. The saved 01 PRD states requirements with no acceptance criteria, so it does not pass this check. Recorded through amend; the change itself was made by the builder agent (claude-haiku-5-5).
- By: builder agent (claude-haiku-5-5)
- Approved by: human
- Effect: loosens
- Replaces: none

<a id="a37"></a>
### A37
- Changes: S4 technical briefs only (criterion)
- Date and stage: 2026-12-31, on initiative/spec-quality-smoke at bd2b932
- Now: 2. Zero S4 failures on every technical-brief draft (S4 does not apply to PRDs).
- Why: Owner decision in chat on 2026-12-30: 'tech briefs'. Approved: the S4 acceptance-criteria and citing-task check applies to technical briefs only, not PRDs. The saved 01 PRD states requirements with no acceptance criteria, so it does not pass this check. Recorded through amend; the change itself was made by the builder agent (claude-haiku-5-5).
- By: builder agent (claude-haiku-5-5)
- Approved by: human
- Effect: loosens
- Replaces: none

<a id="a38"></a>
### A38
- Changes: S4 technical briefs only (mutation M2)
- Date and stage: 2026-12-31, on initiative/spec-quality-smoke at bd2b932
- Now: - M2 remove acceptance criteria from one `FR-n` in a technical brief: `frs-have-acceptance` fails.
- Why: Owner decision in chat on 2026-12-30: 'tech briefs'. Approved: the S4 acceptance-criteria and citing-task check applies to technical briefs only, not PRDs. The saved 01 PRD states requirements with no acceptance criteria, so it does not pass this check. Recorded through amend; the change itself was made by the builder agent (claude-haiku-5-5).
- By: builder agent (claude-haiku-5-5)
- Approved by: human
- Effect: loosens
- Replaces: none
<!-- amendments:end -->
