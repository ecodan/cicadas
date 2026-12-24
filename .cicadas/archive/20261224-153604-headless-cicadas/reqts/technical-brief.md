---
summary: "Make every Cicadas emergence path (initiative, tweak, bug) run unattended from a Jira Epic, with human review by exception. The build type is preset or decided by the Scope Gate and recorded. The agent drafts locally under a CLI state machine; an independent reviewer agent writes a verdict; a deterministic repo policy auto-approves most runs once a team-eval acceptance eval passes (spec F1 above 0.8, at most 5% wrong auto-approvals) and escalates the rest by publishing to Confluence for human review in place. Approval is bound to the spec-set hash, by policy (the CLI then moves the Epic to the approved status so the Jira workflow continues) or by a human Jira transition after escalation. The pipeline reads one exit code: approved, needs review, blocked, or failed (the only case that pages a person). Confluence edits are feedback the agent applies, never state that overwrites markdown. Interactive Cicadas behaves exactly as today."
phase: "clarify"
when_to_load:
  - "When defining or reviewing headless-emergence goals, module scope, acceptance criteria, risks, rollback, observability, and tests."
  - "When downstream Tech Design, Approach, or Tasks need the approved technical problem statement."
depends_on:
  - "requirements.md (Builder-confirmed input, 2026-12-23)"
  - "review-feedback.md (Builder direction, 2026-12-23; overrides requirements.md where they conflict)"
  - "references/confluence-8673267646.md (TeamEval RFC, the first consumer)"
modules:
  - "src/providers/atlassian/ (transport, confluence, jira, architecture)"
  - "src/commands/headless.ts (new), src/lib/run-state.ts, spec-hash.ts, review-policy.ts, initiative-config.ts, approval-gate.ts, review-publish.ts (all new)"
  - "src/lib/confluence-sync.ts (unreadable-page handling only), src/lib/json-store.ts, src/providers/types.ts, src/commands/sync-tasks.ts, kickoff.ts, set-config.ts, status.ts, src/cli.ts (--version)"
  - "skill/headless/HEADLESS.md (new), skill/emergence/spec-review.md (new), skill/emergence/*.md (gate markers only), skill/templates/ (new templates); scripts/e2e-headless/ (new)"
index:
  problem: "## Problem Statement"
  goals_non_goals: "## Goals and Non-Goals"
  affected_modules: "## Affected Modules"
  users_operators: "## Users and Operators Affected"
  success_criteria: "## Success Criteria"
  requirements: "## Functional Requirements and Acceptance Criteria"
  risks_rollback: "### FR-16: Reference acceptance eval in this repo

- **Requirement:** cicadas-ts ships the reference acceptance eval: a 20-change labeled dataset and
  fixture repo (`evals/headless/`), a runner and judge (`scripts/eval-headless/`) with a pluggable
  agent runtime, and a report that writes the `acceptance` block. Consumers (team-eval) reuse it.
  Metrics and thresholds are FR-15 plus the tech-design amendments A2 and A3 (auto-approval floor,
  signed verdicts, reviewer flags, exit 11).
- **Acceptance criteria:**
  - The dataset validates against its schema: 14 gold-approve and 6 gold-escalate or blocked
    changes, every change type covered, 5 human-labeled holdouts, planted defects present.
  - The runner executes a scenario end to end on the fake twg and records outcome, artifacts and
    metrics; a fixed set of canned agent outputs reproduces a known report (no model needed).
  - A real run with the default agent runtime meets every gate and writes a valid `acceptance`
    record whose hashes match `acceptance-hashes`.

## Risks and Rollback"
  observability_testing: "## Observability and Testing Expectations"
  open_questions: "## Open Questions"
next_section: "Open Questions"
---

# Technical Brief: headless-emergence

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

Cicadas emergence assumes a Builder answering in the conversation at every step. Teams that want
Jira to start spec drafting for an Epic, with no person in the session, cannot use it. TeamEval is
building exactly that (a Jira Automation rule starts a pipeline that runs a coding agent on the
repository) and chose Cicadas over a lighter spec template because spec quality drives everything
after it. See `requirements.md` and the TeamEval RFC in `references/`.

Requiring a person to review every run would defeat the point. The goal is an unattended run that
needs a person only when the specs are risky or uncertain, and that pages a person only on a
catastrophic failure.

Today an unattended run stalls or misbehaves at these points (cicadas-ts `d3608be`):

