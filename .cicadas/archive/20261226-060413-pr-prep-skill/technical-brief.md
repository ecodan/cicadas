---
summary: "Ship a companion Agent Skill, cicadas-pr-prep, that an agent runs before open-pr. Its bundled script checks branch hygiene, runs the repository's own gates with real results and branch-or-base attribution, measures changed-line coverage, reads Cicadas state, and computes READY, READY WITH NOTES or NOT READY. install-skill gains a general companion mechanism so main and companion skills install, update, report and uninstall as one set."
phase: "clarify"
when_to_load:
  - "When defining or reviewing scope, acceptance criteria, risks and tests for the PR prep skill or the companion mechanism."
  - "When later documents need the approved problem statement."
depends_on: []
modules:
  - "src/cicadas/companions/cicadas-pr-prep"
  - "src/cicadas/scripts/install_skill.py"
  - "install.sh"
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

# Technical Brief: PR Prep Skill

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

`open-pr` checks one thing: whether `review.md` says BLOCK. Nothing checks that the branch holds only its own commits, that tests ran, that the review covers the current code, or that the acceptance criteria are met. In a real run, commits from other work reached feature branches and were cleaned up by hand.

`install-skill` also handles exactly one skill (`SKILL_FOLDER = "cicadas"`), so there is no way to ship a second one.

## Goals and Non-Goals

### Goals

- One advisory step before `open-pr` that ends in READY, READY WITH NOTES or NOT READY.
- Every reported result was observed; anything else says NOT RUN or not verified.
- A PR title and description ready for `open-pr`.
- A companion mechanism that takes a further skill by adding a folder and one name.

### Non-Goals

- Opening or merging the PR, or making `open-pr` require this skill.
- Performing the code review or QA, or defining the QA phase.
- Video walkthroughs, page publishing, or integrations with a particular code host.
- Designing the tuner skill.
- Changing PR boundaries or `lifecycle.json`.

## Affected Modules

| Module / Path | Expected Change | Notes |
|---------------|-----------------|-------|
| `src/cicadas/companions/cicadas-pr-prep/` | Add | `SKILL.md` and one self-contained script |
| `src/cicadas/scripts/install_skill.py` | Modify | Handles a set of skills per folder |
| `install.sh` | Modify | Links companions beside the main skill |
| `src/cicadas/SKILL.md`, `implementation.md` | Modify | Short pointers before the PR steps |
| `tests/` | Add / modify | Script, installer and packaging tests |
| `README.md`, `CLAUDE.md`, `agents.md`, `docs/`, `src/cicadas/README.md`, `release-notes.md` | Document | |

`harness_registry.py`, `validate_skill.py`, `skill_publish.py`, `scan_repo.py`, `open_pr.py` and `pyproject.toml` need no change.

## Users and Operators Affected

| Operator / User | Impact |
|-----------------|--------|
| Agent finishing a branch | Runs the skill, fixes or reports findings, then opens the PR |
| Builder | Reads one verdict; approves any history cleanup |
| Reviewer | Gets a description that names risks and shows real evidence |
| People with only the main skill | Get the companion on their next `install-skill` run; `--doctor` reports it as missing |

## Success Criteria

- `install-skill` places both skills and `--uninstall` removes both, in every harness folder it supports.
- The script finds foreign commits, base conflicts, stale or missing reviews and uncovered changed lines in real git repositories.
- A dry run on a real branch of this repository produces a verdict and a description.
- The full test suite passes.

## Functional Requirements and Acceptance Criteria

### FR-1: Companion skill mechanism

- **Requirement:** `install-skill` treats the main skill and all shipped companions as one set. Further companions need no new installer logic.
- **Acceptance criteria:**
  - Install creates `cicadas/` and `cicadas-pr-prep/` side by side; each passes `validate-skill`.
  - With only the main skill installed, a run with or without `--update` adds the companion.
  - `--update` refreshes both; `--uninstall` removes both and leaves folders Cicadas did not create.
  - `--doctor` reports a companion as `missing` when the main skill beside it is a Cicadas install, with the command that fixes it.
  - `--detect` output is unchanged.
  - A test with an invented second companion passes with no change to installer functions.
  - The wheel contains the companion, and `install.sh` links it for each agent it links the main skill for, on install and on `--update`.

### FR-2: Branch hygiene

- **Requirement:** A script reports foreign commits, conflicts with the base, uncommitted files and leftover conflict markers. The skill proposes a cleanup and never rewrites history without explicit approval.
- **Acceptance criteria:**
  - A commit touching another initiative's `.cicadas` folder is a blocker, with its SHA and paths. On a branch with no initiative it is a note.
  - A `headless(...)` commit is reported, and so is a commit whose patch is already in the base.
  - A conflict with the base is a blocker naming the files; the working tree and branch are unchanged by the check.
  - Uncommitted files and added conflict markers are blockers.
  - `SKILL.md` requires explicit human approval and a backup branch before any rewrite; the script has no command that rewrites history.

