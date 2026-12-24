---
summary: "Adversarial review of the headless-emergence spec set (technical-brief, operator-experience, tech-design, approach, tasks) plus the Builder's redirection to review-by-exception: agent drafts locally, an independent reviewer and a deterministic policy auto-approve ~95% of runs, and only escalations publish to Confluence for human review. Lists verified defects, the new direction, and required changes per document."
phase: "review"
reviewer: "independent agent (not the author)"
reviewed_at: "2026-12-23"
reviewed_commit: "d3608be"
applies_to:
  - "technical-brief.md"
  - "operator-experience.md"
  - "tech-design.md"
  - "approach.md"
  - "tasks.md"
---

# Review feedback: headless-emergence

## How to use this document

You are the authoring agent for this initiative. Apply the changes below to the spec set.

- **Section 1 (Builder direction)** is a decision by the Builder. Treat it as confirmed input,
  with the same standing as `requirements.md`. Where it conflicts with `requirements.md`, this
  document wins; note the change in the technical brief's Open Questions as "Resolved by the
  Builder on 2026-12-23 (review)".
- **Section 2 (Defects)** are verified findings. Fix each one or record in the affected doc why it
  no longer applies under the new direction. Most of them are absorbed by Section 1.
- **Section 3 (Required changes per document)** is the checklist. Work through it doc by doc.
- **Section 4 (Open decisions)** must not be decided by you. Record each in the technical brief's
  Open Questions with the proposed default shown, owner Builder.
- Keep the existing Cicadas conventions: front matter, Progress checklists, `[OK]/[WARN]/[ERR]`
  output, fake transports at the boundary, `CICADAS_ROOT` in tests.
- Interactive Cicadas must still behave exactly as today. That constraint is unchanged.

All file references were checked against cicadas-ts `d3608be`. The spec set's own references
(`start-flow.md:4,9`, `tasks.md:19,48`, `SKILL.md:195`, `confluence.ts:166-180`,
`transport.ts:140`, `distill.ts:84-105`) are accurate. twg 1.6.2 supports `--output-summary none`,
`--include-metadata` (implies `--detail full --format md`) and `content comments list`. Whether
metadata includes a version timestamp is still unverified.

---

## 1. Builder direction: review by exception

The goal is an unattended run that only needs a person on catastrophic failure. Human review in
every run defeats that. The new model:

```
agent drafts locally
  → independent reviewer (separate invocation) writes a verdict
  → deterministic policy (CLI) decides
      ├─ auto-approve (~95%): stay local, kickoff, sync-tasks, audit comment on the Epic, exit 0
      └─ escalate (~5%): publish to Confluence, link the landing page from the Epic, post
         reasons and questions, freeze local, exit "needs review"
```

### 1.1 Confluence is the review surface for escalations only

- Add a key `review_surface` (`none` | `confluence`). Headless presets use `specs=local` plus
  `review_surface=confluence`. On the auto path nothing is written to Confluence.
- Interactive `specs=confluence` keeps today's behavior unchanged.

### 1.2 Freeze while in review; Confluence edits are feedback, not state

- While a run is in `needs_review`, the agent must not edit the local spec set. Only one side can
  change, so there is no "both copies changed" case.
- On resume, read (a) page comments and (b) the diff between the published body and the live body.
  Hand both to the agent as **feedback**. The agent applies it to the markdown. Never overwrite the
  markdown from Confluence.
- This replaces the last-edit-wins design (ADR-3b, ADR-5's pull half, superseded copies,
  edit-time comparison, mtime/commit-time rules). Drop those. Keep comment capture.
- After applying feedback, re-publish in place (no sibling page) so the reviewer sees the result.
  This in-place update is allowed only under `review_surface=confluence` in headless mode; ADR-3
  sibling behavior stays the default for interactive `specs=confluence`.

### 1.3 The spec reviewer is core, not a later phase

- FR-10 moves into this initiative. It replaces the human in most runs.
- The reviewer runs as a separate agent invocation with fresh context, started by the pipeline
  (not by the drafting agent). A different model is recommended, not required.
- Output: a verdict file (e.g. `spec-review.json`) with `verdict: PASS | PASS_WITH_NOTES | BLOCK`,
  `confidence` (0–1), structured findings with severity, and the spec-set hash it reviewed. Model
  the prose module on `skill/emergence/architecture-review.md`.
