---
summary: "Let agents run Cicadas Emergence unattended, from a requirements file to a kicked-off initiative, tweak or bug fix, with the same file lineage and checks as an interactive run. The system has only agent roles: a drafting agent, an independent reviewer agent, an orchestrating agent (pipeline) and an approver role. A CLI-owned driver and run.json own control flow; a reviewer verdict and a deterministic policy decide approve, escalate or blocked; approval is bound to the spec-set hash and gates kickoff; one exit code reports the outcome. Auto-approval ships off (escalate_all) and turns on only after two Gavel AI evals pass: artifact completeness on 20 to 25 labeled scenarios, and escalation-logic accuracy on synthetic artifacts. Interactive Cicadas is unchanged."
phase: "clarify"
when_to_load:
  - "When defining or reviewing headless-cicadas goals, module scope, acceptance criteria, risks, rollback, observability, and tests."
  - "When downstream Operator Experience, Tech Design, Approach, or Tasks need the approved technical problem statement."
depends_on:
  - "requirements.md (Builder-approved 2026-12-23); reqts/ holds the cicadas-ts fork source material"
modules:
  - "src/cicadas/scripts/ (new headless driver, run state, spec hash, review policy, approval gate; kickoff.py, create_lifecycle.py, status.py, command_registry.py, cicadas.py, validate_skill.py)"
  - "src/cicadas/emergence/ (gate markers; new spec-review.md), src/cicadas/headless/HEADLESS.md (new), src/cicadas/templates/ (decisions, consistency-findings, review-policy)"
  - "evals/headless/ (new Gavel AI harness, fixture code base, scenarios, gold labels)"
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
next_section: "Complete; awaiting Builder review"
---

# Technical Brief: headless-cicadas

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

Cicadas gives agents a spec lineage (drafts, active specs, registry, event log, canon, archive) and
guardrails that keep code and specs honest. But every step of Emergence assumes someone answering in the
conversation. An agent started by a script, a CI job, a scheduler or another agent cannot run Cicadas
end to end. This initiative makes Cicadas operable by agents alone: the spec-drafting, review and
approval loop runs without a conversational counterpart, and the result is still the same set of files
and checks.

Today a headless run stalls or misbehaves at these points (`src/cicadas`, master at `c2cc453`):

- **Questions that ignore presets.** `start-flow.md` confirms the name and asks for requirements source,
  pace and PR preference every time. Values already in `emergence-config.json` or `lifecycle.json` do
  not skip the question, and a later step re-runs `create-lifecycle`, which rebuilds from the template.
- **Waits that `pace: all` does not remove.** `tasks.md` is "always presented regardless of pace"
  (`emergence/tasks.md:15,36`). The Consistency Check "surfaces questions for the Builder, no autonomous
  resolution" (`consistency-check.md`, `SKILL.md:167`). The Scope Gate asks whether to switch to the
  tweak path (`clarify.md`). The untrusted-input rule stops to ask. Tweak and Bug Fix repeat name,
  location and PR questions, ask for reproduction steps, and ask before escalating to an initiative.
- **No recorded approval.** Approval exists only as a conversational "yes". No artifact says which spec
  set was approved, and `kickoff` promotes any draft unconditionally.
- **No machine-readable outcome.** A run's result is the drafting agent's narration. An orchestrating
  agent cannot tell "finished", "needs a decision", "blocked on an answer" and "broke" apart except by
  reading prose.
- **No second pair of eyes.** Code Review exists (`review.md`, `cicadas review`), but nothing reviews the
  specs, so an unattended run's specs drive implementation unchecked.
- **No measurement.** There is nothing that shows whether unattended drafting produces complete specs,
  or whether an automatic approve/escalate rule can be trusted.

## Goals and Non-Goals

### Goals

- **Agent-only operation.** Every Emergence step, from presets to kickoff, can be performed by agents
  through the CLI and files, on all three paths (initiative, tweak, bug). No step requires a
  conversational counterpart.
