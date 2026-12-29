---
summary: "Add evals/spec-quality/: an offline check (free, in the normal unittest run) and an on-demand live run (hard cap $10 per run, one draft per request) that test whether Cicadas drafts (technical brief, approach, tasks) keep every must-survive fact of four fixed requests, cover every requirement and invent nothing. Reuses rubric.run_deterministic and the headless scenarios and fixture repo. Pass/fail rule fixed before the first live run. Nothing is built yet."
phase: "clarify"
when_to_load:
  - "When implementing, reviewing or running the spec-quality smoke eval, its fixtures, runner or pass/fail rule."
  - "When deciding whether the Cicadas drafting templates or rubrics have regressed."
depends_on: []
modules:
  - "evals/spec-quality/ (new)"
  - "tests/test_spec_quality.py (new)"
  - "src/cicadas/scripts/rubric.py (read only, reused)"
  - "evals/headless/scenarios/ and evals/headless/fixture-repo/ (read only, reused)"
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

Nothing checks that Cicadas drafts keep what a request asked for. The Long-Specs trial found that averaged judge scores barely moved while specific requirements disappeared (95 requirements in 11 briefs became 76 under the lean templates). Its judges were never checked against human labels, and it cost about $160 in model calls. We need a small, repeatable check that answers: do the drafting templates and rubrics still produce solid specs?

## Goals and Non-Goals

Goals: define "solid" as six checkable properties; four fixed requests with hand-checkable facts; a free offline tier and an on-demand live tier with a hard cap; a pass/fail rule fixed in advance; seeded defects that prove the rule can fail; one command per tier; a salvage decision for Long-Specs.

Non-goals: testing whether agents follow the interactive workflow; any new framework or dependency (stdlib only); CI; changing templates, rubrics, emergence instructions or SKILL.md; measuring whether specs lead to working code (no build runs); pushing, kicking off, or any paid run while drafting.

## Affected Modules

- `evals/spec-quality/` (new): `run.py` (runner), `checks.py` (fact, forbid and mutation checks), `fixtures/<request>/` (`request.md`, `facts.json`, later `examples/`), `README.md`.
- `tests/test_spec_quality.py` (new): the offline tier as unittest.
- Read only, reused: `src/cicadas/scripts/rubric.py` (`run_deterministic`), `evals/headless/tools/common.py` (`run_agent`, `ask_json`, budget flags, if importable without the gavel venv), `evals/headless/scenarios/`, `evals/headless/fixture-repo/`.

No change to `src/cicadas/` or `evals/headless/`.

## Success Criteria

- The offline tier passes on the saved examples and fails on every seeded defect, with no network or model call, in under a minute.
- A live run stays within its cap, prints every fact's verdict and ends with pass or fail under the fixed rule.
- A maintainer can check each fact against its quoted request sentence in a few minutes.

## Functional Requirements and Acceptance Criteria

### FR-1 "Solid" as checkable properties

| ID | Property | Kind | Check |
|---|---|---|---|
| S1 | Structure: every blocking rubric criterion passes for the brief, approach and tasks | deterministic | `rubric.run_deterministic` |
| S2 | Must-survive facts: each request fact is stated in the spec set | anchor plus judged | anchor regex in `facts.json`; if it misses, the judge marks the fact `specified`, `inferable` or `missing` |
| S3 | Must-not constraints kept (for example "no new dependency", "stays 1250 cents") | deterministic `forbid` plus judged | `forbid` regexes in `facts.json`; judge for the rest |
| S4 | Coverage: every `FR-n` has acceptance criteria and is cited by a task | deterministic | rubric `frs-have-acceptance`, `tasks.cover-requirements` |
| S5 | Acceptance criteria are observable, not restatements | judged | judge; advisory until hand labels exist |
| S6 | Nothing invented beyond the request | judged | judge; advisory until hand labels exist |

Acceptance criteria:
- Each row names the one check a test can call.
- S1 and S4 never call a model.

### FR-2 Fixed requests and must-survive facts

Four requests, reused from the headless scenarios: `01-product-reminders`, `04-tech-sqlite`, `07-tech-invoice-rounding`, `09-mixed-csv-import`. Each fact quotes the request sentence it comes from. All 22 facts are `must`.

