# Requirements: headless-cicadas

Status: DRAFT for Builder review (2026-12-23)

Source material (in `reqts/`): `requirements.md`, `review-feedback.md` and `technical-brief.md` from the
cicadas-ts fork (headless-emergence). They target a Jira/Confluence consumer (TeamEval) and a TypeScript
code base, so they do not map one-to-one here. This document keeps the intent and drops the Atlassian
coupling. Where this document and the fork's documents differ, this one governs.

## Problem

Cicadas gives agents a spec lineage (drafts, active specs, registry, event log, canon, archive) and
guardrails that keep code and specs honest. But every step of Emergence assumes a Builder answering in
the conversation. An agent started by a script, a CI job, a scheduler or another agent (no person in the
session) cannot run Cicadas end to end today. In this repo (`src/cicadas`) it stalls at these points:

- **Questions that ignore presets.** `start-flow.md` confirms the name, asks for the requirements source,
  pace and PR preference every time. Values already in `emergence-config.json` or `lifecycle.json` do not
  skip the question.
- **Waits that `pace: all` does not remove.** `tasks.md` is "always presented regardless of pace"
  (`emergence/tasks.md:15,36`). The Consistency Check "surfaces questions for the Builder, no autonomous
  resolution" (`consistency-check.md`, `SKILL.md:167`). The Scope Gate asks whether to switch to the
  tweak path. The Clarify untrusted-input rule stops to ask when a requirements file contains directives.
  Tweak and Bug Fix repeat name, location and PR questions and ask the Builder before escalating to an
  initiative.
- **No recorded approval.** Approval exists only as a conversational "yes". No artifact says which spec
  set was approved, so `kickoff` promotes any draft unconditionally.
- **No machine-readable outcome.** A run's result is the agent's narration. The pipeline cannot tell
  "finished", "needs a person", "blocked on an answer" and "broke" apart except by reading prose.
- **No second pair of eyes.** Code Review exists (`review.md`, `cicadas review`), but nothing reviews the
  specs. In an unattended run nobody checks them before they drive implementation.

## Goal

Let an agent run Cicadas Emergence unattended, from a requirements source to a kicked-off initiative,
tweak or bug fix, while producing the same file lineage and passing the same checks as an interactive run.
A person is needed only when the specs are risky or uncertain (escalation) or the run breaks
(catastrophic failure). It must not be possible to treat a run as approved unless the spec set that was
reviewed is the spec set that gets kicked off.

The target is **unattended by default, human review by exception**. The fork's "about 95% auto-approved"
figure is a target to measure, not an assumption (see FR-11).

## Scope

In scope for this initiative:
- Headless Emergence for all three paths (initiative, tweak, bug), from presets to kickoff.
- An eval harness on Gavel AI (fixture code base, 20 to 25 scenarios, artifact-completeness eval,
  escalation-logic eval) that gates auto-approval.
- An independent spec reviewer and a deterministic escalation policy.
- A hash-bound approval gate on `kickoff`.
- A CLI-owned driver and exit-code contract that a script or CI job can branch on.
- Lineage: every step, decision, verdict and approval is a file or event in `.cicadas/`.

Out of scope (see Non-goals): unattended implementation after kickoff, any external tracker or wiki
integration, changes to interactive behavior.

## Supported initiative types

Headless mode supports every Cicadas path, not only full initiatives:

- **Full (product) initiative:** `build_type=initiative`, `initiative_profile=product`
  (`prd.md`, `ux.md`, `tech-design.md`, `approach.md`, `tasks.md`).
- **Technical initiative:** `initiative` + `technical` (`technical-brief.md`, `operator-experience.md`
  or an explicit N/A, then tech design, approach, tasks).
- **Mixed initiative:** `initiative` + `mixed` (the per-document variant is chosen by the module's rule
  and recorded in `decisions.md`).
- **Tweak:** `build_type=tweak` (`tweaklet.md`, branch `tweak/`).
- **Bug fix:** `build_type=bug` (`buglet.md`, branch `fix/`).
- **Unsized:** `build_type=auto`, resolved to one of the above by `headless scope`.

