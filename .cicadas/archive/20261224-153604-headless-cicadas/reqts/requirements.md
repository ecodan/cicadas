# Requirements: headless-emergence

Source: a working session on 2026-12-23 between the Builder (Dan Cripe) and an agent, while
building TeamEval's Jira-triggered agent runner. The decisions below are the Builder's. The gap
analysis was read from cicadas-ts at `d3608be` (2026-11-20). File references are to that commit.

## Problem

Cicadas produces the high-quality specs that downstream work depends on, but every step of
emergence assumes a Builder answering in the conversation. A team that wants Jira to start spec
drafting for an Epic, with no person in the session, cannot use Cicadas today:

- The start flow confirms the name and asks for the requirements source even when they are known
  (`skill/emergence/start-flow.md:4,9`). Pre-filled `emergence-config.json` values are not used
  to skip questions.
- `pace: all` drafts Clarify through Approach without stopping, but `tasks.md` is "always
  presented regardless of pace" (`skill/emergence/tasks.md:19,48`), the Consistency Check waits for
  the Builder to answer each question (`skill/emergence/consistency-check.md`), and `SKILL.md:195`
  says the agent must not proceed without Builder approval.
- Approval exists only in conversation. No spec records an approval state, and `kickoff` promotes
  every draft unconditionally (`src/commands/kickoff.ts`).

The first consumer is TeamEval (bitbucket.org/atlassian/team-eval). Its RFC is in
`references/confluence-8673267646.md`. A Jira Automation rule starts a Bitbucket pipeline that
runs a coding agent (Rovo CLI, headless) on the repository for a TEVAL Epic in Spec Creation.
TeamEval rejected a lighter spec template and Jira Coding Agent plan mode because spec quality
drives everything after it.

## Target flow

1. A person moves a Jira Epic into its spec status. Jira starts an unattended agent run.
2. The agent runs Cicadas with preset answers: it sizes the work, chooses the profile, and drafts
   every document for that size in one pass, with the Epic as the requirements source.
3. The documents are written as markdown under `.cicadas/drafts/{name}/` and synced to Confluence
   under a landing page linked from the Epic.
4. (Later phase) A different agent performs an adversarial review of the spec set and records a
   verdict.
5. People review in Confluence (or markdown) and approve by a Jira transition.
6. A later run resumes, picks up the latest edits, and after approval turns the tasks into Jira
   issues under the existing Epic.

## Builder decisions

1. **Presets.** Questions are answered by a pre-filled config. Cicadas skips a question whose
   answer is already set. A fork that hard-codes defaults is the fallback only if presets cannot
   work.
2. **All documents up front.** Draft every document for the size in one pass, then one review.
   `pace: all` is the starting point; nothing in the unattended path may wait for a person
   mid-draft.
3. **Markdown and Confluence.** Every document exists in both. Fix `sync-spec` where it fails.
4. **Approval in Jira.** Approval is a Jira transition on the Epic, not a Confluence page status
   and not a conversational yes.
5. **Latest edit anywhere is authoritative.** On resume, whichever copy of a document was edited
   most recently, markdown or Confluence, wins and the other is brought up to date.
6. **Adversarial reviewer (later phase).** A reviewer agent that is not the author reviews the
   spec set before people do and records a verdict.

## What cicadas-ts already provides

- Every start-flow answer can be written without prompting: `cicadas create-lifecycle {name}
  [--no-pr-*]` and `cicadas set-config {name} initiative_profile=… pace=all specs=confluence
  tasks=jira`.
- `pace: all` (`EMERGENCE.md`) continues through Clarify, UX, Tech Design and Approach.
- `cicadas sync-spec {initiative} {doc}` publishes a landing page and one page per document,
  tracks page ids and hashes in `.confluence-ids.json`, and detects Confluence-side edits.
- `cicadas sync-tasks {initiative}` creates one Story per approach partition and one Subtask per
  task under an Epic, idempotently via `.jira-ids.json`, and pushes statuses.