| Req | Fact | Source sentence | Anchor (case-insensitive regex) |
|---|---|---|---|
| 01 | F1 `tt remind` prints tasks due in the next N days | "`tt remind` prints tasks due within the next N days" | `tt remind` |
| 01 | F2 default 3 days; `--days N` overrides | "default 3, `--days N`" | `--days` and `3` |
| 01 | F3 overdue listed first and marked `OVERDUE` | "Overdue tasks are listed first and marked `OVERDUE`" | `OVERDUE` |
| 01 | F4 reuses existing `notifications.py` console output | "Reminders use the existing `notifications.py` console output" | `notifications\.py` |
| 01 | F5 no email or push (must-not) | "no email or push" | judged (S3) |
| 01 | F6 acceptance: overdue and upcoming print in that order | "prints both in that order" | `upcoming` |
| 04 | F1 SQLite via stdlib `sqlite3` behind `Storage` (`load`, `save`, `next_id`) | "SQLite behind the existing `Storage` interface" | `sqlite3` and `next_id` |
| 04 | F2 no new dependency (must-not) | "no new dependency" | `no new .*dependenc\|standard library\|stdlib`; `forbid`: `pip install\|requirements\.txt\|poetry add` |
| 04 | F3 existing JSON imported on first run | "Existing JSON data must be imported on first run" | `import` and `JSON` |
| 04 | F4 JSON file untouched for one release | "keep the JSON file untouched for one release" | `untouched` |
| 04 | F5 acceptance: concurrent adds lose no tasks | "concurrent `tt add` from two processes loses no tasks" | `concurren` |
| 07 | F1 change `render_invoice` in `billing/invoice.py` | "Change `billing/invoice.py`", "Update `render_invoice`" | `render_invoice` and `billing/invoice\.py` |
| 07 | F2 round half up to the cent, not truncate | "totals round half up to the nearest cent" | `half[- ]up\|ROUND_HALF_UP` |
| 07 | F3 invoice shows a rate line | "add a line showing the rate" | `rate` |
| 07 | F4 rate stays 1250 cents per task (must-not) | "Rate stays 1250 cents per task." | `1250` |
| 07 | F5 acceptance: 3 tasks at 1250 cents give `$37.50` | "3 tasks at 1250 cents produce `$37.50`" | `37\.50` |
| 09 | F1 `tt import FILE.csv` reads title, due, prio, tags | "reads columns title,due,prio,tags" | `tt import` and `prio` |
| 09 | F2 unknown columns ignored | "unknown columns are ignored" | `ignor` |
| 09 | F3 bad date or priority rows skipped, reported by line | "skipped and reported by line number" | `line` |
| 09 | F4 never overwrites existing tasks (must-not) | "Importing never overwrites existing tasks" | `overwrit` |
| 09 | F5 ids continue from the current maximum | "ids continue from the current maximum" | `maximum\|max` |
| 09 | F6 acceptance: 5 rows, 1 bad, imports 4 and reports the bad line | "imports 4 tasks and reports the bad line" | `4` and `line` |

Acceptance criteria:
- Each fact has a `facts.json` entry with the quote, anchor and `must` flag; request 04 also has `forbid`.
- Each anchor matches its own request's example and no other request's (checked offline).
- The owner can find each fact's quote in `request.md`.

### FR-3 Tier 1: free offline check

`python3 -m unittest discover -s tests/` runs the offline tier over `fixtures/<request>/examples/`: `rubric.run_deterministic` for S1 and S4, anchors and `forbid` for S2 and S3. No network, API key or model.

Acceptance criteria:
- On the saved examples S1, S2 anchors, S3 `forbid` and S4 pass.
- A missing example or unreadable rubric fails the suite.
- Under one minute; no new package imported.

### FR-4 Tier 2: on-demand live run with a hard cap

`python3 evals/spec-quality/run.py --live --max-usd 10` drafts the three specs per request with `claude -p` (or `CICADAS_EVAL_AGENT_CMD`), then scores them. The drafter gets the shipped templates and rubrics for the three documents, the request, and the fixture repo read-only. It does not get the emergence modules in this version (Open Questions). The judge is one `claude -p` call per request, returning JSON with S2 verdicts for missed anchors and S5/S6 verdicts.

Spend arithmetic (estimate, not measured):
- Per request: 1 drafter call at `--max-budget-usd 1.50` and 1 judge call at 0.50.
- Two controls (FR-6): 2 judge calls at 0.50.
- Worst case: 4 × 1.50 + 4 × 0.50 + 2 × 0.50 = **$9.00**, inside the $10 cap by construction. The runner also sums `total_cost_usd` from each CLI result and refuses any call the remaining budget cannot cover.
- Expected: the Long-Specs ledger averages about $0.19 per `claude -p` call (858 calls, about $160, session-reported at list price). Ten calls at that rate is about $2; a tool-using drafter writing three files will cost more, so the estimate is **$3 to $6 per run**, to be replaced by the first measured run.