- Reviewer identity: Cicadas cannot authenticate agents. The trust boundary is the pipeline, which
  runs the reviewer as its own step. Record this as an accepted limitation, not a solved problem.

### 1.4 Escalation is decided by the CLI from a repo policy file

- New file `.cicadas/review-policy.json`, committed and code-reviewed. The drafting agent must not
  edit it, and commands read gate settings from it or from pipeline env vars, never from
  `set-config` (see defect D7).
- `cicadas headless decide {name}` evaluates the policy over structured inputs only: the reviewer
  verdict, `consistency-findings.md`, `decisions.md`, the approach partitions DAG and tech-design
  module list. No LLM judgment in this step.
- Proposed trigger set (see Section 4, decision Q1):
  - **Hard escalate:** reviewer BLOCK or confidence below threshold; unresolved consistency
    findings; suspected directive in fetched content; multi-repo signal; modules matching
    `protected_paths`; new dependency; schema or data migration; recorded assumptions above N;
    partitions or tasks above a size threshold.
  - **Blocked (not review):** the Epic is below a minimum information bar.
  - **Sampling:** randomly escalate a configured share of passing runs, to keep measuring
    auto-approval quality.
- **Shadow mode** is required for rollout: every run escalates, but `decide` records what it would
  have done. Auto-approval is switched on (policy flag) only after comparing shadow decisions with
  human outcomes. The 95% figure is a target to measure, not an assumption.

### 1.5 Approval is bound to content, two paths

- Run state lives in a new `run.json` in the draft (later active) folder: phase, step, outcome,
  spec-set hash, escalation reasons, approval record.
- The gate in `kickoff` and `sync-tasks` accepts either:
  - **auto:** reviewer PASS(\_WITH\_NOTES) and policy `auto_approve` for hash H; or
  - **human:** the Epic moved to the approved status after escalation, recorded for hash H.
- The gate refuses when the current spec-set hash is not H, and fails closed when the Epic status
  cannot be read. Follow `distill.ts`, which already binds the verdict to the page version
  (`distill.ts:96`).

### 1.6 Exit-code contract for the pipeline

| Exit | Outcome | Pipeline action |
|---|---|---|
| 0 | `approved` (auto) and kicked off | Done; audit comment already on the Epic |
| 10 | `needs_review` | Pages published and Epic commented; stop quietly |
| 20 | `blocked` | Questions posted to the Epic; stop quietly |
| 1 (or any other non-zero) | `failed` | Catastrophic: alert a person |

Catastrophic means: twg missing or unauthenticated, Epic unreadable, invalid or missing presets,
git persistence failed, run state corrupt, a required write failed after retry. `cicadas headless
verify {name}` derives the exit code from `run.json` plus file checks (every document for the
profile exists with completed Progress, `decisions.md` valid, required syncs succeeded). The
pipeline trusts `verify`, never the agent's narration.

### 1.7 A headless driver on the existing backbone, not per-module branches

- Keep drafts/active/registry/lifecycle/canon, templates, existing commands, the drafting modules
  and the consistency check.
- Add a CLI state machine: `cicadas headless start | next | check | decide | escalate | resume |
  verify`. The CLI owns control flow; the agent performs the drafting step `next` returns, and
  `check` validates the output before advancing.
- Add one runbook, `skill/headless/HEADLESS.md`, with the global rule: never ask; every question is
  resolved by a preset, a recorded decision, or `cicadas headless escalate`.
- Tag every interaction point in the existing modules with a standard marker, e.g.
  `[Builder gate: scope]`. `HEADLESS.md` maps each marker to its resolution, and
  `validate-skill` fails when a marker has no mapping. Interactive text is otherwise unchanged.
- This replaces Partition 5's "headless section in every module" approach.

### 1.8 Three run modes

`start` (draft → review → decide), `resume` after escalation (read feedback → revise → re-review →
wait for human approval or proceed if already approved for the current hash), and `resume` after
`blocked` (read answers from **Epic comments**, as the TeamEval RFC expects, then draft). The mode
comes from `run.json`, not from the agent's inference.

---

## 2. Defects in the current spec set

Severity: **B** = blocker, **M** = major, **m** = minor.

