---
summary: "Code and security review must each be done by their own agent, which starts without the builder's conversation whenever the harness can start one; otherwise self-review, recorded as such. The reviewer reads the original request and runs on a model at least as capable as the builder's. The review model is a user setting with an optional project override, asked at init and checked at kickoff, and applied by launching the reviewer with it. A CLI command runs either review on any Cicadas project. Findings are never committed, and those already committed are removed from tracking. Harness-neutral."
phase: "clarify"
when_to_load:
  - "When defining or checking the goals, scope and acceptance criteria for independent code and security review."
depends_on:
  - "requirements.md"
modules:
  - "src/cicadas/emergence/code-review.md"
  - "src/cicadas/SKILL.md"
  - "src/cicadas/implementation.md"
  - "src/cicadas/scripts/init.py"
  - "src/cicadas/scripts/kickoff.py"
  - "src/cicadas/scripts/utils.py"
  - "src/cicadas/scripts/review.py"
  - "src/cicadas/scripts/build_record.py"
  - "src/cicadas/scripts/report_view.py"
  - "src/cicadas/scripts/harness_registry.py"
  - "src/cicadas/scripts/open_pr.py"
  - "src/cicadas/scripts/headless_config.py"
  - "src/cicadas/headless/HEADLESS.md"
  - "src/cicadas/templates/tasks.md"
  - "src/cicadas/scripts/run_state.py"
  - "src/cicadas/companions/cicadas-pr-prep"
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
next_section: "Open Questions"
---

# Technical Brief: independent-review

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

In 16 builds, self-reviews stopped nothing. In the tracked records, every separate code and security review comes from one build (`tuning-skill`), so the evidence is narrow. The change is cheap to try.

Cicadas does not ask for a separate reviewer at these two points:

- `emergence/code-review.md` never says who does the review. It is read inline, so the builder normally reviews their own work.
- There are no instructions for security review at all. It exists as a task line, a `record review --kind security` value and a scan inside code review.
- `--by self|separate` records who reviewed, but nothing says which to prefer.
- `SKILL.md` says review output is not written to disk; `code-review.md` says to write `review.md`.
- Findings are committed, in a public repository here: `review.md`, `report.html`, spec review files and the findings text in `checks.jsonl`. They point a hostile reader at flaws.
- Nothing runs a review from the command line; `cicadas review` only reads a verdict.
- Code review reads the builder's plan (`tasks.md`, `tech-design.md`, `approach.md`), never the original request. If the plan misread the request, the code can pass.

The final check (`emergence/final-check.md`) already states most of the rule we want.

## Goals and Non-Goals

### Goals

- Code review and security review each get their own separate agent whenever one can be started.
- That agent knows what was asked for, not only what the builder planned.
- The Builder chooses the review model once, for all their projects; a stated rule covers the rest.
- When none can be started, the builder reviews, the run continues, and the record says `self`.
- The wording works in any harness.
- One command runs either review on any Cicadas project.
- Code, security and spec review findings stay on the machine that produced them, apart from the exceptions in FR-9.

### Non-Goals

- Spec review in interactive mode.
- Changing the final check or headless spec review, which already use separate reviewers.
- Blocking a merge because a review was a self-review, or a new `open-pr` warning about one.
- Rewriting git history. What was already pushed stays there.
- New runtime dependencies. Review records gain one field, the branch reviewed.
- Per-tool model settings or predefined reviewer agent files.
- Checking that a model name is real; Cicadas cannot know what a harness offers.
- Changing what a reviewer looks for, beyond giving security review a written home.

## Affected Modules

| Module / Path | Expected Change | Notes |
|---------------|-----------------|-------|
| `emergence/code-review.md` | Who reviews, initiative mode, security review, output | Single home for the rule |
| `SKILL.md`, `implementation.md`, `headless/HEADLESS.md`, `templates/tasks.md` | Point to it | `SKILL.md` must not grow |
| `scripts/build_record.py`, `open_pr.py`, `review.py`, `report_evidence.py`, `report_view.py` | Records carry the branch and drive the gate; findings in local files | |
| `scripts/run_state.py`, `headless_review.py` | Headless commits and approval work with ignored findings | |
| `scripts/utils.py`, `init.py`, `kickoff.py`, `headless_config.py`, `harness_registry.py` | Ignore rules, settings, the command | |
| `companions/cicadas-pr-prep` | Reads the same verdicts as `open-pr` | |
| `.cicadas/` in this repository | Untrack findings files | History unchanged |
| `README.md`, `release-notes.md`, `tests/` | Document and test | |

## Users and Operators Affected

| Operator / User | Impact |
|-----------------|--------|
| Building agent | Hands each review to its own agent, then fixes or answers the findings |
| Builder | Gets more real findings; each reviewed branch costs two more agent runs |
| No subagents and no supported tool | No change in flow; reviews are recorded as `self` |

