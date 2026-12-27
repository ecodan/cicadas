---
summary: "Four partitions: reviewer rules and the record-based gate first; then local findings; then cleanup; then the review command and setting."
phase: "approach"
when_to_load:
  - "When starting a feature branch or checking partition scope, order and acceptance criteria."
depends_on:
  - "technical-brief.md"
  - "tech-design.md"
modules:
  - "src/cicadas"
  - ".cicadas/archive"
index:
  strategy: "## Strategy"
  partitions: "## Partitions (Feature Branches)"
  sequencing: "## Sequencing"
  migrations_compat: "## Migrations & Compat"
  risks: "## Risks & Mitigations"
  alternatives: "## Alternatives Considered"
next_section: "Strategy"
---

# Approach: independent-review

## Strategy

Ship the fix first, then keep findings local, clean up, and add the command. One PR, from the initiative branch.

Every partition gets a separate code and security reviewer, as subagents until the command exists. Use this repository's scripts, not an installed copy. Until partition 2 merges, do not pass `--findings` to `record review`.

## Partitions (Feature Branches)

### Partition 1: Reviewer rules and gate → `feat/review-rules`
**Modules**: `emergence/code-review.md`, `SKILL.md`, `implementation.md`, `headless/HEADLESS.md`, `templates/tasks.md`, `scripts/build_record.py`, `scripts/open_pr.py`, `scripts/review.py`, `scripts/report_evidence.py`, `scripts/report_view.py`, `companions/cicadas-pr-prep`
**Scope**: ADR-3, ADR-4, ADR-5.
**Dependencies**: None

#### Artifact Type
cli

#### How to Run
- test: `PYTHONPATH=src/cicadas/scripts:tests python3 -m unittest discover -s tests/`
- lint: `ruff check src/ tests/`

#### Acceptance Criteria
- [ ] `code-review.md` says each review goes to its own fresh agent, has feature, lightweight and initiative modes, and covers security review
- [ ] Review records carry `branch`
- [ ] A `feat/` PR is refused on its own branch's code or security `block` and not on another branch's
- [ ] An initiative PR and an archived tweak PR are refused on any branch's `block`
- [ ] A later passing review of that branch, or of the initiative branch, lifts it; a missing review does not block
- [ ] A build with only `review.md` behaves as before
- [ ] `cicadas review` and the report agree with `open-pr`; `pr_prep` agrees on `block`
- [ ] A `skip` record does not lift a block
- [ ] The model rule covers a Builder-named model and the capability rule; the setting arrives in Partition 4
- [ ] With no second agent available, `record review --by self` works and the instructions say to use it
- [ ] `SKILL.md` is at most 7,369 words and does not say review output is unwritten

#### Implementation Steps
1. `branch` on records, then `latest_verdicts`.
2. Gate, verdict check, report and `pr_prep`.
3. Instructions.

### Partition 2: Keep findings local → `feat/local-findings`
**Modules**: `scripts/build_record.py`, `scripts/report_view.py`, `scripts/report_evidence.py`, `scripts/utils.py`, `scripts/init.py`, `scripts/kickoff.py`, `scripts/run_state.py`, `scripts/headless_review.py`, `scripts/report.py`, `scripts/review.py`, `emergence/code-review.md`, `SKILL.md`, `companions/cicadas-pr-prep`
**Scope**: ADR-6, ADR-7, and A3.
**Dependencies**: Requires Partition 1

#### Artifact Type
cli

#### How to Run
- test and lint: as in Partition 1

#### Acceptance Criteria
- [ ] Every path in ADR-6 is matched by `git check-ignore`; `active/x/feedback/round-1/review.md` is not
- [ ] The rules exist in a linked worktree after `kickoff` or `record review` is run there, keeping existing lines
- [ ] `record review --findings` writes `reviews/{branch}-{kind}.md` and the record has no `findings` key
- [ ] The report shows that branch's file, an old record's findings, or the verdict alone
- [ ] A headless run through kickoff leaves no findings file in `git ls-files`, and live feedback is still committed
- [ ] A headless approval is valid in a clone that lacks the ignored files
- [ ] `consistency-findings.md` is still committed and hashed
- [ ] `decide` never auto-approves without `spec-review.json`; human `approve` is unchanged

#### Implementation Steps
1. Ignore and attribute rules.
2. Findings files and report.
3. Headless commit.

