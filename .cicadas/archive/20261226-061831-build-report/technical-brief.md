---
summary: "Add `cicadas.py report {initiative}`, which writes one self-contained HTML page showing where a build stands: flow, procedural gates, open items and document links. Every status names its evidence; a gate with no evidence shows as `no record`, never done."
phase: "clarify"
when_to_load:
  - "When checking the goals, scope or acceptance criteria of the build report."
  - "When reviewing whether a gate or stage status is justified by recorded evidence."
depends_on: []
modules:
  - "src/cicadas/scripts/report.py"
  - "src/cicadas/scripts/report_evidence.py"
  - "src/cicadas/scripts/get_events.py"
  - "src/cicadas/scripts/command_registry.py"
  - "src/cicadas/SKILL.md"
index:
  problem: "## Problem Statement"
  goals_non_goals: "## Goals and Non-Goals"
  affected_modules: "## Affected Modules"
  users_operators: "## Users and Operators Affected"
  success_criteria: "## Success Criteria"
  requirements: "## Functional Requirements and Acceptance Criteria"
  risks_rollback: "## Risks and Rollback"
  observability_testing: "## Observability and Testing Expectations"
  open_questions: "## Open Questions"
next_section: "Problem Statement"
---

# Technical Brief: build-report

## Progress

- [x] Problem Statement
- [x] Goals and Non-Goals
- [x] Affected Modules
- [x] Users and Operators Affected
- [x] Success Criteria
- [x] Functional Requirements and Acceptance Criteria
- [x] Risks and Rollback
- [x] Observability and Testing Expectations
- [x] Open Questions

## Problem Statement

At the end of a build the agent writes a long text summary. A reader cannot quickly see what was done, what was skipped, or where the documents are. The summary is also written from the agent's memory, so it can differ from what was recorded.

The recorded state is uneven. Of the 58 archive folders in this repository, only the newer ones have `events.jsonl` or `lifecycle.json`, and only 4 have `review.md`. The report must show those gaps, not fill them in.

## Goals and Non-Goals

### Goals

- One command, one HTML page, readable in about a minute.
- Every status names the record it came from.
- Missing evidence is visible.

### Non-Goals

- Review and portfolio views ("legible specs and operator awareness").
- Defining a QA phase (punchlist item 2), or running any gate.
- Recording gates explicitly (the later `quality-gates` initiative).
- Publishing the page anywhere.
- Fixing `history.py` or `open_pr.py`; defects found there are listed in `decisions.md`.

## Affected Modules

| Module / Path | Expected Change | Notes |
|---------------|-----------------|-------|
| `src/cicadas/scripts/report_evidence.py` | Add | Locate the folder, read records, evaluate gates and stages |
| `src/cicadas/scripts/report.py` | Add | Command line and HTML |
| `src/cicadas/scripts/get_events.py` | Modify | Optional `folder` argument so archived logs can be read |
| `src/cicadas/scripts/command_registry.py` | Modify | Register `report` |
| `src/cicadas/SKILL.md` | Modify | Completion steps, skip marker, command rows |
| `src/cicadas/templates/{tasks,tweaklet,buglet}.md` | Modify | One gate per task line |
| `README.md`, `CLAUDE.md`, `src/cicadas/README.md`, `release-notes.md` | Document | Short entries |
| `tests/` | Add / modify | New report tests; small changes to three existing files |

## Users and Operators Affected

| Operator / User | Impact |
|-----------------|--------|
| Builder | Reads one page instead of a long summary |
| Implementation agent | Runs `report` at completion and links to the page; marks skipped gates with a reason |
| `get-events` callers | None: existing arguments and output are unchanged |

## Success Criteria

- For `multi-harness-support`, every link resolves and the gates match the list in `approach.md`.
- Every folder in `.cicadas/archive/` produces a page with exit code 0.
- No gate is shown as done without a named, unambiguous record. Ambiguous evidence shows as open or `no record`.
- The full test suite passes.

## Functional Requirements and Acceptance Criteria

### FR-1: Report command

- **Requirement:** `cicadas.py report {initiative}` writes one HTML file for an active or archived initiative, tweak or bug.
- **Acceptance criteria:**
  - Default output is `report.html` in the initiative's own folder; `--output PATH` overrides it. The path is printed and the exit code is 0.
  - An unknown name prints an error and exits 1 without writing a file.
  - A leftover `active/{name}/` folder that holds only `events.jsonl` does not hide the archived folder.

### FR-2: Document and PR links

