---
summary: "Partition 1 builds the live runner, fixtures, controls and report, then stops for the Builder's approval of one live run and its examples. Partition 2 builds the offline checks, seeded defects and unittest wiring over those examples. Gates for each partition are their own task lines. Covers FR-1 to FR-8."
phase: "tasks"
when_to_load:
  - "When selecting the next task or reviewing completion of either partition."
  - "When checking which requirement a task delivers."
depends_on:
  - "technical-brief.md"
  - "approach.md"
modules:
  - "evals/spec-quality/run.py"
  - "evals/spec-quality/checks.py"
  - "evals/spec-quality/fixtures/"
  - "tests/test_spec_quality.py"
index:
  partition_one: "## Partition: feat/spec-quality-live"
  partition_two: "## Partition: feat/spec-quality-offline"
  initiative_boundary: "## Initiative Boundary"
next_section: "## Partition: feat/spec-quality-live"
---

# Tasks: Spec-Quality Smoke Check

## Partition: feat/spec-quality-live

- [ ] Write `fixtures/<request>/request.md` and `facts.json` for requests 01, 04, 07 and 09, every fact with its quoted sentence, anchor and `must` flag, and a `forbid` list for 04 (FR-2) <!-- id: 1 -->
- [ ] Confirm `evals/headless/tools/common.py` imports without the gavel venv, or copy its `claude -p` wrapper here (FR-4) <!-- id: 2 -->
- [ ] Write `run.py --dry-run` with the worst-case total and the cost guard for `--max-usd` (FR-4, FR-7) <!-- id: 3 -->
- [ ] Write the drafter call with the shipped templates and rubrics, the request and the read-only fixture repo; save each draft and mark a budget-stopped draft incomplete (FR-4) <!-- id: 4 -->
- [ ] Write the fact check: anchor first, judge for missing anchors, S5 and S6 judged fields (FR-1, FR-2) <!-- id: 5 -->
- [ ] Write controls C1 and C2 against the first accepted draft; a missed control marks the run invalid (FR-6) <!-- id: 6 -->
- [ ] Write the report and the pass/fail function, with its constants in one block committed before the first live run (FR-5) <!-- id: 7 -->
- [ ] Run the full suite with `python3 -m unittest discover -s tests/` and record the result (no new failures) <!-- id: 8 -->
- [ ] Run lint with `ruff check evals/spec-quality/` and record the result <!-- id: 9 -->
- [ ] Run Code Review on `feat/spec-quality-live` (separate reviewer) and record the verdict <!-- id: 10 -->
- [ ] Stop and ask the Builder to approve one live run at `--max-usd 10` and to read the examples it produces (FR-4, FR-7) <!-- id: 11 -->

## Partition: feat/spec-quality-offline

- [ ] Write `checks.py`: `rubric.run_deterministic` on the three documents of each example, plus the anchor and `forbid` checks (FR-1, FR-3) <!-- id: 12 -->
- [ ] Write mutations M1 to M7 over copies of the examples in temp directories (FR-6) <!-- id: 13 -->
- [ ] Write `tests/test_spec_quality.py` in unittest style with real temp files; cover clean examples, each mutation, the pass/fail rule with one and two misses, and the anchor match across requests (FR-3, FR-5, FR-6) <!-- id: 14 -->
- [ ] Add the README section with both commands, under 15 lines (FR-7) <!-- id: 15 -->
- [ ] Run the full suite with `python3 -m unittest discover -s tests/` and record the result <!-- id: 16 -->
- [ ] Run lint with `ruff check evals/spec-quality/ tests/test_spec_quality.py` and record the result <!-- id: 17 -->
- [ ] Run Code Review on `feat/spec-quality-offline` (separate reviewer) and record the verdict <!-- id: 18 -->

## Initiative Boundary

- [ ] Commit the three kept Long-Specs reports into `evals/headless/reports/` before the Long-Specs worktree is deleted (FR-8) <!-- id: 19 -->
- [ ] Update canon and archive on the initiative branch (synthesize canon, `archive --type initiative`, `update-index`, commit) before opening the PR <!-- id: 20 -->
- [ ] Open PR: initiative/spec-quality-smoke -> master and await merge approval before continuing <!-- id: 21 -->