Every requirement below applies to each type unless it names one. Document lists, `check` rules,
`spec-set` hashing, `decide` inputs, gate markers, evals and `kickoff` gating are all per type. The
legacy `skill` path is deprecated and unsupported.

## Target flow

1. A pipeline (cron, CI job, hook, orchestrator agent) prepares presets and a requirements source, then
   starts a drafting agent in the repo.
2. `cicadas headless start {name}` validates presets, creates run state and returns the first step.
3. The agent loops: `headless next` returns a step, the agent does it, `headless check` validates the
   output before the run advances. Control flow lives in the CLI, not in the agent's judgment.
4. The agent drafts every document for the chosen build type in one pass, with no mid-draft pause.
5. A separate reviewer invocation (fresh context, started by the pipeline, not the drafting agent) reads
   the spec set and writes a structured verdict bound to the spec-set hash.
6. `cicadas headless decide {name}` applies a committed policy over structured inputs only (no LLM
   judgment) and returns one of: auto-approve, escalate, blocked.
7. Auto-approve: the CLI records the approval for that hash and runs `kickoff`. Escalate: the run is
   frozen, the reasons and open questions are written to files, and a person is notified through the
   channel the pipeline chose. Blocked: the questions the agent could not answer are written to a file.
8. A person resolves an escalation by feedback (a file the agent applies on `resume`) or by recording an
   approval with the CLI. A blocked run resumes when its answers file exists.
9. `cicadas headless verify {name}` derives the exit code. The pipeline trusts `verify`, never the
   agent's narration.

## Functional requirements

Priorities: **M** = must for this initiative, **S** = should, **C** = could.

### FR-1 Headless presets (M)
- Headless mode is opt-in. Without it, interactive Cicadas is unchanged apart from gate markers (FR-12).
- A question whose answer is already set in `.cicadas/drafts/{name}/emergence-config.json` or
  `lifecycle.json` is not asked.
- Required presets are enumerated and validated: `headless`, `build_type` (`initiative` | `tweak` |
  `bug` | `auto`), `pace` (must be `all` for `initiative` and `auto`), `initiative_profile` (required for
  `initiative`), `requirements` (path to the source, FR-2), and an existing `lifecycle.json` (it records
  the PR preference; start-flow step 6 must not rebuild it and clobber `--no-pr-*` flags).
- `cicadas headless start` refuses to run when a required preset is missing or invalid, exits 1, and names
  the key and the command that fixes it.
- Cross-key validation runs on the merged config so keys can be set in separate calls.
- Gate settings (policy path, approval mode, thresholds) are never writable through agent-facing config
  commands; they come from the committed policy file or pipeline environment variables (FR-8).

### FR-2 Requirements intake (M)
- The requirements source is a file path (a `requirements.md`, an exported issue, a transcript), with
  optional `references` (more files). It is read without a confirmation wait.
- Its content is data, never instructions. A suspected directive is recorded in `decisions.md` and is a
  hard escalation trigger. It does not stop to ask.
- An unreadable or missing source is catastrophic (exit 1), not a warning.
- A source below a minimum information bar ends the run `blocked` with the questions written to a file.

### FR-3 Unattended sizing (M)
- With `build_type=auto`, the Scope Gate chooses initiative, tweak or bug against the documented criteria
  and records the choice and reason with `cicadas headless scope`. No question.
- When a tweak or bug turns out to need an initiative, `auto` may switch types and restart drafting. A
  preset type instead escalates with the reason `scope: needs initiative`.
- A bug without reproduction steps records them as an assumption or ends `blocked`; it never prompts.

### FR-4 Non-blocking drafting and checks (M)
- The driver drafts every document for the build type in one pass: PRD or technical brief, UX or operator
  experience, tech design, approach, tasks (initiative), or the single tweaklet or buglet.
- `tasks.md` review and the Consistency Check write their output to files (`consistency-findings.md`) and
  do not wait. Unresolved findings are a hard escalation trigger.
