---
summary: "A maintainer-only tool in tools/tuner/ that reviews Cicadas runs in named projects (token use, value of checks and round-trips, outside techniques), optionally trials leaner instructions, and writes one private findings file to an inbox in the Cicadas checkout."
phase: "clarify"
when_to_load:
  - "When changing what the tuner reads, measures, trials or writes."
depends_on: []
modules:
  - "tools/tuner"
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

# Technical Brief: tuning-skill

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

Nobody looks across Cicadas runs, so friction repeats. The maintainer cannot tell whether specs and instructions could be shorter with the same results, whether checks and round-trips earn their cost, or whether Cicadas lags current practice.

## Goals and Non-Goals

### Goals

- Measure text and token use, and how often each check changed anything.
- Prove a proposed cut on sample requirements when the maintainer asks.
- Get findings to the maintainer without publishing anything from a reviewed project.

### Non-Goals

- Shipping the tool with Cicadas installs, or scheduling and hooks.
- Editing Cicadas, its instructions or a project's specs.
- Comparing the code built from two instruction versions.

## Affected Modules

| Module / Path | Expected Change | Notes |
|---------------|-----------------|-------|
| `tools/tuner/` | Add | Instructions and scripts; outside the packaged `src/cicadas` |
| `tests/test_tuner_*.py` | Add | Real temporary filesystems |
| `.gitignore` | Modify | Ignore `.cicadas/inbox/` |
| `evals/headless/` | Read only | Sample requirements and runner |

## Users and Operators Affected

| Operator / User | Impact |
|-----------------|--------|
| Cicadas maintainer | Runs it by hand and promotes findings |
| Reviewed project | Read only; nothing written there |

## Success Criteria

- A run on a project produces counts and a findings file in the inbox, and leaves the project unchanged.
- A findings file containing a project name, path or copied project text is refused.
- A trial cannot start without the confirmed number of agent runs.

## Functional Requirements and Acceptance Criteria

### FR-1: Starting a run (source R1, R3)

- **Requirement:** A maintainer names one or more projects and a record level; the default is level 1. Any harness can follow the instructions.
- **Acceptance criteria:**
  - Without a level, no git history, pull request or transcript is read.
  - Level 3 without a transcripts folder is an error.

### FR-2: Token use (source R4)

- **Requirement:** Report words per document type and per instruction file, text repeated between a build's documents, and sections no later document cites; real token counts only at level 3.
- **Acceptance criteria:**
  - A paragraph copied from one spec into another is counted.
  - Below level 3 the output says the figures are words, not tokens.
  - At level 3, token totals from transcript usage records are summed once per message.

### FR-3: Checks and round-trips (source R5)

- **Requirement:** For each check and round-trip report runs, changes it caused and cost, plus skipped gates, overstated progress and overridden defaults.
- **Acceptance criteria:**
  - A review recorded with no findings counts as a run that changed nothing.
  - A check seen fewer than five times is marked as too few to judge.
  - An archived build with no test record is listed as a skipped gate.

### FR-4: Outside techniques (source R6)

- **Requirement:** The instructions direct a web search with generic queries, a source per claim, and the queries listed in the findings.
- **Acceptance criteria:**
  - A query containing a project name is refused when the findings file is written.
  - A technique finding without a source link is refused.

### FR-5: Trials on request (source R7, R8, R9, R10)

- **Requirement:** Compare current instructions with a leaner copy on eval scenarios, after confirming the number of agent runs; three runs per version by default; judge blind with a fresh context.
- **Acceptance criteria:**
  - A trial without the exact confirmed run count starts no agent.
  - Neither version's copy changes the Cicadas checkout.
  - The judge prompt names neither version, and both versions are checked with the current rubrics.
  - A required item covered less often by the leaner version is reported as lost.

### FR-6: Findings output (source R2, R11, R12, R13)

- **Requirement:** Write one dated file, report and ranked findings, to `.cicadas/inbox/` in the main Cicadas checkout, or locally with a carry-over message; mark likely duplicates.
- **Acceptance criteria:**
  - Each finding has a problem, evidence, proposed change and expected saving.
  - Project names, paths, email addresses, code blocks and runs of eight words copied from project text are refused.
  - Run from a linked worktree, the file lands in the main checkout and git does not list it.
  - A finding close to a punch list or inbox title is marked as a possible duplicate.

## Risks and Rollback

| Risk | Likelihood | Impact | Mitigation | Rollback |
|------|------------|--------|------------|----------|
| Private text reaches a public repo | Low | High | Refuse on copied text and names; inbox is git-ignored; promotion is by hand | Delete the inbox file |
| A trial passes a cut that hurts real builds | Med | Med | State the documents-only limit in every trial result | Revert the instruction change |
| Trial cost surprises | Med | Med | Confirmed run count | Stop the process |

## Observability and Testing Expectations

- **Observability:** Each command prints what it read, what it wrote and why it refused.
- **Tests:** Unit and filesystem tests; trials tested with the fake agent and judge, no model calls.
- **Manual verification:** One level 1 run on this repo.

## Open Questions

- None.
