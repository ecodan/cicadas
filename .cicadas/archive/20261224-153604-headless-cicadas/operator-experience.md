---
summary: "The agent-facing surface of headless Cicadas: nine `cicadas headless` subcommands that every emit a stable `--json` object and a fixed exit-code contract (0 ok/approved, 3 check failed and retryable, 10 needs review, 20 blocked, 1 failed); a run folder of plain files (run.json, decisions.md, spec-review.json, escalation.md, feedback/, questions.md, answers.md) that is the only channel between roles; and HEADLESS.md, the one runbook that tells a drafting agent never to ask. Flows cover the orchestrator, drafting agent, reviewer, approver role, resume after feedback, resume after blocked, catastrophic failure and the maintainer. There are no human actors; any role can be filled by any agent or process."
phase: "ux"
when_to_load:
  - "When implementing or reviewing headless commands, their output and exit codes, run-folder files, HEADLESS.md, or gate markers."
  - "When Tech Design needs the agent-facing contract for the driver."
depends_on:
  - "technical-brief.md"
modules:
  - "src/cicadas/scripts/headless.py and cicadas.py headless subcommands"
  - "src/cicadas/headless/HEADLESS.md; src/cicadas/emergence/*.md (gate markers); spec-review.md"
  - ".cicadas/drafts|active/{name}/ run folder files; .cicadas/review-policy.json"
index:
  operator_goals: "## Operator Goals and Constraints"
  surfaces: "## Affected Surfaces"
  flows: "## Operator Flows"
  states: "## States and Feedback"
  copy: "## Copy and Message Guidelines"
  accessibility: "## Accessibility and Readability"
next_section: "Complete; awaiting Builder review"
---

# Operator Experience: headless-cicadas

## Progress

- [x] Operator Goals and Constraints
- [x] Affected Surfaces
- [x] Operator Flows
- [x] States and Feedback
- [x] Copy and Message Guidelines
- [x] Accessibility and Readability

## Operator Goals and Constraints

**Primary goal:** An agent in any role can do its part of a headless run knowing only the exit code, one
JSON object per command and a handful of files, and never needs a conversational counterpart to decide
what to do next.

**Roles** (any agent, script or process may fill one; Cicadas models roles, not people):
orchestrator, drafting agent, reviewer agent, approver role, maintainer agent.

**Constraints:**
- **Files and exit codes are the only channel.** Roles do not talk to each other. Every handoff is a
  file in the run folder or a command's exit code and JSON.
- **Never ask.** The drafting agent resolves every question by a preset, a recorded decision in
  `decisions.md`, or `headless escalate`/blocked. `HEADLESS.md` states this once, at the top.
- **Interactive text unchanged.** Headless behavior is reached only through `cicadas headless` and the
  `headless: true` preset. Interactive module text differs only by `[Builder gate: {id}]` markers.
- **Stable for scripting.** Exit codes, JSON field names, reason codes and file names are a contract.
  Human-readable lines may change wording; `--json` output may add fields but not rename or remove them.
- **Quiet by default for the agent's context.** Commands print what the next actor needs, not
  narration. Large content lives in files, and output points to the path.
- **Authority is not authentication.** `--by` identities and the policy are guardrails. Cicadas cannot
  verify which agent ran a command; the orchestrator is the trust boundary (documented in `HEADLESS.md`).

## Affected Surfaces

### Commands

All subcommands accept `--json` (print one JSON object on stdout; human lines go to stderr) and take the
initiative name as the first argument. Registered in `command_registry.py`; run as
`python {cicadas-dir}/scripts/cicadas.py headless <sub> {name} ...`.

