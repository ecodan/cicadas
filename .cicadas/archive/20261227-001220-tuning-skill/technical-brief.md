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

<!-- amended: A7 -->
- A run on a project produces counts and a findings file in the inbox, and leaves the project unchanged.
- A findings file containing a project name, path or copied project text is refused.
<!-- /amended: A7 -->
> Amended: see [A7](#a7)

- A trial cannot start without the confirmed number of agent runs.

## Functional Requirements and Acceptance Criteria

### FR-1: Starting a run (source R1, R3)

- **Requirement:** A maintainer names one or more projects and a record level; the default is level 1. Any harness can follow the runbook.
- **Acceptance criteria:**
  - Without a level, no project git history, pull request or transcript is read.
  - Level 3 without a transcripts folder is an error, and only transcript files that mention a named project are read.

### FR-2: Token use (source R4)

- **Requirement:** Words per document type and per instruction file, text repeated between a build's documents, sections no later document cites; real tokens only at level 3.
- **Acceptance criteria:**
  - A paragraph copied from one spec into another is counted.
  - Below level 3 the figures are labelled words.
  - Level 3 token totals are summed once per message; with no usage records it says "not found", never zero.

### FR-3: Checks and round-trips (source R5)

<!-- amended: A1 -->
- **Requirement:** For each check and round-trip: runs, changes caused and cost (retries and words below level 3, tokens at 3); skipped gates, overstated progress, overridden defaults.
<!-- /amended: A1 -->
> Amended: see [A1](#a1)

<!-- amended: A8 -->
- **Acceptance criteria:**
  - A review with no findings is a run that changed nothing.
  - Under five occurrences is marked too few to judge.
  - An archived build with no test record is a skipped gate; all tasks ticked with a failed or missing test record is overstated progress; a lifecycle or review policy differing from the shipped default is an override.
<!-- /amended: A8 -->
> Amended: see [A8](#a8)

### FR-4: Outside techniques (source R6)

- **Requirement:** Web search with generic queries, a source per claim, queries listed.
<!-- amended: A6 -->
- **Acceptance criteria:**
  - `check-query` refuses a query containing a project or build name, and the runbook requires it before each search.
  - A technique finding without a source link is refused.
<!-- /amended: A6 -->
> Amended: see [A6](#a6)

### FR-5: Trials on request (source R7, R8, R9, R10)

<!-- amended: A3 -->
- **Requirement:** Compare the current drafting instructions with a leaner copy on eval scenarios, after confirming the run count; three runs per version by default; judged blind with fresh context, a different judge model recommended.
<!-- /amended: A3 -->
> Amended: see [A3](#a3)

- **Acceptance criteria:**
  - `plan` states drafting runs and judge calls; a wrong or missing confirmed count starts no agent.
  - An identical copy, a changed file no chosen scenario reads, or a changed file outside `src/cicadas/` is refused.
  - `prepare` snapshots both versions; neither changes the checkout.
  - The judge is given required items and documents, never a version name.
  - Both versions are checked with the checkout's current rubrics.
  - Per version the result shows minimum, median and maximum of words, items covered, failed checks and contradictions.
  - "Same results" requires no item covered less often, no more median contradictions and no more failed checks. A failed or blocked run in the current version makes that scenario inconclusive; in the lean version it covers nothing.

### FR-6: Findings output (source R2, R11, R12, R13)

<!-- amended: A4 -->
- **Requirement:** One dated file, report then findings in ranked order, to `.cicadas/inbox/` in the main Cicadas checkout, else beside the drafts with a carry-over message.
<!-- /amended: A4 -->
> Amended: see [A4](#a4)

<!-- amended: A2, A5 -->
- **Acceptance criteria:**
  - Each finding has a title, problem, evidence, change and saving.
  - `check-query` also refuses git identity, remote names, paths and emails.
  - A record that cannot be re-read refuses the whole file.
  - Refused (a build or branch name is exempt only when it is itself a Cicadas command or document name): project folder, build and branch names, git identity and remote names, paths, email addresses, inline code or fences, identifiers unknown to Cicadas, and eight consecutive words copied from project records, history or transcripts.
  - A missing project or transcripts folder refuses the whole file.
  - Facts, trial output and drafts inside any git work tree are refused.
  - From a linked worktree the file lands in the main checkout and git does not list it.
  - A title sharing half its significant words with a punch list or inbox title is marked a possible duplicate.
  - No command writes inside a reviewed project.
<!-- /amended: A2, A5 -->
> Amended: see [A2](#a2), [A5](#a5)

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

<!-- amendments:start -->
## Amendments

<a id="a1"></a>
### A1
- Changes: No per-check token cost
- Date and stage: 2026-12-26, on initiative/tuning-skill at 9b88dd0
- Now: - **Requirement:** For each check and round-trip: runs, changes caused and cost (retries and words; tokens only as totals at level 3); skipped gates, overstated progress, overridden defaults.
- Why: Records do not say which tokens belong to which check, so a per-check figure cannot be had.
- By: builder agent (claude-sonnet-5-6)
- Approved by: same agent that built it (claude-sonnet-5-6)
- Effect: loosens
- Replaces: none

<a id="a2"></a>
### A2
- Changes: Refuse private words
- Date and stage: 2026-12-26, on initiative/tuning-skill at 9b88dd0
- Now: - Refused (a build or branch name is exempt only when it is itself a Cicadas command or document name): project folder, build and branch names, git identity and remote names, paths, email addresses, inline code or fences, identifiers unknown to Cicadas, and eight consecutive words copied from project records, history or transcripts. Also refused: ticket numbers, and any word found in another project's material that Cicadas never uses, unless the maintainer approves that word.
- Why: The final check filed shortened and respaced private names past whole-string matching.
- By: builder agent (claude-sonnet-5-6)
- Approved by: same agent that built it (claude-sonnet-5-6)
- Effect: tightens
- Replaces: none

<a id="a3"></a>
### A3
- Changes: At least two runs
- Date and stage: 2026-12-26, on initiative/tuning-skill at 9b88dd0
- Now: - **Requirement:** Compare the current drafting instructions with a leaner copy on eval scenarios, after confirming the run count; three runs per version by default and never fewer than two; judged blind with fresh context, a different judge model recommended.
- Why: One run of each version is not a repeated comparison (R9).
- By: builder agent (claude-sonnet-5-6)
- Approved by: same agent that built it (claude-sonnet-5-6)
- Effect: tightens
- Replaces: none

<a id="a4"></a>
### A4
- Changes: Throwaway report
- Date and stage: 2026-12-26, on initiative/tuning-skill at e793799
- Now: - **Requirement:** A short report, findings most important first, in a new folder under the system temp directory, written in general terms without project names, jargon, paths or code (by instruction, not enforced).
- Why: The maintainer asked for it: reports are throwaway and never go into the repo, so a privacy filter has no job.
- By: builder agent (claude-sonnet-5-6)
- Approved by: human
- Effect: replaces
- Replaces: none

<a id="a5"></a>
### A5
- Changes: No privacy filter
- Date and stage: 2026-12-26, on initiative/tuning-skill at e793799
- Now:
  - **Acceptance criteria:**
    - Each finding states the problem, evidence, change and saving.
    - `collect` and `trial prepare` create their folder under the system temp directory and print it.
    - No command writes inside a reviewed project.
    - The runbook asks for general, brief findings and for punch list duplicates to be noted.
- Why: The maintainer asked for it: reports are throwaway and never go into the repo, so a privacy filter has no job.
- By: builder agent (claude-sonnet-5-6)
- Approved by: human
- Effect: removes
- Replaces: A2

<a id="a6"></a>
### A6
- Changes: Queries and sources by instruction
- Date and stage: 2026-12-26, on initiative/tuning-skill at e793799
- Now:
    - The runbook asks for queries without project names or details.
    - The runbook asks for a source link for each technique.
- Why: The maintainer asked for it: reports are throwaway and never go into the repo, so a privacy filter has no job.
- By: builder agent (claude-sonnet-5-6)
- Approved by: human
- Effect: loosens
- Replaces: none

<a id="a7"></a>
### A7
- Changes: Success without filing
- Date and stage: 2026-12-26, on initiative/tuning-skill at e793799
- Now: - A run on a project produces counts and a throwaway report, and leaves the project unchanged.
- Why: The maintainer asked for it: reports are throwaway and never go into the repo, so a privacy filter has no job.
- By: builder agent (claude-sonnet-5-6)
- Approved by: human
- Effect: removes
- Replaces: none

<a id="a8"></a>
### A8
- Changes: Stopped work versus remarks
- Date and stage: 2026-12-27, on initiative/tuning-skill at e92d979
- Now: - Each check reports runs, how many stopped the work and how many only drew a remark; amendments are counted separately, not as a check.
- Why: The first real run showed that counting any remark as a change overstated what checks achieve; the maintainer asked for the fix.
- By: builder agent (claude-sonnet-5-6)
- Approved by: human
- Effect: replaces
- Replaces: none

<a id="a9"></a>
### A9
- Changes: Date range
- Date and stage: 2026-12-27, on initiative/tuning-skill at e92d979
- Now: collect takes --since YYYY-MM-DD and leaves out older builds, commits, pull requests and token records. Undated folders count as current work.
- Why: The first real run had to cut out a week by hand; the maintainer asked for the fix.
- By: builder agent (claude-sonnet-5-6)
- Approved by: human
- Effect: adds
- Replaces: none
<!-- amendments:end -->