## Success Criteria

- Every instruction that asks for code or security review leads to the same "who does it" rule.
- In a harness with subagents, a trial build records both reviews as `--by separate`.
- With no subagents and no supported tool, the same build finishes and records `--by self`.
- `SKILL.md` is no longer than before.
- After a build, `git ls-files` shows no findings text beyond the exceptions in FR-9.
- `cicadas review code` runs on a project with no initiative.

## Functional Requirements and Acceptance Criteria

### FR-1: Who reviews

- **Requirement:** Code review and security review are done by two agents, one each, both starting without the builder's conversation, when they can be started.
- **Acceptance criteria:**
  - A fresh agent is preferred; the builder reviews only when none can be started.
  - Neither reviewer does the other's review or is given its findings.
  - Both follow the same model rule and setting (FR-5).
  - The rule applies to feature, fix and tweak branches. A review of the initiative branch is optional; when one is done, the rule applies to it too.
  - No step names a tool that only one harness has.

### FR-2: What the reviewer is given

- **Requirement:** The reviewer gets the original request and the plan from files, and nothing about how the work went.
- **Acceptance criteria:**
  - The handover is the initiative name, the branch or diff range, and the instructions. `cicadas review` also puts the request documents and the diff in the prompt.
  - It reads the request first: `original/` (requirements, PRD or brief, UX) and the recorded amendments. Then the current tech design, approach and tasks. Then the diff.
  - A tweak or bug has no `original/`; its tweaklet or buglet is the request.
  - If an initiative has no `original/`, it uses the current documents and says so.
  - It may read any code in the repository, not only the diff.
  - On a feature branch it judges only what that partition covers. Unbuilt work is not a finding; the final check judges the whole.
  - It does not get the builder's conversation, handoff notes or account of the work.
  - It is told not to open earlier review files, `checks.jsonl` or `handoff.md`.
  - The reviewer does not edit code or specs.

### FR-3: Security review

- **Requirement:** Security review has written instructions under the same rule.
- **Acceptance criteria:**
  - It says what to review, what to report, and how to record it with `--kind security`.

### FR-4: Honest records

- **Requirement:** Each review is recorded with who really did it.
- **Acceptance criteria:**
  - `separate` is used only for an agent that started without the builder's conversation.
  - A review repeated after fixes follows the same rule.

### FR-5: Which model reviews

- **Requirement:** A rule picks the model, without naming any vendor's models.
- **Acceptance criteria:**
  - First choice: a model the Builder names for this run, then the project setting, then the user setting (FR-6).
  - If the named model cannot be started, the agent follows the rest of this rule and says so.
  - A setting of `auto` means: follow the rest of this rule.
  - Otherwise: a different model that is at least as capable as the builder's.
  - Otherwise, or when the agent cannot tell how capable another model is: the builder's own model.
  - A weaker or cheaper model is used only if the Builder names it. An agent always tells `cicadas review` the builder's model. A person running it by hand with `auto` gets the tool's default, which the command prints.
  - With `auto`, if the tool rejects the builder's model name (a different vendor's, say), the command uses the tool's default and says so.
  - The record gives both models (`--model`, `--builder-model`).

### FR-6: Setting the review model

- **Requirement:** `review_model` (a model name or `auto`) lives in the user file `~/.cicadas/config.json`. A project may override it in `.cicadas/config.json`.
- **Acceptance criteria:**
  - A project value wins over the user value. `init` never writes the project value.
  - At init, if neither is set, the agent asks the Builder, offering `auto` as the default, and saves the answer to the user file with `init --review-model`.
  - Running that changes only this key, including in an initialized project.
  - At every kickoff, including tweaks and bugs, if neither is set the agent asks and saves before kicking off.
  - The `kickoff` script also warns when neither is set, and goes ahead.
  - A headless run never asks; with neither set it uses `auto`.
  - `review_tool` (optional, same files and order, set by `init --review-tool`) picks the tool when more than one supported tool is installed.

### FR-7: Launching the reviewer

- **Requirement:** The builder starts a second agent on the chosen model; it never tries to change its own.
- **Acceptance criteria:**
  - The instructions say to start a separate agent. They do not leave it to be read as optional or as needing a further request from the Builder.
  - The default is `cicadas review` (FR-8). The built-in subagent is the fallback when the command cannot run.
  - If neither can run the named model, the agent follows `auto` and says so.
  - If the harness cannot choose a subagent's model, the reviewer runs on what it is given.
  - `--model` records the model the reviewer actually ran on, as far as the agent can tell.

### FR-8: Review from the command line

- **Requirement:** `cicadas review code` and `cicadas review security` run one review on any Cicadas project.
- **Acceptance criteria:**
  - It starts a fresh reviewer through a supported tool's command line, on the chosen model, unable to change files.
  - It saves the report locally. With an initiative, it records the verdict; without one, it records nothing.
  - With no initiative, it reviews the branch against the default branch and says there was no request to check against.
  - When no supported tool is available, it says so and exits without recording.
  - Plain `cicadas review` still checks the verdict.