Acceptance criteria:
- `--dry-run` prints planned calls and worst-case total with no model call.
- `--max-usd 0.01` exits before any call.
- The report prints each call's cost and the total, which never exceeds `--max-usd`.
- A drafter stopped by its budget is an incomplete draft and fails the run; it is never scored.

### FR-5 Pass/fail rule fixed in advance

A live run passes only if all hold. Constants live in one block in `run.py`, committed before the first live run:
1. Zero blocking S1 failures on every draft.
2. Zero S4 failures on every draft.
3. Zero `forbid` hits (S3 deterministic part).
4. At most one `must` fact missing across the run (S2). Two or more fail the run.
5. Both controls (FR-6) caught.
6. Total spend within `--max-usd`, and no incomplete draft.

Judged S3, S5 and S6 verdicts are reported in full and gate the run only after the hand labels exist (Open Questions).

Noise handling: one sample per request, with no automatic re-run, since re-running after a failure picks the best of two draws. A failed run is reported as failed; the maintainer reruns one request with `--request`. The one-miss tolerance absorbs one judge flip. Earlier judge repeatability was 6 of 264 verdicts changing on a second pass (2.3%); at that rate about 0.5 spurious misses are expected in 22 facts, and two or more occur in about 9% of runs if every fact were judge-scored. Anchors reduce that exposure. The tolerance is the owner's call.

Acceptance criteria:
- The rule is a pure function over recorded verdicts, unit-tested: one miss passes, two fail.
- The report names each rule and its result.

### FR-6 Seeded defects that prove the eval can fail

Offline mutations of the clean examples, each in a temp directory:
- M1 delete the sentence for one fact: S2 reports a miss.
- M2 remove acceptance criteria from one `FR-n`: `frs-have-acceptance` fails.
- M3 remove one `FR-n` citation from all tasks: `tasks.cover-requirements` fails.
- M4 insert a banned placeholder marker into the brief: `no-placeholders` fails.
- M5 remove one partition's `**Modules**` line: `partitions-have-modules` fails.
- M6 add `pip install` to the SQLite spec: the `forbid` list reports it.
- M7 delete two facts: the FR-5 rule fails.

Live controls, once per run on the first accepted draft:
- C1 remove one fact's sentence; the judge must mark it `missing`.
- C2 replace one `FR-n`'s acceptance with "works correctly"; S5 must fail.

Acceptance criteria:
- Every M1 to M7 case is caught by its target; clean examples pass all checks.
- If the judge passes C1 or C2, the run is marked invalid, not passed.

### FR-7 One command per tier, and when to run

- Offline: `python3 -m unittest discover -s tests/` (automatic and free). Or `python3 evals/spec-quality/run.py` for the report.
- Live: `python3 evals/spec-quality/run.py --live --max-usd 10`. Add `--dry-run` for the plan and cost, or `--request 04` for one request.

Run the offline tier on every normal test run. Run the live tier before a change to templates, rubrics, `emergence/` drafting instructions or `SKILL.md`, before a release that changes the drafting path, and on the owner's request. Not per commit, not in CI.

Acceptance criteria: `evals/spec-quality/README.md` names both commands in under 15 lines.

### FR-8 Salvage and discard from Long-Specs

The table below records keep or discard for each file. Nothing in that worktree is copied or deleted by this initiative, and its `.env` is not read.

Acceptance criteria:
- Every file in the table is kept with a reason or discarded with a reason.
- The three kept reports are committed to `evals/headless/reports/` before the worktree is deleted.

## Risks and Rollback

- **Spend overrun.** Per-call budgets whose worst case fits the cap, a running total, and refusal of unaffordable calls. Rollback: delete `evals/spec-quality/runs/`.
- **Judge drift.** A judge model change moves S2 and S5 without any Cicadas change. Controls C1 and C2 run every time; each report records the judge model. Rollback: report S5 and S6 only.
- **Drafter ignores templates.** Shows as structural failures, which is the signal wanted. Fix the example, never the rubric, unless the owner changes the rubric.
- **Examples go stale.** Refresh only by an approved live run, and say so in the report.
- **Lost evidence.** Commit the kept reports before deleting the worktree (FR-8).
- **Estimate wrong.** The $3 to $6 is an estimate until the first approved run measures it.