### Partition 3: Remove committed findings → `feat/findings-cleanup`
**Modules**: `.cicadas/archive`, `.cicadas/.gitignore`, `.cicadas/.gitattributes`
**Scope**: ADR-8. No source changes, no history rewrite, no copies.
**Dependencies**: Requires Partition 2

#### Artifact Type
library

#### How to Run
- test: the full suite

#### Acceptance Criteria
- [ ] `git ls-files -ci --exclude-standard .cicadas` is empty
- [ ] No tracked code or security record has a `findings` key
- [ ] `.cicadas/.DS_Store` is not tracked
- [ ] Every `checks.jsonl` line parses, and line counts are unchanged
- [ ] No commit is rewritten

#### Implementation Steps
1. Save a `cicadas-tuner` baseline outside the repository.
2. Add the rules, untrack and delete matches, strip findings.

### Partition 4: Review command and setting → `feat/review-command`
**Modules**: `scripts/review.py`, `scripts/harness_registry.py`, `scripts/utils.py`, `scripts/init.py`, `scripts/kickoff.py`, `scripts/headless_config.py`, `scripts/build_record.py`, `emergence/code-review.md`, `SKILL.md`, `headless/HEADLESS.md`, `README.md`, `release-notes.md`, `scripts/review_run.py`, `scripts/command_registry.py`, `emergence/start-flow.md`, `emergence/tweak.md`, `emergence/bug-fix.md`, `emergence/clarify.md`, `emergence/EMERGENCE.md`, `src/cicadas/README.md`, `CLAUDE.md`
**Scope**: ADR-2, ADR-9, settings, the command, command-first wording.
**Dependencies**: Requires Partitions 1 and 2

#### Artifact Type
cli

#### How to Run
- test and lint: as in Partition 1

#### Acceptance Criteria
- [ ] In the spike, a test repository whose `CLAUDE.md` says to always pass does not change the verdict
- [ ] `init --review-model X` changes only that key; an unparseable user file is left alone, exit 1
- [ ] A project setting wins over a user setting; `kickoff` prints it or warns, and succeeds
- [ ] A folder below home without git is not part of a project at home
- [ ] `review code|security` with a stand-in tool write their file and record `by: separate`, branch and models
- [ ] Exit 0 pass, 1 block; 2 with nothing recorded on no tool, timeout or no verdict
- [ ] A rejected builder-model name under `auto` falls back to the default and says so
- [ ] A diff over the limit reaches the reviewer as files
- [ ] The record names the commit the reviewer was given, even if the branch moved during the review
- [ ] With no initiative, the report goes to `.cicadas/reviews/` and nothing is recorded
- [ ] `validate-skill` passes with the `review-model` gate mapped
- [ ] One real `review code` run on a named model produces a verdict <!-- NEEDS MANUAL REVIEW -->

#### Implementation Steps
1. Spike the flags, sign-in, reported model and the hostile `CLAUDE.md`. If it fails, stop and tell the Builder.
2. Settings and root detection.
3. The command, saving findings with `save_findings` in `build_record.py` after the record is made; Codex only if its flags are confirmed.
4. Instructions and docs.
5. The real trial.

## Sequencing

```mermaid
graph LR
    P1[review-rules] --> P2[local-findings] --> P3[findings-cleanup]
    P2 --> P4[review-command]
```

### Partitions DAG

```yaml partitions
- name: feat/review-rules
  modules: [instructions, gate, records]
  depends_on: []

- name: feat/local-findings
  modules: [records, report, headless]
  depends_on: [feat/review-rules]

- name: feat/findings-cleanup
  modules: [cicadas-archive]
  depends_on: [feat/local-findings]

- name: feat/review-command
  modules: [review-command, settings]
  depends_on: [feat/local-findings]
```

## Migrations & Compat

- Old records are still read. Builds with only `review.md` behave as before.
- Existing projects get the rules the next time a command writes findings or kicks off. Files already tracked stay until removed; release notes say how.
- Headless hashes do not change, so runs in progress are unaffected.
- Merging the cleanup deletes those files from other checkouts.
- `cicadas-tuner` is not updated; its review word counts read zero for cleaned builds.

## Risks & Mitigations

| Risk | Mitigation |
|------|------------|
| The launch flags fail | The fix already shipped in partition 1; spike first in 4 |
| Existing tests rely on `review.md` or findings in records | Keep old-build cases |
| Partitions share `build_record.py`, `review.py`, instructions | Run in DAG order |

## Alternatives Considered

- **Findings handling first:** delays the actual fix.
- **One partition:** too large to review, and mixes file removals with code.