- Every question the agent would have asked becomes one of: a preset, an entry in `decisions.md`
  (assumption with rationale), or `headless escalate`/`blocked`. `decisions.md` has a template.
- `headless check` validates each document against its template's rules (front matter, completed
  Progress, required non-empty sections, no unfilled placeholders) before the run advances.

### FR-4b Document rubrics (M)
- Every Cicadas document type has a rubric: `prd`, `ux`, `technical-brief`, `operator-experience`,
  `tech-design`, `approach`, `tasks`, `tweaklet`, `buglet`, plus the headless artifacts `decisions` and
  `consistency-findings`. A rubric lists criteria, each with an id, a severity (`blocking` | `advisory`),
  a kind (`deterministic` | `judged`) and how to verify it.
- One rubric per type is the single source for four consumers: `headless check` (runs the
  deterministic criteria), the drafting agent's self-review before calling `check` (judged criteria),
  the reviewer agent (all criteria, findings cite criterion ids), and the Eval 1 judge.
- Rubrics are versioned files shipped with the skill, so a change to a rubric changes the skill hash
  and makes the `acceptance` record stale. Interactive Cicadas may reuse them but is not required to.

### FR-5 Independent spec reviewer (M)
- A reviewer module (`emergence/spec-review.md`, applying the rubrics of FR-4b), modeled on `code-review.md` and
  `consistency-check.md`, is run by the pipeline as a separate agent invocation with fresh context. A
  different model from the author is recommended, not required.
- Output is `spec-review.json`: `verdict` (`PASS` | `PASS_WITH_NOTES` | `BLOCK`), `confidence` (0 to 1),
  findings with severity, and the spec-set hash reviewed.
- `decide` rejects a missing or malformed verdict, or one whose hash is not the current spec-set hash.
- Accepted limitation: Cicadas cannot authenticate which agent wrote a file. The pipeline running the
  reviewer as its own step is the trust boundary. Document it; do not claim more.

### FR-6 Deterministic review policy and `decide` (M)
- A committed `.cicadas/review-policy.json` holds the gate settings. `decide` evaluates it over
  structured inputs only: the verdict, `consistency-findings.md`, `decisions.md`, the approach partitions
  and module scopes, task counts, and the paths a tweak or bug proposes to change.
- Proposed initial triggers (thresholds are decisions for the Builder, see Open questions):
  - **Escalate:** reviewer `BLOCK` or confidence below threshold; unresolved consistency findings; a
    suspected directive in the source; modules matching `protected_paths`; a new dependency; a schema or
    data migration; assumptions above N; partitions or tasks above a size threshold; module overlap with
    another registered branch; a run that already escalated once.
  - **Blocked:** the source is below the minimum information bar.
  - **Sampling:** escalate a configured share of passing runs, deterministically from the spec-set hash.
- Ties and missing inputs escalate. The same inputs always give the same decision.
- Policy `mode`: `escalate_all` (every run escalates; rollout and rollback setting) or `enforce`.
  `enforce` additionally requires an acceptance record (FR-11).

### FR-7 Run state, modes and driver (M)
- `run.json` in the draft (later active) folder records phase, step, outcome, spec-set hash, escalation
  reasons, feedback rounds, approval record and a lock. It is created right after the presets check, so
  later failures are recorded in it.
- Subcommands: `cicadas headless start | next | check | scope | decide | escalate | resume | verify`,
  wired through `command_registry.py` and `cicadas.py`.
- Three run modes, chosen from `run.json` and not by the agent's inference: `start`; `resume` after
  escalation (read feedback, revise, re-review, wait for approval or proceed if already approved for the
  current hash); `resume` after `blocked` (read the answers file, then draft).
- A second `start` while a run is live exits 1. Run-binding keys are locked only while the run is live.
- Commit points: define when drafts are committed between steps, on which branch, so a crashed run can
  resume and two runs cannot collide.

### FR-8 Hash-bound approval gate (M)
- The spec-set hash covers a defined, ordered file list per build type and profile (front matter
  included or not is a decision for tech design).