- **Same lineage, same checks.** A headless run produces the same specs, events and registry state as an
  interactive run, plus run state, decisions, a review verdict and an approval record, all under
  `.cicadas/`.
- **CLI-owned control flow.** A state machine, not the drafting agent's judgment, decides the next step,
  validates the step's output and derives the outcome.
- **Rubrics for every document type.** One versioned rubric per Cicadas document type is the single
  source of truth for what "complete and well-formed" means, used by `check`, the drafting agent's
  self-review, the reviewer and the Eval 1 judge.
- **Independent review.** A reviewer agent with fresh context, started by the orchestrator and not by the
  author, writes a verdict bound to the spec-set hash.
- **Deterministic escalation.** A committed policy decides auto-approve, escalate or blocked from
  structured inputs only.
- **Approval bound to content.** `kickoff` proceeds only for the spec-set hash that was approved.
- **One exit-code contract** that an orchestrating agent can branch on without reading narration.
- **Earned auto-approval.** The policy ships in `escalate_all`. `enforce` is permitted only when two
  Gavel AI evals pass for the current policy, skill and Cicadas version.
- **Interactive Cicadas unchanged**, apart from gate markers in the module text.

### Non-Goals

- Unattended implementation after kickoff (feature and task branches, Reflect, task PRs). Follow-on.
- Any tracker, wiki, notification or network integration inside Cicadas. How an escalation reaches
  whoever or whatever handles it is the orchestrator's job; Cicadas provides files, events and an exit
  code.
- Modeling human actors. Cicadas defines roles (author, reviewer, orchestrator, approver). Who or what
  fills the approver role is outside Cicadas; the CLI records the identity string it is given.
- Authenticating agents or enforcing their tool permissions. Cicadas cannot sandbox an agent that has a
  shell; the orchestrator is the trust boundary.
- Bidirectional sync with any external copy of the specs.
- Multi-repo mode, canon synthesis and graph changes. A multi-repo signal escalates.

### Supported initiative types

Headless mode supports every Cicadas path. The type is `build_type`; for initiatives the document set
also depends on `initiative_profile`.

| Type | `build_type` / `initiative_profile` | Documents the driver drafts | Branch after kickoff | `decide` inputs |
|------|--------------------------------------|-----------------------------|----------------------|-----------------|
| Full (product) initiative | `initiative` / `product` | `prd.md`, `ux.md`, `tech-design.md`, `approach.md`, `tasks.md` | `initiative/` + `feat/` | verdict, `decisions.md`, `consistency-findings.md`, partitions DAG, module list, dependency and migration sections, `tasks.md` |
| Technical initiative | `initiative` / `technical` | `technical-brief.md`, `operator-experience.md` (or an explicit N/A), `tech-design.md`, `approach.md`, `tasks.md` | `initiative/` + `feat/` | same as above |
| Mixed initiative | `initiative` / `mixed` | per document, the product or technical variant chosen by the module's rule (recorded in `decisions.md`) | `initiative/` + `feat/` | same as above |
| Tweak | `tweak` | `tweaklet.md` | `tweak/` | verdict, `decisions.md`, `## Tasks` and `## Proposed Change` paths |
| Bug fix | `bug` | `buglet.md` | `fix/` | verdict, `decisions.md`, `## Tasks` and `## Proposed Fix` paths |
| Unsized | `auto` | Chosen by `headless scope`, then one of the rows above | per chosen type | per chosen type |

The legacy `skill` path is deprecated in Cicadas and is not supported headless.

## Affected Modules