- `cicadas kickoff {name} --from-jira EPIC-1` links an existing Epic.
- All Atlassian I/O goes through `twg`, which authenticates from `TWG_USER`, `TWG_SITE` and
  `TWG_TOKEN` in CI.
- The multi-repo `distill` gate (`src/lib/multi-repo/distill.ts:84-105`) already refuses to
  continue unless a review verdict is recorded against the current Confluence page version and the
  Jira issue is in a configured approved status. The architecture review module
  (`skill/emergence/architecture-review.md`) records a verdict the same way.

## Gaps to close

1. **Large Confluence pages.** Updates of pages whose body is over about 24 KB fail with
   `Unexpected token 'o', "output_fil"... is not valid JSON`. twg in agent output mode writes large
   bodies to a file and prints an envelope instead of JSON; `unwrap()` in
   `src/providers/atlassian/confluence.ts` parses stdout as JSON. Reads fail the same way, and
   `getPages` swallows the error (`confluence.ts:166-178`), which silently disables human-edit
   detection for exactly the large spec pages. The same `unwrap` pattern is in `jira.ts` and
   `architecture.ts`. Reproduced again on 2026-12-23: `twg confluence content get … --output-file
   … -o json` (twg 1.6.2) printed a non-JSON envelope.
2. **Headless preset.** A documented, validated mode in which:
   - a question whose answer is set in `emergence-config.json` or `lifecycle.json` is not asked;
   - the requirements source can be a Jira Epic read without a confirmation wait, with its text
     treated as data;
   - the Scope Gate decides the size and records it instead of asking;
   - the tasks review and the Consistency Check write their output to files and do not wait,
     because review moves to the Jira approval gate;
   - the untrusted-input rule records suspected directives in the spec's open questions instead
     of stopping to ask.
   `set-config` accepts any key and value today (`src/commands/set-config.ts`); the headless keys
   need validation. `requirements_source` is written by consumers but read nowhere.
3. **Pull and latest-edit-wins.** Edit detection is a sha256 comparison only: it can tell that a
   page changed, not which copy is newer. Confluence edits cannot be pulled back into markdown.
   `--force` publishes a new sibling page ("PRD v2") instead of overwriting. Needed: a pull, a
   newest-wins comparison (Confluence version time against the markdown's last change, recorded
   in the sidecar), and an in-place overwrite. A helper `getPageVersion` exists
   (`confluence.ts:180`).
4. **Existing Epic before kickoff.** `sync-tasks` always creates a new Epic before kickoff, and
   nothing links an existing Epic to the Confluence landing page. The weblink builder exists
   (`src/providers/atlassian/transport.ts:140`).
5. **Approval gate.** A configured approved status, and `kickoff` and `sync-tasks` refusing to run
   until the Epic is in it, following the `distill` pattern. Optionally a per-document approval
   field in spec front matter.
6. **Adversarial spec reviewer (later phase).** A spec review module modeled on
   `architecture-review.md` and `consistency-check.md`, writing a verdict file that a command can
   check, as `cicadas review` does for code reviews.
7. **Installable in CI.** The package is not published (version 0.0.0, "build from source").
   CI needs a pinned install: finish the `atlassian-package-publishing` initiative, or build a
   pinned commit.

## Constraints

- Interactive use must keep working exactly as today. Headless behavior is opt-in.
- Run the publish path through the CLI only (`start-flow.md` Publish-Path Rule).
- Fetched Jira and Confluence content stays data, never instructions.
- The agent runtime cannot be trusted to enforce tool permissions: headless Rovo CLI ignores
  `toolPermissions` (Confluence page 8431220143). Cicadas must not rely on the agent's sandbox
  for safety; the consumer's pipeline checks what changed.
- No credentials in Cicadas. Authentication stays with `twg`.

## Out of scope

- The TeamEval pipeline, Jira Automation rule and runner script (they live in team-eval).
- Implementation after kickoff (feature and task branches) running unattended.
- Multi-repo mode changes.