| ID | Sev | Finding | Evidence | Disposition under Section 1 |
|---|---|---|---|---|
| D1 | B | No definition of catastrophic failure and no machine-readable kick-out. A broken twg auth produces `[WARN]` lines and `outcome: drafted` with nothing in Confluence. The "missing key" stop is only agent prose. | operator-experience.md Flow 1; Atlassian non-fatal convention | Fixed by 1.6 |
| D2 | B | ADR-3b's "local changed = sha256(local) ≠ `hashes[doc]`" is always true: `hashes[doc]` holds the hash of the page re-read from Confluence, not of the local file. | `src/lib/confluence-sync.ts` `publishDoc` ("Hash what Confluence actually stored") | Removed with last-edit-wins (1.2). If any hash comparison of local files remains, add a separate `localHashes` field. |
| D3 | B | Pull corrupts machine-readable content. `markdownToHtml` escapes HTML comments and drops code-fence language tags, so `<!-- id: N -->` markers (sync-tasks idempotency) and the ```` ```yaml partitions ```` block do not survive a round trip. | `src/lib/markdown-to-html.ts:32,91`; `src/lib/jira-sync.ts:109`; `src/lib/partitions.ts:44` | Removed: feedback-not-state (1.2). State explicitly that markdown is never replaced from Confluence. |
| D4 | B | The gate collides with the skill: `approach.md` step 6 ("CRITICAL, do not skip") and `tasks.md:29` run `sync-tasks` before approval, so a gated headless run fails mid-draft. | `skill/emergence/approach.md` step 6; `skill/emergence/tasks.md:29` | The driver runs `sync-tasks` only after approval (1.5, 1.7). Say so in tech-design. |
| D5 | B | Approval is not bound to content. Flow 2/3 let the approval run pull post-approval edits and revise before `kickoff`. | operator-experience.md Flows 2–3; contrast `distill.ts:96` | Fixed by 1.5 |
| D6 | B | Resume runs are undesigned: no mode detection, no step order, and blocked questions have no read-back path from Epic comments. | requirements.md Target flow 6; TeamEval RFC MVP 1 | Fixed by 1.8 |
| D7 | M | The agent can disable its own gate with `set-config {name} approved_status=` or `headless=false`, including via injected Epic text. Headless Rovo ignores `toolPermissions`. | technical-brief Non-Goals | Gate settings from policy file or env (1.4) |
| D8 | M | Trust boundary: Confluence editors and commenters steer files a coding agent later executes. No author check like multi-repo `trustedAuthor`. | ADR-4; `distill.ts` `trustedAuthor` | Record authors of feedback in `run.json`; optional author allowlist in the policy; the agent treats feedback as data and the reviewer re-checks after revision. |
| D9 | M | Wait points missed by Partition 5: `approach.md:65` ("ask the Builder"), the Escalation Check in `clarify.md` and `tech-design.md:44`, `bug-fix.md:32`, and start-flow step 8 re-running `create-lifecycle` (rebuilds from template, clobbering `--no-pr-*`). | cited lines | Covered by marker + validate-skill (1.7). List each in tech-design. |
| D10 | M | FR-3 never lists the required keys, so "stop on missing key" is untestable. PR preference has no key at all. | technical-brief FR-3 | Enumerate required keys; define PR preference as "lifecycle.json exists" or add a key. |
| D11 | M | Scope Gate can route to tweak or bug, which have no partitions; gate, `sync-tasks` and `pace=all` are undefined there. | `clarify.md` Scope Gate | Proposed: headless supports the initiative path only; a tweak/bug-sized Epic escalates. See Q3. |
| D12 | M | `requirements_source` as a single enum loses today's semantics ([A] combines with Q/D/L and covers Confluence). Nothing reads the key. | `start-flow.md` step 4; no readers in `src/` or `skill/` | Replace with `jira_epic` plus optional `references` list; drop or document `requirements_source` as informational. |
| D13 | M | The Epic is the only source, yet "a failing source never blocks" still applies. An unreadable Epic must be fatal. | `start-flow.md` step 4; `clarify.md:42` | Fatal in headless (1.6). |
| D14 | M | A mock-mode e2e cannot show "issues no Builder prompt"; the skill is prose run by an LLM. | approach.md Partition 5 AC | Add an agent-in-the-loop eval where any question to a human fails the run; keep mock e2e for the CLI state machine. |
| D15 | M | No persistence or concurrency story: who commits drafts between runs, on which branch, and what stops two runs on the same Epic. | — | Define in tech-design: commit point per step, branch, and a lock in `run.json` (refuse a second `start` while one is live). |
| D16 | m | Task 45 strips front matter on every push, including under the default guard policy, changing interactive behavior. | tasks.md id 45 | Scope to headless review publishing, or document as an intentional fix with Builder sign-off. |
| D17 | m | Gate must fail closed on a status read failure; `getIssues` swallows errors and `kickoff --from-jira` continues past a failed read. | `jira.ts:108`; `kickoff.ts:103-108` | Covered by 1.5 |
| D18 | m | Three sources for the Epic key (`jira_epic`, `.jira-ids.json` `epicKey`, registry `jira_key`) with no precedence. | `sync-tasks.ts:118` | State precedence; prefer writing `.jira-ids.json` from `jira_epic` so existing code paths just work. |
| D19 | m | Cross-key validation must run on the merged config, or setting `headless=true` and `pace=all` in separate calls fails. | tech-design Data Models | State it. |
| D20 | m | Exit codes unspecified for skipped unreadable pages. `comments/{doc}-v{version}.md` overwrites if captured twice. | — | Specify; add a timestamp or skip if present. |
| D21 | m | approach.md text says Partition 5 "starts after 2" but the DAG makes it depend on 3 and 4. RFC names AOF as candidate runtime; requirements.md says Bitbucket pipeline plus Rovo CLI. | approach.md Sequencing; RFC | Reconcile. Cicadas should not depend on which runtime. |

---

## 3. Required changes per document

### technical-brief.md

- [ ] Problem/Goals: restate the goal as unattended by default, human review by exception, kick-out
      only on catastrophic failure. Add the ~95% target and that it is measured via shadow mode.
- [ ] Goals: replace "Latest edit wins" with "review by exception" (1.1–1.2). Promote the spec
      reviewer from later phase to a goal.
- [ ] Non-Goals: remove "spec review deferred". Add "bidirectional sync of Confluence edits into
      markdown" as a non-goal.
- [ ] Affected Modules: add `src/commands/headless.ts` (or a command group), `src/lib/run-state.ts`,
      `src/lib/review-policy.ts`, `skill/headless/HEADLESS.md`, `skill/emergence/spec-review.md`.
      Reduce the `confluence-sync.ts` scope.
- [ ] Success Criteria: add the exit-code contract; shadow-mode metrics recorded; gate binds to
      hash; a broken twg in a run yields exit 1, not 0.
- [ ] Functional requirements:
  - Rewrite FR-7 as "Escalation publish and feedback" (1.1–1.2).
  - Promote FR-10 to core with 1.3's verdict shape and hash binding.
  - Add FR-11 review policy and `decide` (1.4), FR-12 run state and modes (1.5, 1.8), FR-13
    exit-code contract and `verify` (1.6), FR-14 headless driver and gate markers (1.7).
  - FR-3: enumerate required keys (D10). FR-4: unreadable Epic is fatal (D13); Epic comments are
    the answer channel for blocked runs (D6).
  - FR-9: two approval paths, hash-bound, fail closed, settings not writable by `set-config`
    (D5, D7, D17).
- [ ] Risks: add "auto-approved spec is wrong" (mitigations: hard triggers, sampling, audit comment,
      shadow calibration); "reviewer shares the author's blind spots" (fresh context, different
      model, hard triggers independent of the reviewer); trust boundary (D8).
- [ ] Open Questions: mark the 1.x items resolved by the Builder; add Section 4's questions.

### operator-experience.md

- [ ] Flows: rewrite as (1) preset and start, (2a) auto-approved, (2b) escalated review in
      Confluence, (2c) blocked and answered in Epic comments, (3) resume after human approval.
- [ ] Surfaces: add `cicadas headless …` commands, `review-policy.json`, `run.json`,
      `spec-review.json`, the Epic audit comment and escalation comment formats.
- [ ] States: add one row per exit code and the operator-visible copy for each. Replace the
      "both changed / pulled from Confluence" rows with "feedback captured" rows.
- [ ] Copy: define the Epic audit comment (auto path: verdict, hash, link to the files in the repo)
      and the escalation comment (reasons from `decide`, questions, landing page link).
- [ ] Remove `sync=last-edit-wins` from the Flow 1 preset line; add `review_surface=confluence`;
      remove `approved_status` from `set-config` (it moves to the policy file).

### tech-design.md

- [ ] Replace ADR-3b with an ADR for review-by-exception: freeze during review, feedback not state,
      in-place republish only under headless review. Keep ADR-3 siblings as the interactive default.
- [ ] Narrow ADR-5 to "push strips front matter during headless review publishing" (D16).
- [ ] Add ADRs: CLI-owned control flow and `run.json` (1.7); deterministic policy `decide` (1.4);
      hash-bound dual approval (1.5); exit-code contract (1.6); reviewer as a separate pipeline
      step (1.3); gate markers with `validate-skill` enforcement (1.7).
- [ ] ADR-7 (blocked): keep; add the Epic-comment read-back on resume.
- [ ] Data models: `run.json`, `review-policy.json`, `spec-review.json` schemas; spec-set hash
      definition (which files, front matter included or not, ordering).
- [ ] Interfaces: the `cicadas headless` subcommands with arguments, outputs and exit codes.
- [ ] State where `sync-tasks` runs: only after approval, from the driver (D4). Headless never
      runs `approach.md` step 6 or the `tasks.md:29` guard check.
- [ ] Persistence and concurrency: commit points, branch, lock (D15). Epic key precedence (D18).
- [ ] List every interaction point found (D9) and its headless resolution.
- [ ] Testing: an agent-in-the-loop eval for "no human prompt" (D14) in addition to mock e2e.

### approach.md

- [ ] Re-partition. Suggested:
  1. `feat/twg-output-safety`: unchanged.
  2. `feat/initiative-config`: plus `review_surface`; minus `approved_status` and `sync`.
  3. `feat/run-state-driver`: `run.json`, `cicadas headless start/next/check/verify`, exit codes,
     lock.
  4. `feat/spec-review-policy`: reviewer module, verdict file, `review-policy.json`, `decide`,
     shadow mode, sampling.
  5. `feat/approval-gate`: hash-bound dual approval in `kickoff`/`sync-tasks`, Epic binding,
     audit and escalation comments, fail closed.
  6. `feat/escalation-publish`: publish on escalate, freeze, comment and diff capture, in-place
     republish, landing page weblink.
  7. `feat/headless-runbook`: `HEADLESS.md`, gate markers across modules, `validate-skill` rule,
     agent-in-the-loop eval, README.
- [ ] Update the DAG and Sequencing to match; fix the "starts after 2" inconsistency (D21).
- [ ] Remove "Spec review is a follow-on initiative" from Strategy and Alternatives. Add
      "bidirectional last-edit-wins sync" to Alternatives Considered as rejected, with the reason
      (D2, D3, complexity not needed when review is the exception).

### tasks.md

- [ ] Regenerate from the new approach. Keep the twg-output-safety tasks (ids 1–10) as they are.
- [ ] Drop tasks tied to last-edit-wins (ids 40–50) except comment capture and in-place update,
      re-scoped to escalation publishing.
- [ ] Add a shadow-mode task and a calibration task: run N real Epics in shadow mode and compare
      `decide` with human outcomes before enabling auto-approval.
- [ ] Remove the follow-on initiative task (id 101).

---

## 4. Open decisions for the Builder (record, do not decide)

| ID | Question | Proposed default |
|---|---|---|
| Q1 | Initial hard-escalation triggers and thresholds | The list in 1.4; confidence < 0.8; > 5 partitions or > 40 tasks; assumptions > 3; sampling 5% |
| Q2 | Does the auto path create Jira Stories and Subtasks under the Epic, or stop at kickoff? | Create them; TeamEval's RFC expects tracked work |
| Q3 | Headless support for tweak and bug paths | Not in this initiative; a tweak/bug-sized Epic escalates |
| Q4 | Shadow-mode exit criteria before enabling auto-approval | 20 runs, zero auto-approvals a human would have rejected for a blocking reason |
| Q5 | Does the agent transition the Epic on escalation (e.g. to an "In Review" status), or only comment? | Comment only; transitions stay human |
| Q6 | Is the reviewer required to be a different model from the author? | Recommended, not required |