### FR-9: Findings are never committed

- **Requirement:** Review findings text stays out of git.
- **Acceptance criteria:**
  - Review reports, `report.html`, spec review, escalation reports and archived feedback are ignored in every Cicadas project, including linked worktrees.
  - Headless commits do not force them in.
  - `checks.jsonl` holds no code or security findings text.
  - Findings are kept per branch and kind, so one branch never shows another's.
  - Exceptions: final check results and `consistency-findings.md` stay committed; feedback a headless run is still revising against may be committed.
  - A headless run can still be approved from another clone.

### FR-10: Clean up committed findings

- **Requirement:** This repository stops tracking the findings it has already committed.
- **Acceptance criteria:**
  - No file named in FR-9 is tracked, and no tracked code or security record holds findings text.
  - Git history is not rewritten.

### FR-11: A block stops the PR

- **Requirement:** `open-pr` refuses on a code or security `block`.
- **Acceptance criteria:**
  - A `feat/` PR checks its own branch. An initiative, fix or tweak PR checks every branch of the build.
  - The committed records decide. `review.md` counts only for code review, in a build with no code review record.
  - A later review of the same kind and branch, or of the initiative branch, that does not say `block` lifts it. A `skip` record does not.
  - A missing review does not block.
  - `cicadas-pr-prep` reports the same `block`s. It keeps its own handling of missing or outdated reviews.

### Delivery order

The reviewer rules, using subagents, and the gate ship first. Findings handling, the cleanup and the command follow.

## Risks and Rollback

| Risk | Likelihood | Impact | Mitigation | Rollback |
|------|------------|--------|------------|----------|
| The reviewer reads earlier findings with its file tools; only an instruction stops it | Med | Low | Say so in the handover | Revert |
| Findings are lost with a removed worktree or another clone | High | Low | The verdict is committed; run the review again | Remove the ignore rules |
| A reviewed repository's own settings or hooks act on the reviewer | Med | Med | Start it without project settings, read-only | Use the subagent |
| Extra token cost per review | High | Med | Reviewer starts fresh and opens only what it needs | Revert the instruction text |
| One user setting fits only one of the Builder's tools | Med | Low | Fall back to the rule and say so | Set `auto` |
| The harness rejects the name (a full ID where only a short name is allowed) | Med | Low | Ask for a name the tool accepts; fall back and say so | Set `auto` |
| The recorded model is the agent's own report, and capability is its own judgment | Med | Med | Name a model to control it | Set a named model |
| Agent records `separate` for its own review | Low | Med | Define the word where it is used | Revert |
| Fresh reviewer lacks context and raises false findings | Med | Low | Existing rule: every finding cites a file and line | Revert |
| The evidence is thin (2 of 12, 1 of 8) and one author built and judged most builds | Med | Low | Re-run `cicadas-tuner` after more builds | Revert |

## Observability and Testing Expectations

- **Observability:** The build report and `cicadas-pr-prep` already show self-reviews. The cleanup removes review text `cicadas-tuner` reads, so a tuner baseline is saved outside the repository first. The tuner is not updated in this build; its review word counts will read zero for cleaned builds.
- **Tests:** Text checks in `tests/` that the rule exists and the other documents point to it; script tests for the `init` flag, project-over-user order and the `kickoff` warning, using `CICADAS_GLOBAL_CONFIG` so no test touches the real user file; `review code` and `review security` against a stand-in tool; a test that findings are ignored by git.
- **Manual verification:** One trial review by a separate agent on a named model. These are instructions, so tests cannot show that agents follow them.

## Open Questions

None.

Decided: a security `block` stops `open-pr`; two reviewers, one per topic; no interactive spec review; no new `open-pr` warning about self-review.

<!-- amendments:start -->
## Amendments

<a id="a1"></a>
### A1
- Changes: Which passes are recorded and which blocks lift
- Date and stage: 2026-12-27, on initiative/independent-review at 51e6a6e
- Now: FR-8: `cicadas review` records a `block` from any range, but a pass only when it saw the whole branch and everything a standing block covered; otherwise it saves the report and says so. FR-11: the same holds for `record review`; a pass on the initiative branch lifts another branch's block only if it holds the blocked commit; a block saved with no branch counts on each partition PR.
- Why: Reviews showed that a narrowed, merged or hand-recorded pass could lift a block without seeing the flawed code (design amendments A1, A3, A6, A7). This tightens what FR-8 and FR-11 asked.
- By: builder agent (claude-sonnet-5-6)
- Approved by: same agent that built it (claude-sonnet-5-6)
- Effect: adds
- Replaces: none
<!-- amendments:end -->