| Command | Caller | Purpose | Notable outputs |
|---------|--------|---------|-----------------|
| `headless start {name}` | orchestrator | Validate presets, read the source, create `run.json` and the lock, size the work. | `run_id`, `build_type`, `documents[]`, first `step` (`intake`); exit 0, 1 if catastrophic |
| `headless next {name}` | drafting agent | Return the single step to perform now. `--role reviewer` returns the hash and file list to review. | `step`, `document`, `template`, `instructions` (module path), `inputs[]`, `output_path`, `checks[]` |
| `headless check {name}` | drafting agent | Validate the step's output and advance. Refuses spec changes while `needs_review`. | `ok`, `failures[]` (rule, path, message), `next_step`; exit 0 or 3 |
| `headless scope {name} --type T --reason "…"` | drafting agent | Record the build type under `build_type=auto` (or `needs initiative`). | `build_type`, `restarted` |
| `headless decide {name}` | orchestrator | Apply the policy to verdict and structured inputs. `--evaluate-only` records nothing. | `decision` (`auto_approve`/`escalate`/`blocked`), `reasons[]`, `spec_set_hash`; exit 0, 10, 20 |
| `headless escalate {name} --reason "…"` | drafting agent or orchestrator | Force an escalation or `--blocked`; writes `escalation.md` or `questions.md`; freezes the specs. | `outcome`, `path`; exit 10 or 20 |
| `headless resume {name}` | orchestrator | Continue from `run.json`: apply feedback, read answers, or finish an approved run. | `mode`, `next_step`; exit 0, 10, 20 |
| `headless approve {name} [--by ID]` | approver role | Record approval for the current hash. `--by` optional unless an allowlist is configured. | `approved_hash`, `by`; exit 0, 1 |
| `headless configure {name} key=value ...` | orchestrator | Validated writer for the preset keys; refuses policy-owned keys. | `written[]`; exit 0, 1 |
| `headless acceptance-hashes` | harness, orchestrator | Print the policy, skill and engine hashes the `acceptance` record is tied to. | `policy_hash`, `skill_hash`, `engine_hash` |
| `headless verify {name}` | orchestrator | Derive the final outcome from `run.json` plus file checks. Exit 1 `run_incomplete` for unfinished or abandoned runs. | `outcome`, `exit_code`, `failures[]` |

Existing commands change as follows: `kickoff` refuses a headless run without an approval for the current
spec-set hash; `status` adds a `Headless:` line; `archive` keeps the run artifacts; `create-lifecycle`
does not overwrite an existing `lifecycle.json` when `headless` is set; `validate-skill` checks gate
markers.

### Files (the run folder, `.cicadas/drafts|active/{name}/`)

| File | Written by | Read by | Contents |
|------|-----------|---------|----------|
| `emergence-config.json` | orchestrator | all | Presets: `headless`, `build_type`, `pace`, `initiative_profile`, `requirements`, `references` |
| `lifecycle.json` | orchestrator | driver | PR preference; never rebuilt in headless mode |
| `run.json` | driver only | all | Phase, step, outcome, mode, spec-set hash, reasons, feedback rounds, approval record, lock |
| `decisions.md` | drafting agent | `decide`, reviewer | Assumptions, scope decisions, suspected directives; one entry per decision with rationale |
| `consistency-findings.md` | drafting agent | `decide`, reviewer | Output of the Consistency Check; unresolved items are flagged |
| `spec-review.json` | reviewer agent | `decide`, `verify` | `verdict`, `confidence`, `findings[]`, `spec_set_hash` |
| `escalation.md` | driver | approver role | Reasons from `decide`, open questions, the hash under review |
| `feedback/round-N/*.md` | approver role | drafting agent | Instructions to revise; each round is a new folder |
| `intake.json` | drafting agent (intake step) | `check`, `decide` | Result of applying the `requirements-intake` rubric to the source: per-criterion pass/fail and questions for each failed criterion |
| `questions.md` / `answers.md` | driver / answering role | drafting agent | Blocked questions and their answers |
| `prd/technical-brief, operator-experience/ux, tech-design, approach, tasks` (or tweaklet/buglet) | drafting agent | all | The specs themselves |

Policy and instructions:

| Surface | Change | Compatibility Notes |
|---------|--------|---------------------|
| `.cicadas/review-policy.json` | New, committed | Contains mode, thresholds, `protected_paths`, sampling rate, optional `approvers[]`, and the `acceptance` record. Not writable through `set-config` |
| Global config (for example `~/.cicadas/config.json`) | New, optional | May define `approvers[]`; if either global config or policy defines one, `--by` becomes required. Repo policy wins when both exist |
| `src/cicadas/headless/HEADLESS.md` | New | The only runbook a headless drafting agent needs; maps every gate marker |
| `src/cicadas/emergence/spec-review.md` | New | The reviewer's instructions |
| `src/cicadas/rubrics/{type}.md` | New | One rubric per document type; `next` returns the path, `check` and findings cite criterion ids |
| `src/cicadas/emergence/*.md` | Markers only | `[Builder gate: {id}]` at each interaction point |
| `src/cicadas/templates/` | New files | `decisions.md`, `consistency-findings.md`, `review-policy.json` |

## Operator Flows

### Flow 1: Orchestrator runs a routine request, auto-approved (policy `enforce`)

1. Orchestrator writes presets (`set-config`) and the requirements file; policy is committed.
2. `headless start {name} --json` → exit 0, first step returned. `run.json` phase `drafting`.
3. Orchestrator starts a drafting agent with one instruction: "Read HEADLESS.md and drive
   `cicadas headless next/check` for {name} until `next` says `drafting_complete`."
