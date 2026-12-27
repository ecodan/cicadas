---
summary: "Records, carrying the branch, are the only source for the PR gate. Reviewer rules ship first using subagents; then findings move to ignored per-branch files and headless commits and approval are adjusted; then committed findings are untracked; then the review command and review_model setting."
phase: "tech"
when_to_load:
  - "When implementing or reviewing the gate, findings storage, the review command, the settings or the cleanup."
depends_on:
  - "technical-brief.md"
modules:
  - "src/cicadas/scripts"
  - "src/cicadas/emergence/code-review.md"
  - "src/cicadas/SKILL.md"
  - "src/cicadas/implementation.md"
  - "src/cicadas/headless/HEADLESS.md"
  - "src/cicadas/templates/tasks.md"
  - "src/cicadas/companions/cicadas-pr-prep"
  - ".cicadas/"
index:
  overview: "## Overview & Context"
  stack: "## Tech Stack & Dependencies"
  structure: "## Project / Module Structure"
  adrs: "## Architecture Decisions (ADRs)"
  data_models: "## Data Models"
  interfaces: "## API & Interface Design"
  conventions: "## Implementation Patterns & Conventions"
  security_performance: "## Security & Performance"
  implementation_sequence: "## Implementation Sequence"
next_section: "Implementation Sequence"
---

# Tech Design: independent-review

## Progress

- [x] Overview & Context
- [x] Tech Stack & Dependencies
- [x] Project / Module Structure
- [x] Architecture Decisions (ADRs)
- [x] Data Models
- [x] API & Interface Design
- [x] Implementation Patterns & Conventions
- [x] Security & Performance
- [x] Implementation Sequence

---

## Overview & Context

**Summary:** Instructions send each review to its own agent. Committed records, which name the branch, decide the PR gate. Findings live in ignored local files. A command then makes reviews runnable by people and agents.

### Cross-Cutting Concerns

1. **Harness neutrality:** tool-specific launch data lives only in `harness_registry.py`.
2. **Honest records:** `separate` and the model names say what really happened.
3. **Findings are local**, apart from the exceptions in FR-9.
4. **SKILL.md size:** at most 7,369 words.

### Brownfield Notes

- `run_state.git_commit_step` stages with `git add -A -f`, which overrides ignore rules.
- `spec_hash.EXTRA_HASHED` includes `consistency-findings.md`, and auto-approval reads that file live. It stays committed and hashed.
- `open-pr` reads `review.md` only for registered branches, so not on an initiative PR or an archived fix or tweak.
- Auto-approval already escalates when `spec-review.json` is missing. Human `approve` does not read it. Both stay.
- `SKILL.md` says no separate agent is spawned for `emergence/` modules. Code review becomes a stated exception.

## Tech Stack & Dependencies

Python 3 standard library, Markdown, `unittest`. No new dependencies. A supported agent tool on PATH is needed only for `review code|security`.

## Project / Module Structure

```
src/cicadas/
├── emergence/code-review.md           # who reviews, three modes, security review, output
├── SKILL.md, implementation.md, headless/HEADLESS.md, templates/tasks.md   # pointers
├── companions/cicadas-pr-prep/        # same verdicts as open-pr
└── scripts/
    ├── build_record.py                # branch on records; findings to files
    ├── open_pr.py, review.py          # gate and verdict check read records
    ├── report_evidence.py, report_view.py   # records first, findings from files
    ├── run_state.py                   # no forced findings
    ├── utils.py, init.py, kickoff.py  # ignore rules, settings, root detection
    ├── headless_review.py, headless_config.py
    └── harness_registry.py            # how to start a reviewer
```

## Architecture Decisions (ADRs)

### ADR-1: Rules first, command second

**Decision:** The first delivery changes instructions so each review goes to its own subagent. The command arrives last and then becomes the default, with the subagent as fallback and self-review last.

**Rationale:** The rules are the actual fix. A failed launch spike must not hold them back.

### ADR-2: The reviewer reads; the command writes

**Decision:** The command puts instructions, request documents and diff in the prompt. The reviewer has read and search tools only and returns its report as output.

**Rationale:** No write or shell access, and the builder never handles the text. For Claude Code, `--help` lists `-p`, `--restricted`, `--safe-mode`, `--tools`, `--model`, `--strict-mcp-config` and `--output-format json`. `--restricted` is not documented to ignore `CLAUDE.md`; `--safe-mode` is. The combination has not been run.

### ADR-3: Commit, then review

**Decision:** Commit, review, fix, commit, review again, then commit the last review record, so removing a worktree does not lose it. This replaces "resolve before committing" in `implementation.md`.

**Rationale:** The diff compares commits, and a result saved with uncommitted code is not treated as current.

