---
summary: "Partition 1 builds the live runner with emergence-driven drafting, per-fact judging with quote verification, single-fact re-judge and budget caps, then stops for approval of one live run. Partition 2 builds offline checks, seeded defects and unittest wiring over the accepted examples. Each gate is its own task line. Covers FR-1 to FR-8."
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

> Note: the re-judge reserve and the blur-based controls were replaced by the control gate on fixed copies and by per-call ceilings. See amendments A5 to A12 in technical-brief.md. Those amendments were proposed by the builder agent and are NOT approved by the owner.

## Partition: feat/spec-quality-live

- [x] Write `fixtures/<request>/request.md` and `facts.json` for requests 01 (prd), 04 (technical-brief) and 09 (prd), from `fixture-plan.md`, with source quotes, kinds, anchors and the `forbid` list for 04 (FR-2) <!-- id: 1 -->
- [x] Confirm `evals/headless/tools/common.py` imports without the gavel venv, or copy its `claude -p` wrapper with budget flags (FR-4) <!-- id: 2 -->
- [x] Write `run.py --dry-run` with the worst-case total and the cost guard for `--max-usd` (FR-4, FR-7) <!-- id: 3 -->
- [x] Write the drafter call: profile choice per `clarify.md`; `clarify.md`, `approach.md` and `tasks.md` read in place from `src/cicadas/emergence/`; matching templates and rubrics; read-only fixture repo; non-interactive. Save each draft and mark a budget-stopped draft incomplete (FR-4) <!-- id: 4 -->
- [x] Write the judge call: every fact against its source sentence, `specified` | `blurred` | `missing`, a quote for `specified`; verify each quote in the draft after whitespace normalization (FR-2, FR-4) <!-- id: 5 -->
- [x] Write the single-fact re-judge for each `blurred`, `missing` or unverified fact, drawn from the reserve; a fact that cannot be re-judged is a confirmed miss (FR-4, FR-5) <!-- id: 6 -->
- [x] Write controls C1 and C2 on the first accepted draft; a judge that passes either marks the run invalid (FR-6) <!-- id: 7 -->
- [x] Write the report and the pass rule function, constants in one block committed before the first live run (FR-5) <!-- id: 8 -->
- [x] Run the full suite with `python3 -m unittest discover -s tests/` and record the result (no new failures) <!-- id: 9 -->
- [x] Run lint with `ruff check evals/spec-quality/` and record the result <!-- id: 10 -->
- [x] Run Code Review on `feat/spec-quality-live` (separate reviewer) and record the verdict <!-- id: 11 -->
- [x] Stop and ask the Builder to approve one live run and to read the examples it produces (FR-4, FR-7). Closed: the owner approved each paid run (the caps were $10, then $5, then $3; the run that counts is 20261230T025458Z at $3). The owner did not separately read the example drafts; the owner approved saving them on the summary. <!-- id: 12 -->

## Partition: feat/spec-quality-offline

- [x] Write `checks.py`: `rubric.run_deterministic` on the scored documents, plus anchor and `forbid` checks from `facts.json` (FR-1, FR-3) <!-- id: 13 -->
- [x] Write mutations M1 to M7 over copies of the examples in temp directories (FR-6) <!-- id: 14 -->
- [x] Write `tests/test_spec_quality.py` in unittest style with real temp files; cover clean examples, each mutation, the pass rule with a confirmed miss, an unconfirmed fact and a confirming re-judge, and anchors matching their own request only (FR-3, FR-5, FR-6) <!-- id: 15 -->
- [x] Add the README section with both commands, under 15 lines (FR-7) <!-- id: 16 -->
- [x] Run the full suite with `python3 -m unittest discover -s tests/` and record the result <!-- id: 17 -->
- [x] Run lint with `ruff check evals/spec-quality/ tests/test_spec_quality.py` and record the result <!-- id: 18 -->
- [x] Run Code Review on `feat/spec-quality-offline` (separate reviewer) and record the verdict <!-- id: 19 -->

## Initiative Boundary

- [x] Commit the kept Long-Specs reports into `evals/headless/reports/` before the Long-Specs worktree is deleted (FR-8) <!-- id: 20 -->
- [x] Update canon and archive on the initiative branch (synthesize canon, `archive --type initiative`, `update-index`, commit) before opening the PR <!-- id: 21 -->
- [ ] Open PR: initiative/spec-quality-smoke -> master and await merge approval before continuing <!-- id: 22 -->