### FR-3: Gates from the repository

- **Requirement:** The agent takes gates from CI configuration, project files and agent instructions. The script runs each one and records the command, source, exit code and output. A failure is attributed to the branch or the base.
- **Acceptance criteria:**
  - A gate that fails here and passes at the merge base is `introduced` and blocks.
  - A gate that fails in both is `fails-at-base` and blocks until the agent records why it is pre-existing.
  - If the base run could not be set up, attribution is `unknown` and blocks.
  - A gate not run, or run on an older commit or a dirty tree, is reported as NOT RUN. A gate that timed out blocks.
  - The base run uses a temporary worktree that is always removed.

### FR-4: Changed-line coverage

- **Requirement:** Given a coverage report, compute coverage of the executable lines the branch added or changed, and list the uncovered ones.
- **Acceptance criteria:**
  - LCOV and Cobertura inputs for the same code give the same covered count and uncovered lines.
  - Changed files absent from the report are listed as not measured, never counted as covered.
  - A report older than the latest commit, or matching no changed file, is NOT RUN with a reason.

### FR-5: Cicadas checks

- **Requirement:** Check tasks, Reflect, each acceptance criterion, the `review.md` verdict and its freshness, docs and release notes. Consume review and QA results; report a missing one as a finding.
- **Acceptance criteria:**
  - Unfinished tasks in scope are listed; `Open PR` tasks are ignored.
  - A review is stale when a commit after it changes anything outside `.cicadas/`; archiving the review does not change its age. A review inherited from the base is stale.
  - A review whose heading names another branch is a note.
  - Every acceptance criterion needs its own recorded result with evidence. An unrecorded one blocks.
  - Reflect and docs need a recorded result; an unrecorded one blocks.
  - A missing QA result appears as a note.

### FR-6: Verdict, title and description

- **Requirement:** The script computes the verdict from the evidence. The skill writes a title and description covering user impact, what was built, out of scope, the two or three riskiest places and what breaks if they are wrong, how to try it, and the evidence. The repository's own template or convention wins.
- **Acceptance criteria:**
  - Any blocker gives NOT READY; notes only give READY WITH NOTES; otherwise READY.
  - The verdict re-checks the branch, so a commit made after the evidence makes that evidence not count.
  - The run prints an `open-pr --title ... --body-file ...` command whose body file resolves from the project root.
  - `SKILL.md` lists where to look for a PR template and says it takes precedence.

### FR-7: Reviewer page

- **Requirement:** Optionally build one self-contained HTML page from the collected evidence only.
- **Acceptance criteria:**
  - The page has no external reference and all collected text is escaped.
  - Missing evidence appears as NOT RUN or not verified.
  - The command refuses, with a reason, when there is no current verdict, no description, or the change is trivial.

### FR-8: Branch types

- **Requirement:** Works for `feat/`, `initiative/`, `fix/`, `tweak/` and branches with no Cicadas initiative.
- **Acceptance criteria:**
  - The default base is `initiative/{name}` for a registered `feat/` branch and the default branch otherwise; `--base` overrides it.
  - Specs are found in `active/`, and in `archive/` once archived.
  - Without an initiative, the output says there was no spec to check against, and the verdict is still produced.

### FR-9: Pointers in the instructions

- **Requirement:** The Cicadas instructions point to the skill before each step that opens a PR, as advice.
- **Acceptance criteria:**
  - Each `open-pr` step in `SKILL.md` and `implementation.md` is preceded by the pointer.
  - The pointer says what to do when the harness does not list the skill.
  - `open_pr.py` has no reference to the skill.

## Risks and Rollback

| Risk | Likelihood | Impact | Mitigation | Rollback |
|------|------------|--------|------------|----------|
| A gate fails at the base only because the temporary worktree lacks dependencies, hiding a real regression | Med | High | `--setup` command; `fails-at-base` blocks until the agent compares both outputs | Record the gate as failed |
| A legitimate commit is flagged foreign | Med | Low | Only a commit in another initiative's folder blocks; nothing is rewritten without approval | Builder overrides; the skill is advisory |
| `install-skill` returns more rows than before | Low | Low | Main row first and unchanged; new `skill` key on every row | Revert the installer partition |
| A user already has a `cicadas-pr-prep` folder | Low | Med | Skipped; plain `--force` does not touch it, only `--force cicadas-pr-prep` does | None; a folder replaced on request is not kept |

## Observability and Testing Expectations

- **Observability:** Plain `[OK]`, `[WARN]`, `[BLOCK]` lines and `--json`; evidence kept in `.pr-prep/`. No new Cicadas events.
- **Tests:** Real git repositories and temporary home folders, no mocks for git or files. Installer, `install.sh`, wheel and script tests.
- **Manual verification:** One dry run on a real branch; a person reads the resulting description.

## Open Questions

- None blocking. Assumptions are in `decisions.md`. When the QA phase is defined, a missing QA result may become a blocker.