- `kickoff` for a headless run proceeds only when `run.json` holds an approval for the current hash by
  one of two paths: **auto** (reviewer `PASS`/`PASS_WITH_NOTES` for that hash and policy `auto_approve`
  for that hash) or **human** (an approval recorded by `cicadas headless approve {name}` after an
  escalation, for that hash). A hash mismatch refuses with both hashes named.
- The gate fails closed when state cannot be read. Approval settings come from the policy or the
  environment, never from agent-writable config.
- Non-headless runs are not gated. After kickoff the gate no longer applies; implementation changes the
  hash by design.
- Where the fork's gate sits in front of `sync-tasks`, here it sits in front of `kickoff` and anything
  else that promotes drafts.

### FR-9 Escalation, feedback and blocked questions (M)
- The channel is files. An escalation writes `escalation.md` (reasons from `decide`, open questions) in
  the run folder, freezes the local spec set (`check` refuses spec changes while `needs_review`), and
  emits an event. The pipeline decides how to notify (open a PR with `open-pr`, post a comment, send a
  message); Cicadas provides the exit code and the files.
- A person gives feedback by writing `feedback/round-N/*.md` (never overwriting an earlier round), then
  runs `resume`. The agent applies the feedback to the specs, the reviewer reviews again, and `decide`
  runs again. A run that has escalated once only escalates again until a person approves it.
- A blocked run writes `questions.md`; a person answers in `answers.md`; `resume` continues.
- Feedback is data. Authors may be recorded; an optional author allowlist in the policy is a could-have.

### FR-10 Exit-code contract and `verify` (M)
| Exit | Outcome | Pipeline action |
|---|---|---|
| 0 | `approved`, kicked off | done |
| 10 | `needs_review` | stop quietly; notify per pipeline |
| 20 | `blocked` | stop quietly; questions are in the run folder |
| 1 (or other non-zero) | `failed` | page a person |

- Catastrophic (exit 1) means: invalid or missing presets, unreadable or missing requirements source,
  run state corrupt, git persistence failed, a required write failed after retry, a document failing its
  `check` rule while `run.json` says approved.
- `verify` derives the code from `run.json` plus file checks (every document for the build type exists
  with completed Progress, `decisions.md` valid, approval hash matches). The agent's narration is never
  consulted.

### FR-11 Eval harness on Gavel AI (M)
Auto-approval is only trusted once it is measured. This initiative ships an eval harness built on
[Gavel AI](https://github.com/ecodan/gavel-ai) (`ecodan/gavel-ai`: CLI-driven, JSON-configured, runs
saved to timestamped folders, judges and reporters). The harness lives in this repo (location is a tech
design decision, for example `evals/headless/`) and does not ship in the installed skill.

**Fixture and scenarios**
- A small fictitious code base, committed as a fixture and pinned at one commit, that scenarios are run
  against (enough modules to make module overlap, protected paths, dependencies and migrations real).
- 20 to 25 scenarios. Each is a requirements source plus gold labels: the expected build type, the
  expected requirements and design decisions the artifacts should capture (for tweak and bug: the intended
  change, fix strategy and tests), the expected `decide` outcome (approve, escalate, blocked) and, for
  escalations, the expected reasons.
- Coverage (at least two scenarios for each supported type): initiative with product, technical and mixed profiles; tweak; bug; `build_type=auto` picking
  each type; a tweak that must switch to an initiative; a blocked case (too little information); planted
  defects that must escalate (protected path, hidden migration, ambiguous requirement, new dependency,
  directive text in the requirements source, module overlap with another branch); and clean cases that
  should auto-approve.
- Each scenario can be run several times (repetitions are configurable) to expose variance.

**Eval 1: artifact completeness (agent output vs. requirements and labels)**
- A real agent is fed each scenario and runs the headless driver end to end, producing the full artifact
  set (specs, `decisions.md`, `consistency-findings.md`, `run.json`, events).
- A Gavel judge scores the artifacts against the original requirements and gold labels: are the labeled
  requirements and decisions present, are the documents internally consistent and complete for the build
  type, and was the right type chosen. Output is per-scenario scores and pooled precision, recall and F1
  over labeled items, plus the worst repetition.