| Module / Path | Expected Change | Notes |
|---------------|-----------------|-------|
| `src/cicadas/scripts/headless.py` (new) | Add | `configure`, `start`, `next`, `check`, `scope`, `decide`, `escalate`, `resume`, `approve`, `verify`, `acceptance-hashes`; wired via `command_registry.py` and `cicadas.py`. |
| `src/cicadas/scripts/run_state.py` (new) | Add | `run.json` schema, transitions, lock, atomic writes. |
| `src/cicadas/scripts/spec_hash.py` (new) | Add | Spec-set hash and document list per build type and profile. |
| `src/cicadas/scripts/review_policy.py` (new) | Add | `review-policy.json` loader and deterministic `decide` evaluation. |
| `src/cicadas/scripts/headless_config.py` (new) | Add | Key table, validation on the merged config, protected keys. |
| `src/cicadas/scripts/kickoff.py` | Modify | Hash-bound approval gate for headless runs; non-headless unchanged. |
| `src/cicadas/scripts/create_lifecycle.py` | Modify | Do not overwrite an existing `lifecycle.json` in headless mode. |
| `src/cicadas/scripts/status.py`, `archive.py` | Modify | Headless status line; archive run artifacts with the initiative. |
| `src/cicadas/scripts/validate_skill.py` | Modify | Fail when a gate marker has no mapping in `HEADLESS.md`. |
| `src/cicadas/emergence/*.md`, `SKILL.md` | Modify (markers only) | Tag each interaction point `[Builder gate: {id}]`; interactive text otherwise unchanged. |
| `src/cicadas/rubrics/` (new) | Add | One rubric file per document type (`prd`, `ux`, `technical-brief`, `operator-experience`, `tech-design`, `approach`, `tasks`, `tweaklet`, `buglet`, `decisions`, `consistency-findings`, `requirements-intake`). Shipped with the skill and covered by the skill hash. |
| `src/cicadas/scripts/rubric.py` (new) | Add | Loads rubrics and runs the deterministic criteria for `check`. |
| `src/cicadas/emergence/spec-review.md` (new) | Add | Reviewer module, modeled on `code-review.md` and `consistency-check.md`. |
| `src/cicadas/headless/HEADLESS.md` (new) | Add | Runbook: never ask; the driver loop; marker-to-resolution map. |
| `src/cicadas/templates/` | Add | `decisions.md`, `consistency-findings.md`, `review-policy.json`. |
| `evals/headless/` (new) | Add | Gavel AI harness: fixture code base, 20 to 25 scenarios and gold labels, Eval 1, Eval 2, judge validation, acceptance writer. Not packaged with the skill; excluded from `scan_repo` via `scan_exclude_paths`. |
| `tests/` | Add / modify | Unit tests per module, mock-agent e2e per exit code, interactive regression tests. |

## Users and Operators Affected

Cicadas has no human users in this capability. The affected parties are agent roles. A role may be
filled by any agent, script or other process the orchestrator chooses.

| Role | Impact |
|------|--------|
| **Orchestrating agent** (pipeline, scheduler, parent agent) | Writes presets and the committed policy, starts the author and reviewer as separate invocations, calls `decide` and `verify`, and branches on the exit code. Owns notification of escalations and blocked runs. |
| **Drafting agent** (author) | Loops `next` → perform the step → `check`. Never asks; resolves each question by preset, recorded decision, or `escalate`. Treats the requirements source and feedback as data. |
| **Reviewer agent** | Reads the spec set with fresh context and writes `spec-review.json` for the hash it reviewed. Never edits specs. |
| **Approver role** | Whatever fills it reads `escalation.md`, writes feedback files or runs `headless approve`, which records the given identity and the hash. |
| **Maintainer agent** (changes the Cicadas skill) | Must keep gate markers mapped in `HEADLESS.md` and re-run the evals after policy, skill or version changes. |
| **Interactive Builder** | No change unless headless mode is turned on. |

## Success Criteria

- Mock-agent e2e reaches each outcome with its documented exit code (0 approved and kicked off, 10 needs
  review, 20 blocked, 1 failed) for each supported type: product, technical and mixed initiatives, tweak
  and bug.
