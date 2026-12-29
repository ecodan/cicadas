---
summary: "Two sequential partitions. First the live runner with fixtures, spend guard, judge and controls, then one approved live run to produce the saved examples. Then the offline checks, seeded-defect tests and the unittest wiring over those examples. No partition touches src/cicadas/ or the headless evals."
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

## Strategy

Two partitions, done in order. The offline tier cannot be tested against real drafts until a live run has produced them, so the live runner comes first. Its first run needs the Builder's spend approval and an accepted draft set; after that the offline tier is built against the accepted examples. Nothing runs in CI, and no partition edits templates, rubrics or drafting instructions.

## Partitions (Feature Branches)

### Partition 1: Live runner and saved examples → `feat/spec-quality-live`
**Modules**: `evals/spec-quality/run.py`, `evals/spec-quality/fixtures/`
**Scope**: `fixtures/<request>/request.md` and `facts.json` for the four requests (with `forbid` for 04); `run.py --live` with `--dry-run`, `--max-usd`, `--request`; the drafter call; the judge call with S2, S5 and S6 fields; the two judge controls; the report and the pass/fail rule constants. Stops before the first real run for Builder approval of the spend and of the examples.
**Dependencies**: None.

#### Artifact Type
cli

#### How to Run
- start: `python3 evals/spec-quality/run.py --dry-run`
- ready-check: the dry run lists four requests, the planned calls and a worst-case total of $9.00 or less
- teardown: none

#### Acceptance Criteria
- [ ] `--dry-run` makes no model call and prints the planned calls and worst-case total
- [ ] `--live --max-usd 0.01` exits before any call
- [ ] A live run writes drafts, judge JSON, `report.md` and a cost table under `evals/spec-quality/runs/<timestamp>/`
- [ ] The report prints the total from the CLI results and it never exceeds `--max-usd`
- [ ] The pass/fail constants are in one block and match the technical brief (FR-5)
- [ ] Controls C1 and C2 run, and a missed control marks the run invalid
- [ ] Each fact's anchor and `forbid` entries are present in `facts.json`
- [ ] `python3 -m unittest discover -s tests/` still passes with no new test failures (the offline tests come in partition 2)

#### Implementation Steps
1. Write `fixtures/<request>/request.md` (copied from `evals/headless/scenarios/`) and `facts.json` for each of the four requests, with the quoted sentence, anchor and `must` flag for every fact.
2. Confirm that `evals/headless/tools/common.py` `run_agent` and `ask_json` can be imported without the gavel venv. If not, copy the small `claude -p` wrapper and its budget flags here. Do not import gavel.
3. Write `run.py` `--dry-run`, the cost guard and the running total from each CLI JSON result.
4. Write the drafter call with the shipped templates and rubrics for the three documents, plus the fixture repo as read-only context. Save each draft and mark a stopped call as incomplete.
5. Write the fact check: the anchor first, then the judge for anchors that miss. Write the judge prompt with the S5 and S6 fields.
6. Write controls C1 and C2 against the first accepted draft.
7. Write the report and the pass/fail function over the recorded verdicts. Fix the constants in one block and commit before the first real run.
8. Stop. Report the dry-run plan and cost to the Builder and ask for approval of one live run at the cap and of the examples it produces.

### Partition 2: Offline checks and seeded defects → `feat/spec-quality-offline`
**Modules**: `evals/spec-quality/checks.py`, `tests/test_spec_quality.py`
**Scope**: The deterministic checks over the saved examples (S1 through `rubric.run_deterministic`, S2 anchors, S3 `forbid`, S4); the seven mutations M1 to M7; the pass/fail function's unit test; the `unittest` wiring; the `README.md` section with both commands.
**Dependencies**: Requires Partition 1's accepted examples under `fixtures/<request>/examples/`.

#### Artifact Type
library

#### How to Run
- start: `python3 -m unittest discover -s tests/`
- ready-check: the suite prints the spec-quality tests among its results
- teardown: none

#### Acceptance Criteria
- [ ] The clean examples pass S1, S2 anchors, S3 `forbid` and S4
- [ ] Each mutation M1 to M6 fails the check it targets, and M7 fails the run rule
- [ ] The pass/fail function passes one missed fact and fails two
- [ ] The suite needs no network, no API key and no model call, and imports no new package
- [ ] Each anchor matches its own request's example and no other request's

#### Implementation Steps
1. Write `checks.py`: call `rubric.run_deterministic` for each example's three documents; anchor and `forbid` checks from `facts.json`.
2. Write the mutation functions M1 to M7 over copies of the examples in a temp directory.
3. Write `tests/test_spec_quality.py` in unittest style with real temp directories and files.
4. Add the README section with the two commands (under 15 lines).

## Sequencing

Partition 1 first, then Partition 2. Partition 1 ends at a stop for the Builder's approval of one live run and of the examples. Partition 2 starts only after the examples are saved. Each partition is reviewed and merged on its own, and the repo works after each.

## Risks & Mitigations

- **The first live run costs more than estimated.** Per-call budgets and the running total stop it at $10. The measured cost replaces the estimate in the brief before any second run.
- **The judge marks a real fact as missing.** The one-miss tolerance and the controls keep one flip from failing the run. A second miss fails the run and the examples are read by hand.
- **Examples are accepted before they are read.** Partition 1's stop requires the Builder to read the examples before Partition 2 uses them.
- **Module overlap.** Partition 1 owns `run.py` and `fixtures/`; Partition 2 owns `checks.py` and the tests. `fixtures/` is read in Partition 2 but written only in Partition 1.