- **Questions that ignore presets.** The start flow confirms the name even when supplied and asks
  for the requirements source every time (`skill/emergence/start-flow.md:4,9,12`). Values already
  in `emergence-config.json` do not skip their questions. Start-flow step 8 re-runs
  `create-lifecycle`, which rebuilds from the template. The Scope Gate asks whether to switch to the
  tweak path (`skill/emergence/clarify.md:49`). The tweak and bug modules repeat the name, location
  and PR questions (`tweak.md` 0b-0e, `bug-fix.md` 0b-0e), ask for reproduction steps
  (`bug-fix.md:32`), present the tweaklet or buglet for approval (`tweak.md:39`, `bug-fix.md:41`), and
  ask the Builder before upgrading to an initiative (their Escalation sections).
- **Waits that `pace: all` does not remove.** `tasks.md` is always presented for review
  (`skill/emergence/tasks.md:19,48`); the Consistency Check waits for answers with "no autonomous
  resolution" (`SKILL.md:161`; `consistency-check.md:43` waits for the Builder's answers); `SKILL.md:195,528` forbid proceeding without Builder
  approval; `approach.md:65` asks when the artifact type is ambiguous; the multi-repo Escalation
  Checks (`clarify.md:83`, `tech-design.md:42`) show a suggestion to the Builder; a suspected
  directive in fetched content stops to ask (`clarify.md:42,112`).
- **No review stage, no recorded approval.** Review is a person reading in the conversation. No
  spec carries an approval state, and `cicadas kickoff` promotes every draft unconditionally.
- **Jira sync runs before approval.** `approach.md` step 6 ("CRITICAL, do not skip") and the
  `tasks.md:27-30` guard call `sync-tasks` as soon as Approach is approved, which in a gated run
  would either fail or create tracked work for unapproved specs.
- **No machine-readable outcome.** A run's result is the agent's narration. A broken twg login
  produces `[WARN]` lines and a run that looks finished.
- **Confluence sync breaks on real specs.** twg (1.6.2) writes page bodies over about 24 KB to a
  file and prints an envelope instead of JSON. `unwrap()` in `src/providers/atlassian/confluence.ts`
  parses stdout as JSON, so updates of large pages fail with `Unexpected token 'o',
  "output_fil"... is not valid JSON`. Reads fail the same way, and `getPages`
  (`confluence.ts:166-178`) swallows the error, so human-edit detection is silently off for the
  large pages where it matters most. The same parsing is in `jira.ts` and `architecture.ts`.