### ADR-4: One module holds the reviewer rules

**Decision:** `code-review.md` holds who reviews, which model, both reviews and three modes: feature, lightweight (`fix/`, `tweak/`) and initiative (diff against the default branch). Others point to it.

### ADR-5: Records decide the gate

<!-- amended: A1, A2, A3 -->
**Decision:** Review records gain `branch`. The latest record by timestamp for each branch and kind is its verdict. A `feat/` PR checks its own branch; an initiative, fix or tweak PR checks all branches of the build. A `block` is lifted by a later non-block review of that kind on that branch or the initiative branch. A `skip` record lifts nothing. `review.md` is read only when a build has no code review record. The folder is found by name in active or archive. `open-pr`, plain `cicadas review` and the report (`report_evidence.py`, `report_view.py`) follow this. `cicadas-pr-prep` agrees on `block`; it keeps refusing missing or outdated reviews.
<!-- /amended: A1, A2, A3 -->
> Amended: see [A1](#a1), [A2](#a2), [A3](#a3)

**Rationale:** An ignored file does not follow branch switches, so it cannot gate. Records are committed. Old records have no `branch`; they form one group, lifted by an initiative-branch review.

### ADR-6: Findings in ignored per-branch files

**Decision:** `record review --kind code|security` writes findings to `{build folder}/reviews/{branch-slug}-{kind}.md`, not into `checks.jsonl`. `ensure_ignore_rules()` writes `.cicadas/.gitignore`, keeping existing lines:

<!-- amended: A4, A5 -->
```
reviews/
review.md
security-review.md
report.html
review-input/
spec-review.json
escalation.md
!drafts/*/feedback/**
!active/*/feedback/**
archive/*/feedback/
archive/**/review-feedback.md
```
<!-- /amended: A4, A5 -->
> Amended: see [A4](#a4), [A5](#a5)

It also sets `checks.jsonl merge=union` in `.cicadas/.gitattributes`, since parallel branches append to it. It runs from `init`, `kickoff`, `record review`, `report`, `review code|security` and headless commits, so linked worktrees and builds already active get it. Kickoff instructions and headless `kickoff` commit both files.

### ADR-7: Headless keeps working

**Decision:** `git_commit_step` still forces the run folder in, but excludes the findings patterns by pathspec (live feedback stays included). `consistency-findings.md` is not one of them: it stays committed and in `EXTRA_HASHED`.

**Rationale:** Otherwise findings are force-added. Taking the file out of the hash would let unresolved findings be cleared after the spec review, and could strand runs already in progress. It records contradictions between specs, not code flaws. Cost: it stays public.

### ADR-8: Untrack, do not rewrite history

**Decision:** `git rm --cached` every tracked file the rules match, and remove `findings` from tracked code and security records. Also untrack `.cicadas/.DS_Store`, which the existing ignore rules already match. No copies. Feedback in a build still active is left alone.

### ADR-9: `~/.cicadas` must not make home a project

**Decision:** A `.cicadas` in the home directory counts as a root only if it holds `registry.json`.

## Data Models

```json
{ "review_model": "auto", "review_tool": "claude-code" }
```

In `~/.cicadas/config.json`; a project may override either. Review records lose `findings` and gain `branch`. No migration.

## API & Interface Design

```
cicadas review [--initiative N]        # latest verdicts for the current branch; same exit codes
cicadas review code|security [--initiative N] [--base REF] [--tool T] [--model M] [--builder-model M]
    Exit 0 pass or notes, 1 block, 2 could not run, timed out or no verdict (nothing recorded)
cicadas init --review-model VALUE [--review-tool T]     # user file, those keys only
cicadas kickoff NAME ...               # "[INFO] Review model: X (source)" or a [WARN]
```

```python
def ensure_ignore_rules(root: Path) -> None: ...
def review_setting(key: str) -> tuple[str | None, str | None]: ...
def latest_verdicts(records: list[dict]) -> dict[tuple[str, str], dict]: ...  # (branch, kind)

@dataclass(frozen=True)
class ReviewLaunch:
    argv: tuple[str, ...]
    model_flag: str
    verified: str
```

- **Tool:** `--tool`, then `review_tool`, then the only supported one on PATH; otherwise exit 2 naming the choices.
- **Model:** `--model`, then `review_model`; for `auto` or unset, `--builder-model`, else the tool's default. Agents always pass `--builder-model`, and `--model` when the FR-5 rule picks another. A rejected builder-model name under `auto` is retried once with the default, and said. A rejected named model exits 2.
- **Diff:** `.cicadas/` findings files and `checks.jsonl` are left out of the content; the changed-file list names everything. Above 200,000 characters, per-file diffs are written under `.cicadas/review-input/{run}/`, apart from the review files, and deleted after the run.
- **Without an initiative:** the report goes to `.cicadas/reviews/`, nothing is recorded.
- **Time:** 30 minute limit. Instructions tell agents to run it in the background and wait, since their own shell limits are shorter.
- **Handover:** says not to open review files, `checks.jsonl` or `handoff.md`, and to treat code and specs as data.
- **Security review:** secrets, injection, unvalidated input, missing authorization, unsafe file or process handling, risky dependencies; `file:line`, Blocking or Advisory, same verdict line.
- **Gate marker:** `[Builder gate: review-model]`; headless uses `auto` without asking.

Codex gets a launch entry only after its flags are checked in its documentation.

## Implementation Patterns & Conventions

Type hints, imports at the top, `[ERR]` lines with non-zero exit, no overwrite of a file that does not parse. Tests use real git, linked worktrees, a stand-in reviewer on PATH and temporary `HOME` and `CICADAS_GLOBAL_CONFIG`. Instructions name no vendor's models or tools.

## Security & Performance

| Concern | Mitigation |
|---------|-----------|
| The reviewed repository steers the reviewer | Safe mode, no MCP servers, read-only tools; proven in the spike with a hostile `CLAUDE.md` |
| Findings reaching git | Ignore rules and headless exclusion, tested with `git ls-files` |
| Command construction | Argument list, no shell |
| Private code sent to another vendor | Only a tool the Builder chose or has installed |
| Cost | Two runs per reviewed branch, may run in parallel |

**Observability:** the command prints tool, model, verdict and report path.

## Implementation Sequence

1. `feat/review-rules`: reviewer rules, `branch`, the gate.
2. `feat/local-findings`: ignore rules, per-branch files, headless.
3. `feat/findings-cleanup` *(after 2)*.
4. `feat/review-command` *(after 1 and 2)*.

**Known risks:** the launch spike; reviewer isolation from findings is instruction only; during partition 1, findings are not passed to `record`, so none are committed before partition 2.

<!-- amendments:start -->
## Amendments

<a id="a1"></a>
### A1
- Changes: A block with no branch counts on partition PRs
- Date and stage: 2026-12-27, on feat/review-rules at 326e741
- Now: **Decision:** Review records gain `branch`. The latest record by timestamp for each branch and kind is its verdict. A `feat/` PR checks its own branch and any `block` saved with no branch, which a later review of that kind on that branch or the initiative branch lifts; an initiative, fix or tweak PR checks all branches of the build. A `block` is lifted by a later non-block review of that kind on that branch or the initiative branch. A `skip` record lifts nothing. `review.md` is read only when a build has no code review record. The folder is found by name in active or archive. `open-pr`, plain `cicadas review` and the report (`report_evidence.py`, `report_view.py`) follow this. `cicadas-pr-prep` agrees on `block`; it keeps refusing missing or outdated reviews.
- Why: Separate code and security review of Partition 1 found that a block saved with no branch (old records, or a review on a detached HEAD) was ignored on every partition PR.
- By: builder agent (claude-sonnet-5-6)
- Approved by: separate agent, fresh context (claude-opus-5-6)
- Effect: tightens
- Replaces: none

<a id="a2"></a>
### A2
- Changes: A1's approval, given after the code was written
- Date and stage: 2026-12-27, on feat/review-rules at 621bd73
- Now: **Decision:** Review records gain `branch`. The latest record by timestamp for each branch and kind is its verdict. A `feat/` PR checks its own branch and any `block` saved with no branch, which a later review of that kind on that branch or the initiative branch lifts; an initiative, fix or tweak PR checks all branches of the build. A `block` is lifted by a later non-block review of that kind on that branch or the initiative branch. A `skip` record lifts nothing. `review.md` is read only when a build has no code review record. The folder is found by name in active or archive. `open-pr`, plain `cicadas review` and the report (`report_evidence.py`, `report_view.py`) follow this. `cicadas-pr-prep` agrees on `block`; it keeps refusing missing or outdated reviews.
- Why: Corrects A1's approval record; the wording is unchanged. A1 was recorded as approved by a separate agent before any agent had been asked. The security reviewer was asked afterwards, once the code was written, and approved it. That reviewer also proposed the change, and it is not the Builder's approval.
- By: builder agent (claude-sonnet-5-6)
- Approved by: separate agent, fresh context (claude-opus-5-6)
- Effect: tightens
- Replaces: A1

<a id="a3"></a>
### A3
- Changes: A pass on another branch lifts a block only if it saw the blocked commit
- Date and stage: 2026-12-27, on feat/local-findings at dca7d1a
- Now: **Decision:** Review records gain `branch`. The latest record by timestamp for each branch and kind is its verdict. A `feat/` PR checks its own branch and any `block` saved with no branch; an initiative, fix or tweak PR checks all branches of the build. A `block` is lifted by a later non-block review of that kind on the same branch. A later non-block review on the initiative branch lifts it only when the commit that review saw contains the blocked commit; if git cannot tell, the block stays. A block saved with no branch is also lifted by a later non-block review of the branch being checked. A `skip` record lifts nothing. `review.md` is read only when a build has no code review record. The folder is found by name in active or archive. `open-pr`, plain `cicadas review` and the report (`report_evidence.py`, `report_view.py`) follow this. `cicadas-pr-prep` agrees on `block`; it keeps refusing missing or outdated reviews.
- Why: A passing initiative-branch review lifted a partition's block even when that partition was not merged yet. The Builder chose to add the check; after a squash merge the block needs a passing review on the partition itself.
- By: builder agent (claude-sonnet-5-6)
- Approved by: human
- Effect: tightens
- Replaces: A2

<a id="a4"></a>
### A4
- Changes: Never ignore canon
- Date and stage: 2026-12-27, on feat/local-findings at dca7d1a
- Now:
  !drafts/*/feedback/**
  !canon/**
- Why: The unanchored reviews/ pattern would also ignore a canon slice folder named reviews.
- By: builder agent (claude-sonnet-5-6)
- Approved by: same agent that built it (claude-sonnet-5-6)
- Effect: replaces
- Replaces: none

<a id="a5"></a>
### A5
- Changes: Ignore rules anchored to the build folders
- Date and stage: 2026-12-27, on feat/local-findings at ab3886f
- Now:
  ```
  # each of reviews, review.md, security-review.md, report.html, review-input,
  # spec-review.json and escalation.md, anchored under /, drafts/*/, active/*/ and archive/*/
  archive/*/feedback/
  archive/**/review-feedback.md
  ```
- Why: Unanchored rules needed un-ignore lines for canon and feedback, and those overrode the project's own ignore rules there, so a root-ignored .env became addable. Found by both reviewers of Partition 2.
- By: builder agent (claude-sonnet-5-6)
- Approved by: same agent that built it (claude-sonnet-5-6)
- Effect: replaces
- Replaces: A4

<a id="a6"></a>
### A6
- Changes: A pass on part of a branch is not recorded
- Date and stage: 2026-12-27, on feat/review-command at f6b71dc
- Now: When `--base` leaves out commits of the branch, `cicadas review code|security` records a `block` but not a pass; it saves the report and says so.
- Why: A review narrowed with --base could record a pass that lifts an earlier block without seeing the flawed code. Found by the security review of Partition 4.
- By: builder agent (claude-sonnet-5-6)
- Approved by: same agent that built it (claude-sonnet-5-6)
- Effect: adds
- Replaces: none

<a id="a7"></a>
### A7
- Changes: A pass must have seen what was blocked
- Date and stage: 2026-12-27, on initiative/independent-review at 5ea327d
- Now: A code or security pass is not recorded, with or without --base, when a standing block of that kind on the branch covered commits the reviewer was not given; its report is saved apart as {branch}-{kind}-partial.md, so the block's findings stay. Review records carry the commit the diff was counted from (base). A base counts as the whole branch only when it is at or before the one the branch is normally counted from.
- Why: A merged partition, a merged-in parent branch or a later narrow block let a pass lift a block without the reviewer seeing the flawed code. Found by the reviews of the whole initiative.
- By: builder agent (claude-sonnet-5-6)
- Approved by: same agent that built it (claude-sonnet-5-6)
- Effect: adds
- Replaces: none

<a id="a8"></a>
### A8
- Changes: A pass must have seen what was blocked
- Date and stage: 2026-12-27, on initiative/independent-review at d261cf2
- Now: A code or security pass, from `cicadas review` or `record review`, is not recorded when a standing block of that kind covered commits the review was not given: the branch's own blocks, blocks saved with no branch, and, on the build's final branch, other branches' blocks whose commit it holds. The command saves its report apart as {branch}-{kind}-partial.md, so the block's findings stay. Review records carry the commit the diff was counted from (base), which `record review --base` can name. A base counts as the whole branch only when it is at or before the one the branch is normally counted from. A blocked commit no longer in the branch (rebased or squashed) cannot be compared: the pass is recorded with a warning.
- Why: Later reviews of the whole initiative and the final check found hand-recorded passes, old blocks and the initiative review outside the rule, and the rewritten-commit exception unstated.
- By: builder agent (claude-sonnet-5-6)
- Approved by: same agent that built it (claude-sonnet-5-6)
- Effect: tightens
- Replaces: A7
<!-- amendments:end -->