4. Drafting agent completes the loop (Flow 2).
5. Orchestrator starts a **separate** reviewer agent: "Follow `spec-review.md` for {name}." (Flow 3)
6. `headless decide {name} --json` → `auto_approve`, exit 0. The driver records the approval for hash H
   and runs `kickoff`.
7. `headless verify {name}` → exit 0, `outcome: approved`. Orchestrator reports done from the exit code.

**Alternate path:** `decide` returns `escalate` (exit 10) or `blocked` (exit 20); see Flows 4 and 6. Any
catastrophic failure exits 1 at the step it occurs (Flow 7).

### Flow 1b: The same loop for every initiative type

The commands, exit codes and files are identical for all types. Only the document list differs, and
`next` returns the right one for the run's `build_type` and `initiative_profile`:

| Type | `next` steps, in order | Final spec files |
|------|------------------------|------------------|
| Product initiative | intake → prd → ux → tech-design → approach → tasks → consistency | `prd.md`, `ux.md`, `tech-design.md`, `approach.md`, `tasks.md` |
| Technical initiative | intake → technical-brief → operator-experience (or N/A) → tech-design → approach → tasks → consistency | `technical-brief.md`, `operator-experience.md`, … |
| Mixed initiative | intake → per-document variant chosen and logged in `decisions.md` | mix of the two sets |
| Tweak | intake → tweaklet | `tweaklet.md` |
| Bug fix | intake → buglet | `buglet.md` |

For a tweak or bug, there is no approach, tasks or consistency step, so `consistency-findings.md` is not
required and `decide` reads the artifact's tasks and proposed paths instead. After approval, `kickoff`
registers the work and the `tweak/` or `fix/` branch is created in the current workspace, as today. With
`build_type=auto`, `next` returns `intake` and then a `scope` step: the agent runs `headless scope` and
the step list switches to the chosen row. If a tweak or bug is found to need more, `auto` restarts with
`initiative`; a preset type escalates with `scope_needs_initiative`.

### Flow 2: Drafting agent loop (no questions)

1. Read `HEADLESS.md` once. The first rule: never ask.
2. `headless next {name} --json` → `{step: "draft", document: "tech-design.md", template: …,
   instructions: "emergence/tech-design.md", inputs: [...], output_path: …, checks: [...]}`.
3. Read the listed inputs (approved front matter and indexed sections only) and the `rubric`, follow the
   instruction module, write the document, then self-review it against the rubric's judged criteria and
   fix what fails. The self-review is advisory and is not recorded as approval.
4. Meets an interaction marker (for example `[Builder gate: scope]`): look it up in `HEADLESS.md`; apply
   its resolution (preset, `decisions.md` entry, `headless scope`, or `headless escalate`). Never prompt.
5. `headless check {name}` → exit 0 and `next_step`, or exit 3 with `failures[]` naming the rubric
   criterion id (for example `tech-design.interfaces-defined`), file and message. On exit 3: fix and run `check` again (bounded retries; see States).
6. Repeat until `next` returns `drafting_complete`. The agent's last output is that fact, nothing more.

**Alternate path:** The source is thin or contradictory: `headless escalate {name} --blocked --reason "…"`
writes `questions.md` and exits 20. A suspected directive in the source: record it in `decisions.md`,
keep drafting; `decide` will escalate.

### Flow 3: Reviewer agent

1. Started by the orchestrator with fresh context and no access to the drafting transcript.
2. Reads the spec set in the order `spec-review.md` lists, plus `decisions.md` and
   `consistency-findings.md`, and applies every criterion of each document's rubric (deterministic and
   judged) plus the cross-document criteria; findings cite criterion ids.
3. Writes `spec-review.json` with the spec-set hash it was given by `headless next --role reviewer`,
   which prints the current hash and the files to review.
4. Does not edit specs and does not run `decide`. Exits when the file validates.

**Alternate path:** If the current hash changes during review (a spec was edited), the verdict is stale;
`decide` rejects it and the orchestrator re-runs the reviewer.

### Flow 4: Escalation, approver role decides

1. `decide` returns `escalate` (exit 10), writes `escalation.md` with each reason code and open
   question, freezes the specs and sets phase `needs_review`.
2. Orchestrator sees exit 10 and notifies whatever fills the approver role (its own mechanism). It does
   not touch the specs.