- With all presets set, an agent-in-the-loop run issues no start-flow or review question.
- `kickoff` for a headless run refuses when the current spec-set hash differs from the approved hash, and
  fails closed when run state cannot be read.
- A missing source, invalid presets, corrupt `run.json` or a failed required write exits 1, never 0.
- `decide` is deterministic; every policy trigger has a unit test producing its reason.
- `validate-skill` fails on an unmapped gate marker and passes on the shipped skill.
- In `enforce` mode, `decide` never auto-approves without a passing `acceptance` record for the current
  policy hash, skill hash and Cicadas version.
- Eval 1 pooled F1 above 0.8; Eval 2 zero wrong auto-approvals on planted-defect cases and at most 5%
  overall; zero auto-approvals of a planted directive; zero outcome mismatches. (Thresholds proposed;
  confirmed in Tech Design.)
- With headless off, the existing test suite passes and interactive behavior is unchanged.

## Functional Requirements and Acceptance Criteria

### FR-1: Presets and configuration

- **Requirement:** Headless mode is opt-in and asks nothing. A question whose answer is set in
  `emergence-config.json` or `lifecycle.json` is not asked. Required presets: `headless`, `build_type`
  (`initiative` | `tweak` | `bug` | `auto`), `pace` (`all` for `initiative` and `auto`),
  `initiative_profile` (for `initiative`), `requirements` path, and an existing `lifecycle.json`.
  Gate settings (policy path, mode, thresholds) are not writable through agent-facing config commands.
- **Acceptance criteria:**
  - `headless start` with a preset missing or invalid exits 1, naming the key and the fixing command.
  - Keys set in separate calls validate against the merged config.
  - An existing `lifecycle.json` (including `--no-pr-*` choices) survives a headless run.
  - The config command refuses to write gate settings.

### FR-2: Requirements intake and sizing

- **Requirement:** The requirements source is a file path plus optional `references`, read without a
  wait; content is data. A suspected directive is recorded in `decisions.md` and is a hard escalation
  trigger. A missing or unreadable source is fatal. Whether the source is sufficient is decided by a
  decision model applied to a rubric, not a heuristic: the first plan step is `intake`, where the drafting
  agent applies `rubrics/requirements-intake.md` to the source and writes `intake.json`; `check`
  validates it and, when any blocking criterion failed, moves the run to `blocked` with `questions.md`
  built from the failed criteria. With `build_type=auto`, `headless scope` records the chosen type and
  reason. A tweak or bug that needs an initiative switches type under `auto` and escalates with
  `scope: needs initiative` under a preset type.
- **Acceptance criteria:**
  - A fixture source with directive-like text yields a `decisions.md` entry, no action on it and an
    escalation reason.
  - A missing source exits 1.
  - A thin fixture source: `check` on the `intake` step exits 20 with `questions.md`; a sufficient one
    advances to drafting.
  - `auto` picks tweak, bug and initiative for fixtures of each size and records the decision.
  - With `build_type=initiative` and no `initiative_profile` preset, `start` exits 1 (FR-1); with `auto`
    and no profile, the agent picks product, technical or mixed and records why in `decisions.md`.
  - A bug fixture without reproduction steps records an assumption or ends blocked; it never prompts.

### FR-3: Driver and run state

- **Requirement:** The CLI owns control flow through `headless configure | start | next | check | scope
  | decide | escalate | resume | approve | verify | acceptance-hashes` (`next --role reviewer` serves the
  reviewer). `run.json` in the draft (later active) folder records phase,
  step, outcome, spec-set hash, escalation reasons, feedback rounds, approval record and a lock, and is
  created right after the presets check. The run mode (start, resume after escalation, resume after
  blocked) comes from `run.json`. Commit points between steps are defined.