- **Requirement:** The page links to each supporting document that exists, and to PRs whose address is recorded or can be derived offline.
- **Acceptance criteria:**
  - Links are relative to the output file, and every one resolves, including with `--output`.
  - A page generated in `active/` keeps working after `archive` moves the folder.
  - For `multi-harness-support` the page links to `https://github.com/ecodan/cicadas/pull/28`. With no evidence there is no PR link.

### FR-3: Flow

- **Requirement:** The page shows Emergence, Kickoff, each partition, Merges, Review, Canon and Final PR in order, each with a state.
- **Acceptance criteria:**
  - A partly built initiative shows finished stages done, the started one current and later ones not reached, even though their tasks are listed unchecked.
  - An archived build with no evidence for a stage shows `no record`, not `not reached`.
  - A tweak or bug shows its single branch and no Merges stage, and can show every stage done once its PR is merged.

### FR-4: Gate checklist

- **Requirement:** The page always lists all eleven gates: tests, lint, deep code review, security review, requirement alignment, QA testing, Reflect, docs update, manual verification, canon synthesis, final PR. Each is done, open, skipped or `no record`.
- **Acceptance criteria:**
  - A gate with no evidence shows `no record`.
  - A task marked `skipped: reason` shows the gate as skipped with the reason.
  - A `BLOCK` verdict shows code review as open even if a task line is checked.
  - Tests, lint, code review and Reflect are done only when every partition is covered; otherwise the gate is open and names the uncovered partitions.

### FR-5: Evidence

- **Requirement:** Every gate and stage states the record behind it.
- **Acceptance criteria:**
  - Each done, open or skipped item names a file, event or commit; task evidence quotes the line.
  - A task is evidence for a gate only if doing that gate is the task's own leading instruction. A gate mentioned later in the line is not evidence.
  - A merge or PR counts only if it belongs to this build, not to another build with the same name.

### FR-6: Recorded sources only

- **Requirement:** Data comes only from the initiative folder, `registry.json`, `index.json`, events through `get_events`, and local git. No network or model call.
- **Acceptance criteria:**
  - Git is only read; no `fetch`, `push` or host CLI runs.
  - `get_events` reads an archived log when given the folder, and behaves as before without it.

### FR-7: Gates are data

- **Requirement:** The gate list is one table that the evaluator and renderer iterate.
- **Acceptance criteria:**
  - A test adds a gate row and it appears on the page with no other change.

### FR-8: Page quality

- **Requirement:** The page is self-contained, needs no script, works in light and dark mode, and is safe with untrusted text.
- **Acceptance criteria:**
  - The page states when it was generated and what could not be known at that time.
  - There is no script and no external resource; the only external addresses are PR links.
  - Every state is written as a word next to its symbol.
  - `<script>` in a task title appears as text.

### FR-9: Completion instructions

- **Requirement:** `SKILL.md` tells the agent to generate the report at completion and link to it instead of writing a long summary.
- **Acceptance criteria:**
  - The initiative and the tweak/bug completion steps both include the command, after archive and before the commit.
  - `SKILL.md` documents the `skipped: reason` marker.
  - The three task templates say to give each gate its own task line, because that is where task lines are written.
  - It says to generate the page again after the PR merges, to see the final state.

### FR-10: Missing and malformed input

- **Requirement:** A missing or malformed record is named on the page and never causes a crash.
- **Acceptance criteria:**
  - With no `lifecycle.json`, or with invalid JSON in any record, the page is written, names the file, and the exit code is 0.
  - Outside a git repository the page is written and says git evidence is unavailable.

## Risks and Rollback

| Risk | Likelihood | Impact | Mitigation | Rollback |
|------|------------|--------|------------|----------|
| A task line is wrongly read as proof of a gate | Low | High | Match only the leading instruction, quote the line, test against real false matches | Remove the pattern from the gate row |
| A finished gate shows `no record` because its line covers several gates | High | Low | The safe direction; the task templates ask for one gate per line, and explicit records come with `quality-gates` | None needed |
| The page is a snapshot and goes stale | High | Low | State the time and what was not known yet; regenerate after the merge | Delete `report.html` |

The feature is additive: removing the command and the instruction lines restores current behavior.

## Observability and Testing Expectations

- **Observability:** The command prints the output path. The page lists each record as read, missing or malformed.
- **Tests:** Real temporary folders and git repositories for the six cases in the source: finished, partly built, skipped gate, no lifecycle file, tweak, HTML in a task title. Plus a run over this repository's archives.
- **Manual verification:** Look at one page in light and dark mode.

## Open Questions

- None blocking. Assumptions are in `decisions.md`.