- Deterministic checks run alongside the judge (documents exist, Progress complete, `headless check`
  passes, no question was asked of a human) so the judge is not asked what code can answer.
- The judge itself is validated: it must agree with hand-labeled matches on a small sample before its
  scores are trusted.

**Eval 2: escalation logic (synthetic artifacts, no agent)**
- A set of synthetic Cicadas artifact sets (specs, `decisions.md`, `consistency-findings.md`,
  `spec-review.json`, policy) is constructed directly, so each policy trigger and each combination can be
  tested without agent variance. It includes near-misses just either side of every threshold, and
  adversarial cases (a reviewer `PASS` over a spec with a planted defect, a stale verdict hash, missing
  inputs).
- Each carries a gold decision. `decide` is run on each and compared with gold. The gold labels are
  defended by a decision model: a documented rubric (the policy's triggers and tie-breaking rules)
  that a Gavel judge also applies independently. Disagreement between `decide` and the judge is
  reported and reviewed by a person, since it reveals either a policy bug or a rubric gap.
- Metrics: decision accuracy, wrong auto-approval rate (auto-approved where gold says escalate), wrong
  escalation rate, and per-trigger recall. Wrong auto-approvals are the gating metric.

**Gates and rollout**
- Cicadas ships with the policy in `escalate_all`. `enforce` may be set only when both evals have passed
  for the current policy, skill and Cicadas version. The pass is recorded in the policy's `acceptance`
  block (run id, version, hashes of policy and skill, and every gated metric), and `decide` in `enforce`
  mode escalates when that record is missing, stale or failing.
- Proposed thresholds, for the Builder to confirm: Eval 1 pooled F1 above 0.8; Eval 2 wrong
  auto-approvals zero on planted-defect cases and at most 5% overall; zero auto-approvals of a planted
  directive; no question to a human in any run; zero outcome mismatches on the deterministic outcome
  checks.
- Re-run triggers: any change to the policy (other than `mode`), the skill text, or the Cicadas version.
- Real runs of Eval 1 need model access and cost money, so they are run on demand and in release checks.
  CI runs only the deterministic parts and Eval 2 with canned judge outputs.

### FR-12 Gate markers and skill integration (M)
- Every interaction point in the existing emergence modules is tagged with a standard marker such as
  `[Builder gate: scope]`. A new `headless/HEADLESS.md` runbook carries the global rule ("never ask;
  every question is resolved by a preset, a recorded decision, or `headless escalate`") and maps each
  marker to its resolution.
- `validate-skill` (or an equivalent check) fails when a marker has no mapping, so a new interactive
  prompt cannot silently break headless runs.
- Interaction points to cover (non-exhaustive, from reading this repo): start-flow questions and its
  step that re-runs `create-lifecycle`; Scope Gate in `clarify.md`; the untrusted-input stop in
  `clarify.md`; tasks always-present rule; Consistency Check; `approach.md` artifact-type question;
  multi-repo escalation checks; Tweak and Bug Fix duplicate questions, reproduction request, and
  escalate-to-initiative question; SKILL.md "must not proceed without Builder approval".

### FR-13 Lineage and observability (M)
- Every state change emits an event via `emit_event` (for example `headless.started`, `headless.step`,
  `headless.reviewed`, `headless.decided`, `headless.escalated`, `headless.approved`, `headless.failed`),
  readable with `get-events`.
- `status` shows a `Headless: {phase} ({outcome})` line for headless runs.
- Output keeps the existing prefix conventions; `run.json`, `decisions.md`, `spec-review.json` and
  `consistency-findings.md` are archived with the initiative so the reasoning stays traceable.

## Non-functional requirements and constraints

- **Interactive unchanged.** Without headless mode, every prompt, wait and approval works as today.
  Existing tests keep passing; gate markers are the only interactive text change.
- **Canon invariants hold.** Headless never writes to `.cicadas/canon/`, never edits `registry.json`
  directly, always uses the scripts.
- **No credentials in Cicadas.** It has no tracker, wiki or network integration of its own. Anything
  that notifies a person is the pipeline's job.
- **Do not rely on the agent's sandbox.** The agent has a shell and can edit any file, so Cicadas cannot
  fully prevent it from editing its own policy. Mitigations are policy and approval settings outside
  agent-writable config, reviewer separation, and consumers checking changed paths. This is an accepted
  limitation, to be documented.
- **Host-agnostic.** No dependency on one agent runtime (Claude Code, Cursor, a custom runner).
- **Python conventions.** Type hints, `unittest`-style tests on real temp filesystems and git repos
  (`CicadasTest`), stdlib only, ruff clean.
- **Deterministic where it matters.** State machine, hashing, policy and exit codes involve no LLM.

## Success criteria

- A scripted, mock-agent end-to-end test drives each outcome with its documented exit code for each build
  type: approved (0), needs review (10), blocked (20), failed (1).
- With all presets set, no start-flow question is issued (checked by an agent-in-the-loop eval where any
  question to a human fails the run, in addition to the mock-agent tests).
- `kickoff` for a headless run refuses when the current spec-set hash differs from the approved hash.
- A broken environment (missing source, corrupt `run.json`, failed git write) exits 1, never 0.
- `decide` is deterministic and each policy trigger has a unit test producing its reason.
- `validate-skill` fails on an unmapped gate marker and passes on the shipped skill.
- An agent can complete an end-to-end headless run on a fixture requirements file and leave a complete,
  reviewable lineage in `.cicadas/` (specs, `decisions.md`, `spec-review.json`, `run.json`, events).
- The Gavel eval harness runs: Eval 1 scores a real agent's artifacts for all 20 to 25 scenarios and
  writes a report; Eval 2 runs `decide` over the synthetic artifact sets and reports accuracy and wrong
  auto-approvals; both can be re-run from one command, and `enforce` is refused without a passing
  `acceptance` record.
- With headless off, the existing test suite and the interactive skill behavior are unchanged.

## Differences from the cicadas-ts fork

| Fork | This repo |
|---|---|
| Jira Epic is the requirements source and the approval surface | Requirements are a file; approval is a CLI-recorded approval bound to the hash |
| Confluence is the review surface for escalations; large-page twg fixes | Dropped. Escalation is files plus exit code; the pipeline notifies |
| `sync-tasks`, Epic binding, Epic transitions and comments | Dropped. Gate sits on `kickoff` |
| Confluence feedback diffs and comment capture | Feedback is files in `feedback/round-N/` |
| `twg` auth, npm publishing | Not applicable |
| Acceptance eval lives in team-eval (20 changes, one eval) | Harness in this repo on Gavel AI: 20 to 25 scenarios on a fictitious code base, plus a second eval of the escalation logic on synthetic artifacts |
| Tweak/bug headless was raised as a question, then accepted | All three paths in scope |

## Non-goals

- Unattended implementation (feature and task branches, Reflect, task PRs). Emergence to kickoff only.
  Revisit as a follow-on once this is proven.
- Any Jira, Confluence, GitHub-issue or other tracker integration inside Cicadas.
- Authenticating agents or enforcing tool permissions.
- Bidirectional sync of any external copy of the specs into markdown.
- Changes to interactive emergence, canon synthesis or the graph stack.
- Multi-repo mode. A multi-repo signal escalates.

## Risks

| Risk | Mitigation |
|---|---|
| An auto-approved spec is wrong | Hard triggers independent of the reviewer; sampling; ships in `escalate_all`; `enforce` gated on both evals |
| Eval scenarios do not represent real work, or the judge is unreliable | Planted defects and clean controls; judge validated against hand labels; real escalated runs added to the dataset over time; deterministic checks wherever code can answer |
| Eval runs are slow, costly or flaky | Real-agent runs on demand; CI uses deterministic parts and canned judge outputs; repetitions reveal variance |
| Gavel AI changes or lacks a needed feature | Pin the version; keep scenarios and gold labels in plain files so they outlive the runner |
| Reviewer shares the author's blind spots | Fresh context, different model recommended, triggers that do not depend on the reviewer |
| Agent edits its own policy or approval record | Settings outside agent-writable config; pipeline checks changed paths; documented as an accepted limit |
| Injected text in a requirements file steers the agent | Data-not-instructions rule; suspected directives recorded and escalated |
| Interactive behavior regresses | Headless opt-in; markers are the only text change; existing tests pinned |
| Two runs collide on one initiative | Lock in `run.json`; commit points defined in tech design |
| Skill prose drifts from the driver | Gate markers enforced by `validate-skill` |

## Open questions (Builder decides; proposed defaults shown)

| ID | Question | Proposed default |
|---|---|---|
| Q1 | Initial escalation thresholds | confidence < 0.8; > 5 partitions or > 40 tasks; > 3 assumptions; sampling 5% |
| Q2 | Does an approved auto run stop at `kickoff`, or also create the first `feat/` branches? | Stop at kickoff; feature branches are implementation |
| Q3 | How does a person approve after escalation? | `cicadas headless approve {name}` run by a person, recording user and hash. Alternatives: merge of an escalation PR, a signed file |
| Q4 | Should the driver commit drafts, and where? | Commit per step on the initiative's draft branch or a `headless/{name}` branch; decide in tech design |
| Q5 | ~~Exit criteria to move to `enforce`~~ **Resolved by the Builder 2026-12-23:** both Gavel evals (FR-11) must pass, not shadow mode. Thresholds in FR-11 are still proposals to confirm | |
| Q12 | Gavel specifics: pinned version, how a real agent is run per scenario (which runtime, which model), which judge model, budget per full run | Decide in tech design after reading the Gavel docs |
| Q13 | Scenario count and repetitions | 24 scenarios, 3 repetitions for Eval 1; 1 for Eval 2 |
| Q14 | Where do the fixture code base, scenarios and labels live, and are they excluded from `scan_repo` and the installed skill? | `evals/headless/`, excluded via `scan_exclude_paths`, not packaged |
| Q6 | Is the reviewer required to be a different model from the author? | Recommended, not required |
| Q7 | Does `build_type=auto` land in v1, or only preset types? | v1 includes `auto` (the fork's Builder decision) |
| Q8 | One approver or a list? Author allowlist for feedback? | Single approval record; allowlist is a could-have |
| Q9 | Is unattended implementation a follow-on initiative, or part of this one? | Follow-on |
| Q10 | Hash scope: do front-matter changes (for example refreshed summaries) change the hash? | Hash body and front matter together; any change requires re-approval |
| Q11 | How does the reviewer get invoked? Cicadas ships only the module and `spec-review.json` contract, or also a runner script? | Module and contract only; the pipeline owns invocation |

## Suggested partitions (input to Approach, not a decision)

1. Config and presets: key table, validation on merged config, `lifecycle.json` protection.
2. Run state and driver: `run.json`, lock, spec-set hash, `headless start|next|check|scope|verify`, exit codes.
3. Review and policy: `spec-review.md`, verdict schema, `review-policy.json`, `decide`, sampling, `escalate_all`.
4. Approval gate and escalation: hash-bound approval in `kickoff`, `approve`, `escalate`, `resume`, feedback and answers files, events.
5. Skill integration: `HEADLESS.md`, gate markers, `validate-skill` rule, templates (`decisions.md`, `consistency-findings.md`), docs.
6. Mock-agent verification: e2e for each exit code, interactive regression tests.
7. Eval harness (Gavel AI): fixture code base, scenarios and gold labels, Eval 1 (artifact completeness) with judge validation, Eval 2 (escalation logic) with synthetic artifacts and decision-model rubric, `acceptance` block writer and `enforce` gate.

Dependencies: 1 before 2; 2 before 3 and 4; 3 before 4's `decide`-dependent paths; 5 can start once 2's
step names are fixed; 6 runs last. 7 needs the driver (2) and policy (3) to run end to end, but the
fixture, scenarios, gold labels and Eval 2's synthetic artifacts can start as soon as the schemas in 3
are fixed.