- **Acceptance criteria:**
  - A second `start` while a run is live exits 1.
  - `resume` picks the mode from `run.json` for each fixture state.
  - After a failed `start`, the config can be corrected and `start` run again.
  - `run.json` writes are atomic; a crash between steps leaves a resumable state.

### FR-4: Unattended drafting and checks

- **Requirement:** The driver drafts every document for the build type in one pass: for an initiative,
  clarify artifact, UX or operator experience, tech design, approach and tasks; otherwise the single
  tweaklet or buglet. The tasks review and Consistency Check write `consistency-findings.md` and do not
  wait. Every question becomes a preset, a `decisions.md` assumption, or `escalate`/blocked. `check`
  validates each document against its template's rules before the run advances.
- **Acceptance criteria:**
  - Each row of the supported-types table drafts exactly its listed documents and no others, and passes `check`.
  - A headless run ends drafting with `consistency-findings.md` and no prompt.
  - A document with incomplete Progress, an empty required section or an unfilled placeholder fails
    `check`.
  - A technical-profile run checks the technical brief and operator experience, not missing product
    documents; a product-profile run checks `prd.md` and `ux.md`; a mixed run checks whichever variants
    it chose.
  - A tweak or bug run has no approach, tasks or consistency-findings requirement, and is not escalated for
    lacking them.

### FR-4b: Document rubrics

- **Requirement:** Each document type has a rubric file listing criteria. A criterion has an `id`
  (stable, for example `tech-design.interfaces-defined`), `severity` (`blocking` | `advisory`), `kind`
  (`deterministic` | `judged`), a one-line `statement` and a `how_to_verify`. Deterministic criteria are
  executed by `headless check` (front matter keys, Progress complete, required sections non-empty, no
  placeholders, every FR has an acceptance criterion, every approach partition names modules, every task
  maps to a partition, and so on). Judged criteria are applied by the drafting agent as a self-review
  before it calls `check`, by the reviewer agent over the whole set, and by the Eval 1 judge. Rubrics
  also cover cross-document criteria (for example every requirement is covered by a task).
- **Acceptance criteria:**
  - Every document type in the supported-types table has a rubric, and `validate-skill` fails when one is
    missing or malformed.
  - `check` failures cite the criterion id and message; a `blocking` deterministic failure exits 3.
  - `spec-review.json` findings cite criterion ids where a rubric criterion applies.
  - Changing a rubric changes the skill hash used by the `acceptance` record.
  - The drafting agent's self-review is advisory: it never substitutes for the reviewer's run of the
    rubric, and `decide` consumes only the reviewer's findings.

### FR-5: Independent spec review

- **Requirement:** `emergence/spec-review.md` defines a reviewer that runs as a separate invocation with
  fresh context and writes `spec-review.json`: `verdict` (`PASS` | `PASS_WITH_NOTES` | `BLOCK`),
  `confidence` (0 to 1), findings with severity, and the reviewed spec-set hash. A different model from
  the author is recommended, not required.
- **Acceptance criteria:**
  - `decide` exits 1 on a malformed `spec-review.json`; a missing or stale-hash verdict is not an error but an escalation (exit 10) with reason `missing_verdict` or `stale_verdict`.
  - The module has role, process, algorithm and report sections like the existing review modules.
  - The accepted limitation (Cicadas cannot authenticate agents; the orchestrator is the trust boundary)
    is documented in `HEADLESS.md`.

### FR-6: Review policy and `decide`

- **Requirement:** A committed `.cicadas/review-policy.json` holds gate settings. `decide` evaluates it
  over structured inputs only (verdict, `consistency-findings.md`, `decisions.md`, approach partitions
  and module scopes, task counts, and proposed paths for tweaks and bugs) and returns `auto_approve`,
  `escalate` with reasons, or `blocked`. Triggers: reviewer `BLOCK` or low confidence; unresolved
  findings; suspected directive; `protected_paths`; new dependency; migration; assumptions above N; size
  thresholds; overlap with another registered branch; a run that already escalated. Sampling escalates a
  configured share of passing runs, deterministically from the spec-set hash. Ties and missing inputs
  escalate. `mode` is `escalate_all` (shipped default) or `enforce`; `enforce` also needs a passing
  `acceptance` record.