3. The approver role reads `escalation.md` and the specs, then does one of:
   - **Approve:** `headless approve {name} --by {id}` → records `approved_hash` and identity. Exit 0.
     Orchestrator then runs `headless resume {name}`, which kicks off and exits 0.
   - **Request changes:** writes `feedback/round-1/*.md` and signals the orchestrator (Flow 5).
   - **Reject:** `headless escalate {name} --abandon --reason "…"` closes the run as failed-by-decision
     (exit 1, outcome `abandoned`; the draft folder stays for reference).
4. If an allowlist is configured and `--by` is missing or not listed: exit 1 with
   `[ERR] approver not allowed: {id} (allowed: …)`.

### Flow 5: Resume after feedback

1. Orchestrator runs `headless resume {name}`. Mode `feedback` is chosen from `run.json`. Exit 0, phase
   `revising`, step `revise`.
2. Drafting agent runs `next` → `revise` step listing `feedback/round-1/*.md` as inputs; edits the
   specs; runs `check`. Spec edits are allowed again for this phase.
3. Orchestrator starts a fresh reviewer (Flow 3), then runs `decide`. Because the run already escalated,
   `decide` returns `escalate` with reason `previously escalated; approval required`, exit 10.
4. The approver role approves (Flow 4) or sends round 2.

### Flow 6: Blocked and answered

1. The `intake` step's `check` (a failed blocking criterion in `intake.json`), or the drafting agent via
   `escalate --blocked`, ends the run `blocked`: `questions.md` lists numbered questions; exit 20.
2. Orchestrator routes the questions to whatever can answer them, which writes `answers.md` using the
   same numbering.
3. `headless resume {name}` → mode `blocked`, answers copied to `feedback/round-N/answers.md`, drafting
   continues from `next`. If `answers.md` is absent: exit 20 again, no state change.

### Flow 7: Catastrophic failure

1. A command meets a catastrophic condition (missing preset, unreadable source, corrupt `run.json`, git
   write failed after retry, `check` rule failing on an approved run).
2. It exits 1 with `[ERR] {reason_code}: {message}` and `fix:` line, writes `outcome: failed` and the
   reason to `run.json` if it can, and emits `headless.failed`.
3. Orchestrator treats exit 1 as the only "alert" outcome. `verify` repeats the same exit code
   deterministically, even if the agent claims success.

### Flow 8: Maintainer agent changes the skill

1. Adds a question or prompt to an emergence module and tags it `[Builder gate: new-id]`.
2. `validate-skill` fails: `[ERR] gate marker new-id has no mapping in HEADLESS.md`.
3. Adds the resolution to `HEADLESS.md`; `validate-skill` passes.
4. Because skill text changed, the policy's `acceptance` record is stale. In `enforce` mode `decide`
   escalates with `auto-approval not accepted for this policy, skill and Cicadas version` until the
   evals are re-run (`evals/headless` command writes a new record).

## States and Feedback

### Run phases and outcomes

| State | Trigger | Operator Sees |
|-------|---------|---------------|
| **Configured** | Presets written, no run yet | `start` not yet called; `status` shows nothing for headless |
| **Drafting** | `start` ok | exit 0; `Headless: drafting (in progress)` in `status`; `next` returns steps |
| **Check failed (retryable)** | `check` rule violated | exit 3; `failures[]` with rule, file, message; retry count in `run.json`; after 3 consecutive failures on one step the driver escalates with reason `check_retries_exhausted` (exit 10) |
| **Reviewing** | `drafting_complete` | `next --role reviewer` returns hash and file list; waiting for `spec-review.json` |
| **Approved** | `decide` auto_approve, or `approve` | exit 0; approval record with hash, path (`auto`/`human`), identity if given; then kickoff |
| **Needs review** | `decide` escalate, or `escalate` | exit 10; `escalation.md`; specs frozen; `Headless: needs_review` |
| **Revising** | `resume` with feedback | exit 0; `next` returns `revise` |
| **Blocked** | failed intake rubric, or `escalate --blocked` | exit 20; `questions.md` |
| **Failed** | any catastrophic condition | exit 1; `[ERR] code: message` plus `fix:`; `headless.failed` event |
| **Abandoned** | approver rejects | exit 1 on that command; outcome `abandoned`; folder kept |
| **Kicked off** | approved and `kickoff` ran | `verify` exit 0; initiative registered; run folder moved to `active/` |

### Exit-code contract

| Exit | Meaning | Emitted by |
|------|---------|-----------|
| 0 | Success / approved and kicked off / step accepted | all |
| 1 | Failed (catastrophic) or invalid use | all |
| 3 | Step output failed `check`; fix and retry | `check` |
| 10 | Needs review | `decide`, `escalate`, `resume`, `verify` |
| 20 | Blocked on answers | `check`, `escalate`, `resume`, `verify` |