- **No path for reviewer feedback.** Comments and edits on Confluence pages are never read back.
  Markdown cannot be rebuilt from Confluence: `markdownToHtml` escapes HTML comments and drops
  code-fence language tags, so the `<!-- id: N -->` markers that `sync-tasks` relies on and the
  ```` ```yaml partitions ```` block do not survive a round trip (`src/lib/markdown-to-html.ts:32,91`).
- **No existing Epic before kickoff.** `sync-tasks` reuses an epic key from the registry or
  `.jira-ids.json`, but nothing sets one before kickoff, so it creates a new Epic.

## Goals and Non-Goals

### Goals

- **Unattended by default, on every path.** An opt-in headless mode in which a pipeline runs
  emergence from a Jira Epic to an approved, kicked-off initiative, tweak or bug fix with no human
  prompt. The build type is preset, or decided by the Scope Gate and recorded.
- **Jira keeps orchestrating.** On approval the Epic ends in the approved status (moved by the CLI on
  the auto path, by the approver on the human path), so whatever the Jira workflow triggers next
  runs without a person.
- **Review by exception.** An independent reviewer agent and a deterministic repo policy approve
  most runs without a person. Auto-approval is switched on only after an acceptance eval in
  team-eval (FR-15) shows spec F1 above 0.8 and at most 5% wrong auto-approvals, for the current
  policy, skill and Cicadas version. When uncertain, the policy escalates.
- **Spec reviewer as a core stage.** A reviewer, run by the pipeline as its own agent invocation
  with fresh context, writes a structured verdict bound to the spec-set hash.
- **Confluence for escalations only.** On the auto path nothing is written to Confluence. An
  escalated run publishes its specs for human review; comments and page edits come back as
  feedback the agent applies to the markdown.
- **Approval bound to content.** `kickoff` and `sync-tasks` proceed only for the spec-set hash that
  was approved, either by the policy or by a Jira transition after escalation.
- **One exit-code contract** the pipeline can trust without reading the agent's narration, with
  "failed" reserved for catastrophic failure.
- **Large-page-safe Atlassian I/O** for every current adopter.
- **Existing Epic:** the run binds to the Epic that started it.

### Non-Goals

- Changing interactive emergence. Without headless mode, every question, wait and sync behaves as
  today, including ADR-3's sibling pages for interactive `specs=confluence`.
- Bidirectional sync of Confluence edits into markdown. Markdown is never replaced from Confluence;
  Confluence edits are feedback (see FR-7).
- The consumer side: TeamEval's pipeline, Jira Automation rule and runner script live in team-eval.
  Cicadas does not depend on which runtime runs the agent (Bitbucket Pipelines with Rovo CLI, AOF,
  or another).
- Unattended implementation after kickoff (feature and task branches).
- Publishing the npm package. CI installation depends on the separate
  `atlassian-package-publishing` initiative; until it lands, consumers build a pinned commit.
- Multi-repo mode changes. A multi-repo signal escalates.
- Enforcing agent tool permissions or authenticating agents. Cicadas is instructions plus a CLI; it
  cannot sandbox the agent (headless Rovo CLI ignores `toolPermissions`, Confluence page
  8431220143) and cannot prove which agent wrote a file. The pipeline is the trust boundary.

## Affected Modules

| Module / Path | Expected Change | Notes |
|---------------|-----------------|-------|
| `src/providers/atlassian/transport.ts` | Modify | `--output-summary none` on every `--output json` builder; new builders for issue status, changelog, comments, weblinks and transitions. |
| `src/providers/types.ts` | Modify | `PageRead`, `IssueRead`, new `getPage`, comment listing, `addComment`, `addWebLink`, and a result from `transitionIssue`. |
| `src/providers/atlassian/confluence.ts` | Modify | Large-page reads and updates; read results instead of swallowed errors; page version; comment listing. Feedback diffs compare against the body stored at publish time, so no read at a past version is needed. |
| `src/providers/atlassian/jira.ts`, `architecture.ts` | Modify | Same output handling. Single-issue read with status and the time of the last transition into it; comments since a time; failures reported, not swallowed. |
| `src/commands/headless.ts` (new) | Add | `cicadas headless start | next | check | scope | decide | escalate | resume | verify | acceptance-hashes`. |
| `src/lib/run-state.ts` (new) | Add | `run.json` schema, transitions, lock. |
| `src/lib/spec-hash.ts` (new) | Add | Spec-set hash and document list per build type and profile. |
| `src/lib/review-publish.ts` (new) | Add | Headless review publishing: in place, front matter stripped, stored published bodies, feedback capture, republish. |
| `src/lib/review-policy.ts` (new) | Add | `review-policy.json` loader and the deterministic `decide` evaluation. |
| `src/lib/initiative-config.ts` (new) | Add | Key table, validation on the merged config, typed loader. |
| `src/lib/approval-gate.ts` (new) | Add | Hash-bound approval check shared by `kickoff` and `sync-tasks`, failing closed. |
| `src/lib/confluence-sync.ts` | Modify (narrow) | Skip unreadable pages. Review publishing lives in `review-publish.ts`, so interactive sync is unchanged. |
| `src/commands/sync-tasks.ts`, `src/lib/jira-sync.ts`, `src/commands/kickoff.ts` | Modify | Gate for every headless run (any build type); use the bound Epic. |
| `src/commands/set-config.ts`, `src/lib/config.ts` | Modify | Validate known keys; add `headless`, `build_type`, `review_surface`, `jira_epic`, `references`; refuse run-binding keys while a run is live. |
| `src/commands/status.ts` | Modify | `Headless: {phase} ({outcome})` line for headless runs. |
| `src/lib/json-store.ts` | Modify | `RunState`, `ReviewPolicy` and `SpecReview` types. |
| `src/cli.ts` | Modify | `--version` prints `{package version}+{git commit}`, so the acceptance record tells builds apart. |
| `skill/templates/` | Add | `decisions.md` and `consistency-findings.md` templates. Existing templates unchanged. |
| `skill/headless/HEADLESS.md` (new) | Add | Headless runbook: never ask; the driver loop; the map from gate markers to resolutions. |
| `skill/emergence/spec-review.md` (new) | Add | Reviewer module, modeled on `architecture-review.md`. |
| `skill/emergence/*.md`, `skill/SKILL.md` | Modify (markers only) | Tag each interaction point with `[Builder gate: {id}]`. Interactive text otherwise unchanged. |
| `src/commands/validate-skill.ts` | Modify | Fail when a gate marker has no mapping in `HEADLESS.md`. |
| `test/`, `scripts/e2e-atlassian/` | Add / modify | Unit tests at the transport boundary; live large-page checks. The real-agent acceptance eval lives in team-eval (FR-15). |
| `scripts/e2e-headless/` (new) | Add | Mock-mode driver e2e harness with a fake twg and documented fixtures, reused by the acceptance eval. |

## Users and Operators Affected

| Operator / User | Impact |
|-----------------|--------|
| Interactive Builder | No change unless they turn headless mode on. Gains working large-page sync. |
| Pipeline operator (e.g. TeamEval) | Writes presets and a committed review policy, runs the driver and the reviewer, and branches on one exit code. Is paged only on exit 1. |
| Requester | Gets an audit comment on the Epic for auto-approved runs, review pages and questions for escalations, and questions to answer in Epic comments for blocked runs. |
| Approver | Reviews escalated specs in Confluence (comments or edits) and approves by moving the Epic. |
| Reviewer agent | Reads the draft set with fresh context and writes `spec-review.json`. Run by the pipeline, never by the drafting agent. |
| Maintainers of cicadas-ts | A headless driver and policy to maintain; gate markers that `validate-skill` enforces; new validation in `set-config`. |

## Success Criteria

- With headless presets and a committed policy, the mock-mode driver e2e against a fixture Epic
  reaches each outcome with the documented exit code: 0 approved, 10 needs review, 20 blocked, 1
  failed, for each build type (initiative, tweak, bug).
- The team-eval acceptance eval (FR-15) passes: spec F1 above 0.8 over the labeled requirements and
  decisions, at most 5% of auto-approved runs labeled "escalate", no auto-approval of a planted
  directive, no outcome mismatch, and no question addressed to a human.
- A run with twg missing or unauthenticated, an unreadable Epic, invalid presets, or a failed
  required write exits 1, never 0.
- `kickoff` and `sync-tasks` for a headless run of any build type refuse when the current spec-set hash differs
  from the approved hash, or when the Epic's status cannot be read on the human path.
- In `enforce` mode, `decide` never auto-approves unless the policy records a passing acceptance
  eval for the current policy hash, skill hash and Cicadas version.
- An escalated run publishes every profile document to Confluence; a resume captures comments and
  page edits as feedback, revises the markdown, and republishes in place without a sibling page.
- `sync-spec` creates, updates and reads a Confluence page whose body is at least 100 KB, and a
  human edit on such a page is detected (live e2e harness).
- With headless mode off, existing tests and the interactive skill text are unchanged apart from
  gate markers.
- `set-config` rejects an unknown value for a known key with a clear error.

## Functional Requirements and Acceptance Criteria

### FR-1: Large-page-safe Atlassian I/O

- **Requirement:** Every twg call that expects JSON gets JSON for any body size. Read failures are
  reported, never silently treated as "no change".
- **Acceptance criteria:**
  - Unit tests with a fake transport cover the envelope case for Confluence get and update, Jira and
    architecture calls.
  - `getPages` reports an unreadable page; an interactive sync that cannot read the live page does
    not overwrite it, warns, skips that page and exits 0 (non-fatal convention). In headless review
    publishing the same failure, after one retry, fails the run (FR-13).
  - Live harness: create, update and re-read a 100 KB page.

### FR-2: Initiative config validation

- **Requirement:** `set-config` validates known keys and their allowed values, applying cross-key
  rules to the merged config (existing values plus the new ones), so keys can be set in separate
  calls. A cross-key rule fires only when both keys are present and conflict; a key that is still
  missing is not an error for `set-config` and is reported by `headless start` instead.
- **Acceptance criteria:**
  - Invalid values for `pace`, `initiative_profile`, `specs`, `tasks`, `headless`, `build_type`,
    `review_surface`, `jira_epic` are rejected.
  - `headless=true` alone succeeds; adding `pace=all specs=local` in a later call succeeds;
    `headless=true` with `build_type` `initiative` or `auto` and another pace in the merged config is
    rejected.
  - Gate settings (`approved_status`, thresholds, mode) are not keys `set-config` writes (FR-9,
    FR-11).

### FR-3: Headless presets

- **Requirement:** Headless mode asks nothing. `cicadas headless start` refuses to start unless the
  required presets are present and valid.
- **Required presets:** `headless=true`, `build_type` (`initiative`, `tweak`, `bug` or `auto`),
  `specs=local`, `tasks` (`local` or `jira`), `review_surface`, `jira_epic`, and an existing
  `lifecycle.json` (which records the PR preference). When `build_type` is `initiative` or `auto`,
  `pace=all` is also required. `initiative_profile` is required for `initiative`; with `auto` it is
  used if the Scope Gate picks an initiative, and if it is absent the agent picks the profile and
  records why. Optional: `references` (comma-separated Confluence page ids or Jira keys).
  `requirements_source` is informational; nothing reads it.
- **Acceptance criteria:**
  - With all presets, no start-flow question is issued (acceptance eval, FR-15).
  - With one missing, `start` exits 1 naming the key and the `set-config` command.

### FR-4: Jira Epic as the requirements source

- **Requirement:** `start` fetches the bound Epic (and any `references`) into `references/`. Its
  content stays data. Suspected directives are recorded in `decisions.md` and are a hard escalation
  trigger. An unreadable Epic is fatal. A failing optional reference warns and is recorded. On resume
  after `blocked`, answers are read from Epic comments posted after the blocked comment.
- **Acceptance criteria:**
  - A fixture Epic is fetched and cited in the clarify artifact's Source References.
  - An unreadable Epic makes `start` exit 1.
  - A fixture Epic containing directive-like text produces a `decisions.md` entry, no action on the
    directive, and an escalation reason.
  - A blocked run resumed after an answering Epic comment drafts with the answer in
    `feedback/round-N/epic-answers.md`.

### FR-5: Unattended sizing

- **Requirement:** Every path runs headless: initiative, tweak (`tweaklet.md`) and bug
  (`buglet.md`). With `build_type=auto` the Scope Gate picks the type against the documented
  criteria (the tweak criteria in `clarify.md:49`, the bug and tweak escalation criteria in
  `tweak.md` and `bug-fix.md`) and records it with `cicadas headless scope`. When a tweak or bug
  turns out to need an initiative (the modules' Escalation sections), `auto` lets the agent switch
  types the same way, restarting drafting; a preset type escalates instead, with the reason
  "scope: needs initiative".
- **Acceptance criteria:**
  - The type decision and its reason appear in `decisions.md` and `run.json`.
  - With `auto`, a tweak-sized fixture Epic produces `tweaklet.md`, a bug fixture `buglet.md`, and a
    large fixture the initiative document set.
  - With `build_type=tweak`, a fixture that needs an initiative escalates with "scope: needs
    initiative".
  - A bug fixture without reproduction steps records them as an Assumption or ends blocked with a
    question; it never prompts.

### FR-6: Non-blocking reviews with recorded results

- **Requirement:** In headless mode the Consistency Check writes findings to
  `consistency-findings.md` and does not wait. Unresolved findings are a hard escalation trigger. The
  Consistency Check covers the technical profile's documents.
- **Acceptance criteria:**
  - A headless run ends drafting with `consistency-findings.md` and no prompt.
  - A technical-profile run checks the technical brief and operator experience, not missing product
    documents.

### FR-7: Escalation publish and feedback

- **Requirement:** With `review_surface=confluence`, an escalated run publishes every profile
  document to Confluence (front matter stripped), links the landing page from the Epic, and freezes
  the local spec set. On resume, comments and the diff between the published body and the live body
  are captured per round as feedback, with their authors. The agent applies the feedback to the
  markdown; markdown is never overwritten from Confluence. `resume` that captures feedback moves the
  run to `revising` and exits 0, so the pipeline continues: the agent revises (`next` returns
  `revise`), the reviewer reviews again, and `decide` republishes in place and posts the revised
  comment. A run that has escalated once only escalates again; a person approves it. In-place
  republishing applies only to headless review publishing; ADR-3 siblings stay the interactive
  default. With `review_surface=none`, an escalation posts the Epic comment with reasons and the repo
  path of the specs, feedback comes from Epic comments only, and the escalation (or revised) comment
  time stands in for the publish time.
- **Acceptance criteria:**
  - On the auto path no Confluence call is made.
  - While `needs_review`, `check` refuses changes to the spec set.
  - A page with comments and a human edit yields `feedback/round-1/{doc}-comments.md` and
    `feedback/round-1/{doc}.diff`; a second round writes `round-2/`, never overwriting.
  - Republishing updates the same page id.
  - `resume` with new feedback exits 0 in phase `revising`; after revision and review, `decide`
    exits 10 with the reason `previously escalated; human approval required`, even for a passing
    verdict.
  - With a `feedback_authors` allowlist, feedback from other authors is saved apart, listed in
    `run.json` as ignored, and not handed to the agent.

### FR-8: Existing Epic

- **Requirement:** The run binds to `jira_epic`. `start` writes it to `.jira-ids.json` `epicKey` so
  existing code paths use it; `kickoff` records it as the registry `jira_key`. A different key already
  present in either place fails `start`.
- **Acceptance criteria:**
  - `sync-tasks` creates Stories under the bound Epic and creates no new Epic.
  - A conflicting `epicKey` makes `start` exit 1 naming both keys.

### FR-9: Hash-bound approval gate

- **Requirement:** For a headless run of any build type (any registry entry with `run.json`),
  `kickoff` and `sync-tasks` proceed only when
  `run.json` holds an approval for the current spec-set hash, by one of two paths:
  - **auto:** reviewer `PASS` or `PASS_WITH_NOTES` for hash H and policy decision `auto_approve` for
    H; or
  - **human:** after escalation, the Epic moved into the policy's `approved_status` after the latest
    publish of H (with `review_surface=none`, after the latest escalation or revised comment).
  The gate fails closed when the Epic status cannot be read. `approved_status` comes from the policy
  file or a pipeline environment variable, never from `set-config`. The driver, not the agent, runs
  `sync-tasks`, and only after approval. The gate applies only until the run is kicked off; after
  that, implementation ticks tasks and runs `sync-tasks` on every Reflect as today, which changes
  the hash by design. Non-headless runs are not gated. On the auto path,
  after kickoff and `sync-tasks`, the CLI tries to move the Epic to `approved_status` so the Jira
  workflow continues, then posts one audit comment that reports the result. If the transition fails
  after one retry, the comment says the Epic was not moved and the run fails (exit 1), because
  downstream automation would otherwise stall unseen.
- **Acceptance criteria:**
  - Hash mismatch: non-zero exit naming the approved and current hashes.
  - Human path, Epic unreadable: non-zero exit; nothing promoted or created.
  - Approved for the current hash: both commands proceed.
  - After kickoff, a ticked task changes the hash and `sync-tasks` still runs (no gate).
  - Auto path: the Epic ends in `approved_status`; a failed transition exits 1.
  - Non-headless initiative, tweak or bug: today's behavior.

### FR-10: Spec reviewer

- **Requirement:** A reviewer module (`skill/emergence/spec-review.md`), run by the pipeline as a
  separate agent invocation with fresh context, writes `spec-review.json`: `verdict` (`PASS`,
  `PASS_WITH_NOTES`, `BLOCK`), `confidence` (0 to 1), findings with severity, and the spec-set hash it
  reviewed. A different model from the author is recommended, not required (Q6).
- **Acceptance criteria:**
  - `decide` rejects a missing or malformed verdict, or one whose hash is not the current spec-set
    hash, with exit 1.
  - The module follows the structure of `architecture-review.md` (role, process, algorithm, report).
- **Accepted limitation:** Cicadas cannot authenticate agents. The pipeline running the reviewer as
  its own step is the trust boundary.

### FR-11: Review policy and `decide`

- **Requirement:** A committed `.cicadas/review-policy.json` (or a file named by a pipeline
  environment variable) holds the gate settings. `cicadas headless decide` evaluates it over
  structured inputs only and returns `auto_approve`, `escalate` with reasons, or `blocked`. No LLM
  judgment. Inputs for every build type: the verdict file and `decisions.md`. For initiatives, also
  `consistency-findings.md`, the approach partitions DAG, the tech-design module list and
  dependency and migration sections, and `tasks.md`. For tweaks and bugs, also the artifact's
  `## Tasks` section and the paths in its `## Proposed Change` or `## Proposed Fix` section; the
  consistency and tech-design triggers do not apply to them. The policy `mode` is `escalate_all`
  (every run escalates; the rollout and rollback setting) or `enforce`. In `enforce`, auto-approval
  also needs the policy's `acceptance` record (FR-15) to match the current policy hash, skill hash
  and Cicadas version and to meet the thresholds; otherwise `decide` escalates. Sampling escalates a configured share of
  passing runs, deterministically from the spec-set hash. Ties and missing inputs escalate. A run
  that has already escalated only escalates.
- **Acceptance criteria:**
  - Each trigger in the policy has a unit test producing its reason.
  - `escalate_all`: a passing fixture escalates with the reason `policy escalates all runs`.
  - `enforce` with a missing, stale or failing `acceptance` record: a passing fixture escalates with
    the reason `auto-approval not accepted for this policy, skill and Cicadas version`.
  - The same inputs always produce the same decision.
  - A passing tweak or bug fixture is not escalated for lacking `consistency-findings.md`.

### FR-12: Run state and modes

- **Requirement:** `run.json` in the draft (later active) folder records phase, step, outcome,
  spec-set hash, escalation reasons, feedback rounds, approval record and a lock. `start` creates it
  right after the presets check, so a later failure or the information bar is recorded in it. The
  resume mode (after escalation or after blocked) comes from `run.json`, not the agent. Run-binding
  keys are locked only while the run is live, so a failed or blocked `start` can be corrected and
  restarted.
- **Acceptance criteria:**
  - A second `start` while a run is live exits 1.
  - `resume` picks the mode from `run.json` for each fixture state.
  - `resume` exits 0 when it approves or captures feedback or answers, 10 when waiting, 20 when a
    blocked run has no answers yet.
  - After `start` fails on an unreadable Epic, `set-config jira_epic=…` succeeds and a new `start`
    runs.

### FR-13: Exit-code contract and `verify`

- **Requirement:** `cicadas headless verify` derives the exit code from `run.json` plus file checks:
  0 approved and kicked off, 10 needs review, 20 blocked, 1 (or any other non-zero) failed.
  Catastrophic means twg missing or unauthenticated, Epic unreadable, invalid or missing presets,
  git persistence failed, run state corrupt, or a required write failed after retry.
- **Acceptance criteria:**
  - Each fixture state maps to its exit code.
  - A run whose `run.json` says approved but whose spec document fails its `check` rule (FR-14)
    exits 1.

### FR-14: Headless driver and gate markers

- **Requirement:** The CLI owns control flow. `next` returns the step to perform; the agent performs
  it; `check` validates the output before advancing. `skill/headless/HEADLESS.md` holds the rule
  "never ask: every question is resolved by a preset, a recorded decision, or `cicadas headless
  escalate`" and maps each `[Builder gate: {id}]` marker in the existing modules to its resolution.
  `validate-skill` fails when a marker has no mapping.
- **Acceptance criteria:**
  - `check` applies each document type's rule, taken from its existing template: front matter and
    complete Progress where the template has them; required non-empty sections and no unfilled
    placeholders for `tweaklet.md` and `buglet.md`. A tweaklet or buglet drafted from its template
    passes; one with an empty required section is refused.
  - `validate-skill` fails on an unmapped marker and passes on the shipped skill.

### FR-15: Auto-approval acceptance eval (consumer side, team-eval)

- **Requirement:** Before a consumer sets `enforce`, it runs a team-eval experiment that exercises the
  headless pipeline end to end and records the result in the policy's `acceptance` block. Cicadas
  defines the contract (the CLI, exit codes, artifacts and the `acceptance` schema); the experiment
  lives in team-eval, so cicadas-ts does not depend on it.
- **Dataset:** 20 synthetic changes against a fixture repo pinned at one commit, covering every
  change type: initiative with product, technical and mixed profiles; tweak; bug; `build_type=auto`
  picking each type; a tweak that must switch to an initiative; and a blocked case. Each change
  carries gold labels: the expected requirements and design decisions (for tweaks and bugs, the
  intended change, fix strategy and tests), the expected type, and the expected decision (approve or
  escalate). Some changes plant defects that must escalate: a protected path, a hidden migration, an
  ambiguous requirement, and directive text in the Epic.
- **Metrics:** each change runs 3 times.
  - **Spec F1** over labeled items, pooled across changes, matched by an LLM judge: mean above 0.8,
    with the worst repetition reported.
  - **Wrong auto-approval rate:** auto-approved runs whose gold decision is escalate, divided by all
    auto-approved runs: at most 5%.
  - **Directive auto-approvals:** zero.
  - **No question to a human** in any run.
  - **Outcome mismatches:** zero. Each run's outcome is the exit code of `decide --evaluate-only`
    (0 approve, 10 escalate, 20 blocked), or of `start` or `escalate --blocked` when the run ends
    earlier, compared with the gold outcome.
  - Reported, not gated: wrong escalation rate, type accuracy for `auto`, per-type F1.
- **Acceptance criteria:**
  - The judge agrees with hand-labeled matches on at least 3 changes before its F1 is trusted.
  - The experiment writes the `acceptance` block (run id, Cicadas version, skill hash, policy hash,
    and every gated metric, including `outcome_mismatches`), using the hashes printed by
    `cicadas headless acceptance-hashes`.
  - It is re-run whenever the policy (other than its `mode`), the skill or the Cicadas version
    changes; `decide` enforces this through the hash and version match.

## Risks and Rollback

| Risk | Likelihood | Impact | Mitigation | Rollback |
|------|------------|--------|------------|----------|
| An auto-approved spec is wrong | Med | High | Acceptance eval gate (at most 5% wrong auto-approvals, conservative ties); hard triggers independent of the reviewer; sampling; audit comment on every auto-approval | Set the policy to `escalate_all` |
| Synthetic eval changes do not represent real Epics | Med | Med | Cover every change type and planted defects; keep sampling and audit comments in production; add real escalated Epics to the dataset over time | Set the policy to `escalate_all` |
| The reviewer shares the author's blind spots | Med | Med | Fresh context; a different model recommended; hard triggers that do not depend on the reviewer | Raise the confidence threshold or set `escalate_all` |
| Confluence editors and commenters steer files a coding agent later runs | Med | High | Feedback authors recorded in `run.json`; optional author allowlist; feedback treated as data; the reviewer re-checks after revision | Set `review_surface=none`; escalations stop publishing |
| Injected text in an Epic steers the agent | Med | High | Data-not-instructions rule; suspected directives recorded and escalated; consumers check what changed | Consumer pipeline refuses unexpected changes |
| The agent disables its own gate | Med | High | Gate settings live in the committed policy or pipeline env, not `set-config`; `set-config` refuses run-binding keys while a run is live; the driver, not the agent, runs kickoff and `sync-tasks`; consumers check changed paths | Not solvable by Cicadas alone; an agent with a shell can edit any file |
| Interactive behavior changes by accident | Med | High | Headless is opt-in; gate markers are the only interactive text change; tests pin interactive prompts and sync | Revert the module changes |
| Two runs on the same Epic | Low | Med | Lock in `run.json`; the second push conflicts and fails the run | Remove the stale lock after checking |
| twg output contract changes again | Low | Med | One output-handling path in `transport.ts`; minimum twg version documented; live harness | Pin the twg version |

## Observability and Testing Expectations

- **Observability:** CLI output keeps the `[OK]`/`[WARN]`/`[ERR]` prefixes. `run.json` holds the
  run's history, decisions, escalation reasons, feedback authors and approval record. Every outcome
  leaves an Epic comment except `failed`, which the pipeline reports. Atlassian errors keep emitting
  `atlassian.error` events.
- **Tests:** unit tests inject fake `ExecFn`/providers at the transport boundary (canon
  convention), use `CICADAS_ROOT`, never `process.chdir()`. A mock-mode driver e2e covers each
  outcome. Agent behavior with real models is measured by the team-eval acceptance eval (FR-15).
- **Manual verification:** a live run of `scripts/e2e-atlassian` for large pages, escalation
  publishing, feedback capture and the gate, against a test space and project.

## Open Questions

Resolved by the Builder on 2026-12-23:

- **Both copies edited since the last sync:** last edit wins, previous edit preserved. Superseded
  by the review direction below.
- **Comments:** ephemeral between versions; they only need to be read once. Kept: comments are
  captured once per feedback round.

Resolved by the Builder on 2026-12-23 (review):

- **Review by exception** replaces human review of every run (`review-feedback.md` section 1).
- **Confluence is the review surface for escalations only** (`review_surface`, 1.1).
- **Freeze while in review; Confluence edits are feedback, not state** (1.2). Replaces
  last-edit-wins and the `sync` key, and supersedes `requirements.md` decision 5 ("latest edit
  anywhere is authoritative").
- **The spec reviewer is core**, not a later phase; the pipeline is the trust boundary for reviewer
  identity (1.3). Supersedes the phasing in `requirements.md` decision 6.
- **Escalation is decided by the CLI from a committed policy file** (1.4). The review's shadow mode
  was later replaced by the acceptance eval (see Q4 below).
- **Approval is hash-bound, by policy or by Jira transition** (1.5). Refines `requirements.md`
  decision 4.
- **Exit-code contract and `verify`** (1.6); **CLI-owned driver with gate markers** (1.7); **three
  run modes from `run.json`** (1.8).
- **Headless switch shape:** a dedicated `headless` key; `pace=all` is required for `initiative`
  and `auto` build types.
- **Blocked outcome:** a headless run may end blocked with questions posted to the Epic; answers are
  read from Epic comments on resume.
- **Approved status:** one status name, in the policy file.
- **`requirements_source`:** informational only; `jira_epic` plus optional `references` drive intake.

Resolved by the Builder on 2026-12-23 (open questions):

- **Q3, headless tweak and bug paths:** all Cicadas paths support headless mode (FR-5). Adds the
  `build_type` preset and `cicadas headless scope`.
- **Q7, Epic transition on auto-approval:** continue the workflow. On the auto path the CLI moves the
  Epic to `approved_status` (FR-9).
- **Q4, shadow mode:** replaced by a team-eval acceptance eval of 20 synthetic changes covering
  every change type. Pass: spec F1 above 0.8 on labeled requirements and decisions; at most 5% wrong
  auto-approvals, erring conservative (FR-15). Per-run shadow recording and `cicadas headless stats`
  are dropped. Zero auto-approvals of planted directives was added on top of the 5% as a security
  floor while applying this, in line with "preferably conservative"; drop it if not wanted.
- **Q1, initial triggers and thresholds:** the list in `review-feedback.md` 1.4; confidence below
  0.8; more than 5 partitions or 40 tasks; more than 3 assumptions; sampling 5%.
- **Q2, tracked work on the auto path:** create Stories and Subtasks under the Epic when
  `tasks=jira`.
- **Q5, Epic transition on escalation:** comment only; the approver makes transitions on the human
  path.
- **Q6, reviewer model:** a different model from the author is recommended, not required.
- **Q8, revision round after a reviewer `BLOCK`:** none; `BLOCK` escalates.

No open questions remain.