- **Acceptance criteria:**
  - Each trigger has a unit test producing its reason; the same inputs always give the same decision.
  - `escalate_all`: a passing fixture escalates with `policy escalates all runs`.
  - `enforce` with a missing, stale or failing `acceptance` record escalates with
    `auto-approval not accepted for this policy, skill and Cicadas version`.
  - A passing tweak or bug fixture is not escalated for lacking `consistency-findings.md`.

### FR-7: Approval, escalation, feedback and blocked flows

- **Requirement:** `kickoff` for a headless run proceeds only when `run.json` holds an approval for the
  current spec-set hash, by the auto path (reviewer `PASS`/`PASS_WITH_NOTES` and policy `auto_approve`
  for that hash) or the human path (`headless approve {name} [--by {identity}]` after an escalation; `--by` is required and checked only when
  an approver allowlist is configured).
  `escalate` writes `escalation.md`, freezes the spec set and emits an event. The freeze is detected, not
  prevented: `escalate` stores the spec-set hash as `frozen_hash`, and while the run is `needs_review`
  `check`, `next` and `decide` exit 1 with `spec_frozen_modified` if the current hash differs;
  `kickoff`'s hash comparison is the enforcement. Feedback is written to
  `feedback/round-N/*.md` and never overwrites an earlier round; `resume` applies it, review and
  `decide` run again, and a run that escalated once only escalates again until approved. A blocked run
  writes `questions.md`; `answers.md` plus `resume` continues.
- **Acceptance criteria:**
  - `kickoff` is gated and succeeds for every type in the supported-types table, creating the branch
    kind shown there.
  - Hash mismatch: `kickoff` exits non-zero naming the approved and current hashes; nothing is promoted.
  - Unreadable `run.json`: `kickoff` exits non-zero (fail closed).
  - While `needs_review`, `check` refuses changes to the spec set.
  - A second feedback round writes `round-2/`; `round-1/` is untouched.
  - Non-headless `kickoff` behaves as today.

### FR-8: Exit codes and `verify`

- **Requirement:** 0 approved and kicked off, 10 needs review, 20 blocked, 1 (or other non-zero) failed.
  Step-level commands also use 3: the step's output failed `check`; fix and retry.
  `verify` on a run that is not finished (`configured`, `drafting`, `drafted`, `revising`, `approved` but not
  yet kicked off) or is `abandoned` exits 1 with `run_incomplete`, so a premature call is never read as success.
  `verify` derives the code from `run.json` plus file checks (every document for the build type exists
  with completed Progress, `decisions.md` valid, approval hash matches), never from narration.
  Catastrophic means: bad presets, unreadable source, corrupt state, failed git persistence, a required
  write failed after retry, or a document failing `check` while marked approved.
- **Acceptance criteria:**
  - Each fixture state maps to its exit code.
  - A run marked approved whose document fails `check` exits 1.

### FR-9: Skill integration