Exit codes 2 and 4 to 9 and 11 to 19 are reserved. Any other non-zero is treated as failed.

### Reason codes (stable)

Used in `reasons[]`, `escalation.md` and events. Initial set: `reviewer_block`, `low_confidence`,
`unresolved_findings`, `suspected_directive`, `protected_path`, `new_dependency`, `migration`,
`too_many_assumptions`, `too_large`, `module_overlap`, `previously_escalated`, `sampled`,
`policy_escalate_all`, `acceptance_missing_or_stale`, `scope_needs_initiative`,
`check_retries_exhausted`, `missing_verdict`, `stale_verdict`, `intake_incomplete`, `source_changed`.

Error codes (printed on `[ERR]` lines, stable): `run_incomplete` (`verify` on an unfinished or abandoned run), `malformed_verdict`, `approval_required`, `hash_mismatch`, `state_unreadable`,
`spec_frozen_modified`, `git_dirty`, `approver_not_allowed`, `missing_preset`, `source_unreadable`,
`not_implemented`.

### Events

`headless.started`, `.step`, `.checked`, `.reviewed`, `.decided`, `.escalated`, `.resumed`, `.approved`,
`.abandoned`, `.failed`, each with `run_id`, `phase`, and relevant `data` (hash, reasons, identity).
Readable with `get-events --initiative {name} --type headless`.

### Example `--json` outputs

```json
// headless next
{"ok": true, "step": "draft", "document": "tech-design.md",
 "template": "templates/tech-design.md", "instructions": "emergence/tech-design.md",
 "inputs": ["technical-brief.md", "operator-experience.md"],
 "output_path": ".cicadas/drafts/headless-cicadas/tech-design.md",
 "rubric": "rubrics/tech-design.md",
 "checks": ["tech-design.front-matter", "tech-design.progress-complete", "tech-design.no-placeholders"]}

// headless decide (escalated)
{"ok": true, "decision": "escalate", "exit_code": 10,
 "spec_set_hash": "sha256:9f2c…",
 "reasons": [{"code": "protected_path", "detail": "modules touch src/billing/"},
             {"code": "policy_escalate_all", "detail": "mode escalate_all"}],
 "escalation": ".cicadas/drafts/headless-cicadas/escalation.md"}
```

## Copy and Message Guidelines

- **One prefix, one line, one fix.** `[OK]`, `[WARN]`, `[ERR]` as today. An error line is
  `[ERR] {reason_code}: {what failed}` followed by `fix: {exact command or file to change}`.
- **Name the thing.** Messages include the initiative, document, key or hash involved, never "something
  went wrong". Hash mismatch: `[ERR] hash_mismatch: approved sha256:ab12… but current sha256:cd34…`.
- **Phrases that never change** (scripts and policy tests match them): `policy escalates all runs`,
  `previously escalated; approval required`, `auto-approval not accepted for this policy, skill and
  Cicadas version`, `scope: needs initiative`.
- **No imperative to ask.** No output tells an agent to "ask the Builder". Where interactive Cicadas says
  that, headless output names the resolution instead (`record in decisions.md` or
  `run headless escalate`).
- **No narration requests.** The drafting agent's final message is not parsed. `HEADLESS.md` tells it
  to print the last `next` result and stop.
- **Avoid hedging words** in reason text (`maybe`, `possibly`); the policy is deterministic and its
  reasons should read that way.
- **`HEADLESS.md` voice:** second person, imperative, short. Rules are numbered, each with a one-line
  reason, so an agent can apply one without reading the rest.

## Accessibility and Readability

- **Terminal readability:** Plain text only; no color dependence, no spinners or cursor control.
  Lines under 100 characters where practical; long lists go to files.
- **Editor readability:** Run-folder files are markdown with stable headings, or JSON with sorted keys
  and two-space indent, so diffs in commits stay small and reviewable.
- **Machine readability:** `--json` on every subcommand gives exactly one object on stdout (human lines
  on stderr). Fields: `ok`, plus command-specific keys; errors add `code`, `message`, `fix`. Schemas for
  `run.json`, `spec-review.json` and `review-policy.json` are versioned (`schema_version`) so tools can
  detect changes. Hashes are prefixed `sha256:`. Timestamps are ISO 8601 UTC.
- **Context economy for agents:** `next` returns paths and indexed section keys, not document bodies;
  agents load only what the step needs, consistent with Cicadas's file-backed context resets.
