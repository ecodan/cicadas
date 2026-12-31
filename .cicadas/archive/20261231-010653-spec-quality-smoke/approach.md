---
summary: "Two sequential partitions. First the live runner: real emergence instructions, judge of every fact with quote verification, single-fact re-judge, budget caps; then one approved live run for saved examples. Then the offline checks, seeded defects and unittest wiring over those examples. No partition touches src/cicadas/ or evals/headless/."
phase: "approach"
when_to_load:
  - "When starting either partition or checking which files each one owns."
  - "When deciding the order of the first live run against the offline tests."
depends_on:
  - "technical-brief.md"
modules:
  - "evals/spec-quality/"
  - "tests/test_spec_quality.py"
index:
  strategy: "## Strategy"
  partitions: "## Partitions (Feature Branches)"
  sequencing: "## Sequencing"
  risks: "## Risks & Mitigations"
next_section: "Strategy"
---

# Approach: Spec-Quality Smoke Check

> Note: the re-judge reserve and the blur-based controls were replaced by the control gate on fixed copies and by per-call ceilings. See amendments A5 to A12 in technical-brief.md. Those amendments were proposed by the builder agent and are NOT approved by the owner.

## Strategy

Two partitions, in order. The offline tier can only be tested against real drafts, so the live runner comes first. Its first run needs the Builder's spend approval and a read of the drafts; after that the offline tier is built over the accepted examples. Nothing runs in CI, and no partition edits templates, rubrics or emergence instructions.

## Partitions (Feature Branches)

### Partition 1: Live runner and saved examples → `feat/spec-quality-live`
**Modules**: `evals/spec-quality/run.py`, `evals/spec-quality/fixtures/`
**Scope**: `fixtures/<request>/request.md` and `facts.json` for requests 01 (prd), 04 (technical-brief) and 09 (prd), from `fixture-plan.md`. `run.py` with `--dry-run`, `--live`, `--max-usd`, `--request`. The drafter call with the emergence modules `clarify.md`, `approach.md`, `tasks.md` read in place, plus templates, rubrics and the fixture repo read only. The judge call per request, with quote verification. Single-fact re-judge. Controls C1 and C2. The report and the pass rule constants. Stops before the first real run for approval of the spend and of the examples.
**Dependencies**: None.

#### Artifact Type
cli

#### How to Run
- start: `python3 evals/spec-quality/run.py --dry-run`
- ready-check: the dry run lists three requests, the planned calls and a worst case of $10.00 or less
- teardown: none

#### Acceptance Criteria
- [ ] `--dry-run` makes no model call and prints the planned calls and worst case
- [ ] `--live --max-usd 0.01` exits before any call
- [ ] The drafter's prompt names the emergence files by path and does not copy their text
- [ ] A fact whose quote does not appear in the draft is treated as unverified and re-judged
- [ ] A confirmed miss fails the run; a fact that cannot be re-judged for lack of budget fails the run
- [ ] The report prints each call's cost and the total, and the total never exceeds `--max-usd`
- [ ] A drafter stopped by its budget is recorded as an incomplete draft
- [ ] The pass rule constants are in one block and match the technical brief (FR-5)
- [ ] Controls C1 and C2 run; a judge that passes either marks the run invalid

#### Implementation Steps
1. Write `fixtures/<request>/request.md` (from `evals/headless/scenarios/`) and `facts.json` for requests 01, 04, 09: each fact with source quote, kind, and an offline anchor.
2. Confirm `evals/headless/tools/common.py` imports without the gavel venv, or copy its `claude -p` wrapper with budget flags into `run.py`. Do not import gavel.
3. Write `run.py --dry-run`, the cost guard, and the running total from each CLI JSON result.
4. Write the drafter call: profile choice per `clarify.md`, the three emergence files read in place, the matching templates and rubrics, the fixture repo read only, and a non-interactive instruction. Save each draft; mark a budget-stopped draft incomplete.
5. Write the judge call: every fact against its source sentence, `specified` | `blurred` | `missing`, a quote for `specified`; verify quotes after whitespace normalization.
6. Write the single-fact re-judge, drawn from the remaining reserve.
7. Write C1 and C2 against the first accepted draft.
8. Write the report and the pass rule function; fix the constants and commit before the first live run.
9. Stop. Report the dry-run plan and cost to the Builder and ask for approval of one live run at `--max-usd 10` and of the examples it produces.

### Partition 2: Offline checks and seeded defects → `feat/spec-quality-offline`
**Modules**: `evals/spec-quality/checks.py`, `tests/test_spec_quality.py`
**Scope**: Offline S1 (`rubric.run_deterministic`), S4, `forbid` (S3), and anchors (S2, loosely); mutations M1 to M7; unit tests for the pass rule; the unittest wiring; the README section with both commands.
**Dependencies**: Requires Partition 1's accepted examples under `fixtures/<request>/examples/`.

#### Artifact Type
library

#### How to Run
- start: `python3 -m unittest discover -s tests/`
- ready-check: the spec-quality tests appear in the results
- teardown: none

#### Acceptance Criteria
- [ ] Saved examples pass S1, S4, `forbid`, and the offline anchors
- [ ] Each mutation M1 to M7 is caught by its target
- [ ] The pass rule fails a confirmed miss and an unconfirmed fact, and passes a re-judge that confirms
- [ ] No network, key or model call; no new package
- [ ] Each anchor matches its own request's example and no other request's

#### Implementation Steps
1. Write `checks.py`: `rubric.run_deterministic` on the scored documents of each example, plus anchor and `forbid` checks from `facts.json`.
2. Write mutations M1 to M7 over copies in temp directories.
3. Write `tests/test_spec_quality.py` in unittest style with real temp files.
4. Add the README section with the two commands, under 15 lines.

## Sequencing

Partition 1, then Partition 2. Partition 1 ends at the Builder's approval of one live run and its examples. Partition 2 starts once the examples are saved. Each partition is reviewed and merged alone, and the repo works after each.

## Risks & Mitigations

- **The first live run costs more than estimated.** Per-call budgets and the running total stop it at $10. The measured cost replaces the estimate in the brief before any second run.
- **The judge misses a real fact.** Re-judge once; a confirmed miss fails the run, and the run's facts are read by hand.
- **The judge accepts a blurred fact.** The quote check and the hand labels are the defence; S2 quotes are shown in the report so the Builder can read them.
- **Examples accepted unread.** Partition 1's stop requires the Builder to read them before Partition 2 uses them.
- **Module overlap.** Partition 1 owns `run.py` and `fixtures/`; Partition 2 owns `checks.py` and the tests and reads `fixtures/`.