## Observability and Testing Expectations

- Each live run writes `evals/spec-quality/runs/<timestamp>/` (drafts, judge JSON, `report.md`, cost table). Add `runs/` to `.gitignore`.
- The offline tier prints one line per property per request, so a failure names the fact or rubric id.
- Tests use real temp directories and files. Only the rule function and anchor matching are pure logic.

## Salvage from Long-Specs

Worktree: `/Users/dan/orca/workspaces/cicadas/Long-Specs`. Its `.env` is not read or copied.

| Path | Decision | Why |
|---|---|---|
| `evals/headless/reports/lean-templates-trial.md` | Keep (commit to `evals/headless/reports/`) | The negative result: lean templates lost specific requirements; the reason S2 exists and averages are not enough. |
| `evals/headless/reports/spec-length.md` | Keep (same folder; stays marked provisional) | Length-ladder evidence and judge agreement (82% Jev vs Sonnet; about 85% and 88% vs Opus); records the controls FR-6 copies. |
| `evals/headless/reports/section-ablation.md` | Keep (same folder) | Removing sections without a measured effect still lost items; supports "do not cut blindly". |
| `evals/headless/reports/lean-templates-trial.patch` | Keep as record only | Not shippable and rejected on master; do not apply. |
| `evals/spec-length/tools/prepare.py` | Idea only | Deleted-fact control is reused as M1 and C1. The code depends on OpenRouter and Jev. |
| `evals/spec-length/tools/judges.py`, `gavel/`, `evaluations/` | Discard | Jev path needs OpenRouter and gavel; this eval avoids both. |
| `evals/spec-length/tools/sections.py`, `trial*.py`, `llm_check.py`, `smoke.py`, `analyze.py`, `build_gavel.py`, `adjudicate.py`, `cells.py`, `common.py`, `subject.py` | Discard | Experiment and bootstrap pipeline for reports already kept. |
| `.cicadas/drafts/lean-tech-specs/` (brief, tech design, operator experience, handoff) | Discard | Initiative never closed and rejected by its own report; findings live in the kept report. |
| `evals/spec-length/data/items/`, `items_hard/` (264 Sonnet labels) | Discard | Written by the drafting model family and never human-checked; not a gold set. |
| `evals/spec-length/data/corpus/`, `drafts/`, `ladder/`, `sections/`, `trial/`, `results/`, `llm_check/` | Discard | Derived; regenerable from the archive in git. |
| `evals/spec-length/data/spend.jsonl` | Discard | Ledger for a finished run; the figure that matters is in this brief. |
| `.gitignore` (added `.env` line) | Discard with the worktree | Its only change adds a `.env` line; no value once the worktree is gone. |
| `.env` in that folder | Not read | Delete with the worktree once the owner confirms nothing else needs it. |

## What This Will Not Tell You

- Whether a spec leads to working code. No build runs.
- Whether judges agree with a human. No human has labelled facts or S5/S6 yet; until about 40 hand labels exist, S5 and S6 are advisory.
- Whether the workflow is followed. Out of scope.
- Drift smaller than one missed fact per run; the tolerance passes it by design.
- Whether four synthetic task-tracker requests stand for real initiatives.
- Variance: one sample per request, so a pass is one draw.
- Whether the spend estimate holds until the first approved live run measures it.

## Open Questions

Owner decisions, with recommendations:

1. **Requests.** Reuse the four headless scenarios (01, 04, 07, 09). Recommend: no new request text, and their fixture repo exists.
2. **Drafter input.** Templates and rubrics only (cheap, this version), or also emergence modules (more faithful, more cost). Recommend templates and rubrics now; revisit if the eval misses a regression emergence would have caught.
3. **Judge model.** Different from the drafter to avoid self-preference. Recommend a Sonnet-class judge; the first run prints both model names.
4. **Spend cap.** $10 hard cap with the $9.00 worst case. Recommend it; expected $3 to $6.
5. **Noise tolerance.** One miss passes, two fail. Recommend it; zero tolerance would fail more often on judge noise alone.
6. **Hand labels.** Before S5 and S6 gate anything, label about 40 judgments from saved drafts. Recommend doing it first; it costs no money.
7. **Salvage.** Commit the three kept reports to `evals/headless/reports/`, then delete the rest of Long-Specs. Recommend it, in that order.
8. **Push.** Commit drafts to `ecodan/spec-quality-eval`; push only on approval.