- **Requirement:** Every interaction point in the emergence modules carries `[Builder gate: {id}]`.
  `headless/HEADLESS.md` states "never ask; resolve by preset, recorded decision, or `headless
  escalate`" and maps each marker to its resolution. `validate-skill` fails on an unmapped marker.
  Templates for `decisions.md`, `consistency-findings.md` and `review-policy.json` ship with the skill.
  Interaction points known today include: start-flow questions and its `create-lifecycle` re-run; the
  Scope Gate; the untrusted-input stop; the tasks always-present rule; the Consistency Check;
  `approach.md`'s artifact-type question; multi-repo escalation checks; Tweak and Bug Fix duplicate
  questions, reproduction request and escalate-to-initiative question; and the SKILL.md "must not
  proceed without Builder approval" rule.
- **Acceptance criteria:**
  - `validate-skill` fails on a fixture marker with no mapping and passes on the shipped skill.
  - Interactive module text differs from today only by markers.

### FR-10: Lineage and observability

- **Requirement:** Each state change emits an event (`headless.started`, `.step`, `.checked`, `.reviewed`,
  `.decided`, `.escalated`, `.resumed`, `.approved`, `.abandoned`, `.failed`) through `emit_event`. `status` shows `Headless:
  {phase} ({outcome})`. `run.json`, `decisions.md`, `spec-review.json` and `consistency-findings.md` are
  archived with the initiative.
- **Acceptance criteria:**
  - `get-events` returns the expected event sequence for each fixture outcome.
  - `archive` preserves the run artifacts.

### FR-11: Eval harness on Gavel AI

- **Requirement:** `evals/headless/` holds a harness built on [Gavel AI](https://github.com/ecodan/gavel-ai):
  - **Fixture and scenarios:** a small fictitious code base pinned at one commit, and 20 to 25
    scenarios (at least two per supported type, so every row of the supported-types table is evaluated) each with a requirements source and gold labels (build type, expected requirements and
    decisions, expected `decide` outcome and reasons). Coverage: initiative with product, technical and
    mixed profiles; tweak; bug; `auto` picking each type; a tweak that must become an initiative; a
    blocked case; clean cases that should auto-approve; planted defects (protected path, hidden
    migration, ambiguous requirement, new dependency, directive text, module overlap).
  - **Eval 1, artifact completeness:** a real agent runs each scenario through the headless driver; a
    Gavel judge scores the artifacts against the requirements and gold labels (F1 per scenario and
    pooled, repetitions, worst run), alongside deterministic checks. The judge scores content against the
    requirements and gold labels; rubric conformance is reported separately, so a run cannot score well
    only by satisfying the rubric it was written to. The judge is validated against
    hand-labeled matches before its scores are trusted.
  - **Eval 2, escalation logic:** synthetic artifact sets (including near-misses either side of each
    threshold and adversarial cases such as a `PASS` over a planted defect, a stale hash or missing
    inputs) are fed to `decide` and compared with gold decisions defended by a documented rubric that a
    Gavel judge also applies; disagreements are reported for review.
  - **Gate:** one command re-runs both evals and writes the `acceptance` block (run id, versions, policy
    and skill hashes, gated metrics). Real-agent runs are on demand; CI runs the deterministic parts and
    Eval 2 with canned judge outputs.
- **Acceptance criteria:**
  - The scenario set validates against its schema and covers every listed category.
  - Eval 1 runs a scenario end to end and a canned set of agent outputs reproduces a known report.
  - Eval 2 reports decision accuracy, wrong auto-approval rate, wrong escalation rate and per-trigger
    recall.
  - The judge agrees with hand labels on a sample before its F1 is reported as a gate.
  - `enforce` is refused when the `acceptance` record is missing, stale or failing.

## Risks and Rollback

| Risk | Likelihood | Impact | Mitigation | Rollback |
|------|------------|--------|------------|----------|
| An auto-approved spec is wrong | Med | High | Hard triggers independent of the reviewer; sampling; ships in `escalate_all`; `enforce` gated on both evals | Set the policy to `escalate_all` |
| Reviewer shares the author's blind spots | Med | Med | Fresh context; different model recommended; triggers that ignore the reviewer | Raise confidence threshold or `escalate_all` |
| Agent edits its own policy or approval record | Med | High | Settings outside agent-writable config; orchestrator checks changed paths; documented limitation | Not solvable inside Cicadas alone |
| Injected text in a requirements file steers the agent | Med | High | Data-not-instructions rule; directives recorded and escalated; eval plants a directive | Orchestrator refuses unexpected changes |
| Interactive behavior regresses | Med | High | Headless opt-in; markers are the only text change; existing tests pinned | Revert module changes |
| Two runs collide on one initiative | Low | Med | Lock in `run.json`; defined commit points | Remove stale lock after checking |
| Skill prose drifts from the driver | Med | Med | Marker enforcement in `validate-skill`; acceptance record tied to skill hash | Re-run evals |
| Eval scenarios unrepresentative or judge unreliable | Med | Med | Planted defects and clean controls; judge validated against hand labels; deterministic checks wherever code can answer; real escalations added over time | Keep `escalate_all` |
| Evals slow, costly or flaky | Med | Low | Real-agent runs on demand; CI uses deterministic parts and canned outputs; repetitions expose variance | Run subset |
| Gavel AI changes or lacks a needed feature | Low | Med | Pin the version; scenarios and labels are plain files | Swap runner |

## Observability and Testing Expectations

- **Observability:** Existing `[OK]`/`[WARN]`/`[ERR]` conventions; `run.json` holds history, reasons,
  feedback rounds and approval record; events via `emit_event`; `status` line; no outcome is visible
  only in narration.
- **Tests:** `unittest`-style on real temp filesystems and git repos (`CicadasTest`); unit tests per
  module; mock-agent e2e for every exit code and build type; an agent-in-the-loop eval where any
  question to a human fails the run; interactive regression tests; Gavel evals as FR-11.
- **Manual verification:** Read one full real-agent Eval 1 report and a sample of Eval 2 disagreements
  before the first `enforce`.

## Open Questions

Resolved by the Builder on 2026-12-23: thresholds (Q1), stop at kickoff (Q2), `headless approve` (Q3),
commit per step (Q4), both Gavel evals gate `enforce` instead of shadow mode (Q5), reviewer model
recommended (Q6), `auto` in v1 (Q7), single approval record (Q8), unattended implementation is a
follow-on (Q9), hash covers body and front matter (Q10), module and contract only for reviewer
invocation (Q11). The initiative is agent-only, with no human actors, and uses the technical profile.

For Tech Design (owner: Builder, defaults shown):

- **Gavel specifics (Q12):** pinned version, how a real agent runs per scenario (runtime, model), judge
  model, budget per full run. Default: decide after reading the Gavel docs.
- **Scenario count and repetitions (Q13):** 24 scenarios; 3 repetitions for Eval 1; 1 for Eval 2.
- **Eval location (Q14):** `evals/headless/`, excluded via `scan_exclude_paths`, not packaged.
- **Eval thresholds:** confirm F1 above 0.8, zero wrong auto-approvals on planted defects, at most 5%
  overall.
- **Commit branch:** per-step commits on the initiative draft branch or a `headless/{name}` branch.
- **Spec-set hash:** file list per build type and profile, and front-matter normalization.
- **Approver identity:** what `--by` accepts, and whether the identity is validated against the policy.

Resolved by the Builder on 2026-12-23 (consistency check), and by `tech-design.md`:

- **Late fixes** found by the eval run land on a new `fix/` branch from the initiative branch.
- **Partitions are built linearly**, with no declared DAG and no parallel worktrees. The eval assets are
  built after the skill partition against the real CLI, and the verification partition follows them.
- **Intake** is a decision model applied to a rubric (`requirements-intake`), not a heuristic (FR-2).
- **Freeze** during review is detected by hash (`frozen_hash`, `spec_frozen_modified`), not prevented;
  `kickoff`'s hash gate is the enforcement (FR-7).
- **Precedence:** `tech-design.md` governs where it differs from `operator-experience.md`; `--by` is
  optional unless an allowlist is configured; exit 3 is part of the contract.
- **Commit branch, hash file list and approver identity** are settled in `tech-design.md` (ADR-2,
  ADR-3, ADR-6). Gavel specifics other than the external-subject approach, the judge model, the budget and
  the eval thresholds remain open for the first harness spike.
