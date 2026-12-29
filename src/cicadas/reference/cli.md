---
summary: "CLI reference: the procedure, moved verbatim from SKILL.md."
read_when: "Read for the exact CLI command, a builder command alias, or the list of templates."
---

## Directory Structure

Cicadas logic resides in its skill directory, and manages the `.cicadas/` folder in the project root:

> **Note**: `{cicadas-dir}` refers to the directory containing this skill file (e.g., `src/cicadas/` or wherever Cicadas is installed in the target project).

```
project-root/
├── {cicadas-dir}/                    # Cicadas orchestrator (wherever installed)
│   ├── SKILL.md                      # Agent skill definition (this file)
│   ├── implementation.md             # Agent guardrails
│   ├── scripts/                      # CLI tools
│   │   ├── cicadas.py                # Common CLI entrypoint for deterministic operations
│   │   ├── utils.py                  # Shared utilities (root detection, JSON I/O)
│   │   ├── init.py                   # Bootstrap .cicadas/ structure
│   │   ├── kickoff.py                # Promote drafts → active, register initiative
│   │   ├── branch.py                 # Register a feature branch
│   │   ├── status.py                 # Show initiatives, branches, signals
│   │   ├── check.py                  # Check for conflicts & default branch updates
│   │   ├── signalboard.py            # Broadcast a change to peer branches
│   │   ├── archive.py                # Move active specs → archive, deregister
│   │   ├── cleanup_worktree.py       # Safely remove merged worktrees / local branches
│   │   ├── update_index.py           # Append to change ledger
│   │   ├── prune.py                  # Rollback branch or initiative → restore to drafts
│   │   ├── abort.py                  # Context-aware escape hatch from current branch
│   │   ├── history.py                # Generate HTML timeline from archive + index
│   │   ├── report.py                 # HTML build report for one initiative, tweak or bug
│   │   ├── report_evidence.py        # Records, gate table and stage rules behind the report
│   │   ├── create_lifecycle.py       # Create lifecycle.json in drafts/active
│   │   └── open_pr.py                # Open PR (Bitbucket URL/gh/glab/manual)
│   ├── templates/                    # Markdown templates
│   │   ├── synthesis-prompt.md       # LLM prompt for canon synthesis
│   │   ├── product-overview.md       # Canon template
│   │   ├── ux-overview.md            # Canon template
│   │   ├── tech-overview.md          # Canon template
│   │   ├── module-snapshot.md        # Canon template (per module)
│   │   ├── prd.md                    # Active spec template
│   │   ├── ux.md                     # Active spec template
│   │   ├── tech-design.md            # Active spec template
│   │   ├── approach.md               # Active spec template
│   │   ├── tasks.md                  # Active spec template
│   │   ├── buglet.md                 # Lightweight bug spec template
│   │   ├── tweaklet.md               # Lightweight tweak spec template
│   │   ├── handoff.md                # Context-handoff artifact for directive reset checkpoints
│   │   └── skill-SKILL.md            # Agent Skill SKILL.md scaffold template
│   ├── companions/                   # Skills installed beside this one (absent in installed copies)
│   │   └── cicadas-pr-prep/          # Check a branch and write its PR description
│   └── emergence/                    # Instruction modules for spec authoring
│       ├── EMERGENCE.md              # Emergence phase overview
│       ├── bootstrap.md              # Reverse Engineering instruction module
│       ├── clarify.md                # PRD refinement instruction module
│       ├── ux.md                     # UX design instruction module
│       ├── tech-design.md            # Architecture instruction module
│       ├── approach.md               # Partitioning & sequencing instruction module
│       ├── tasks.md                  # Task breakdown instruction module
│       ├── bug-fix.md                # Bug clarification drafting instruction module
│       ├── tweak.md                  # Minor tweak drafting instruction module
│       ├── code-review.md            # Code Review instruction module
│       ├── skill-create.md           # Deprecated legacy Agent Skill creation module
│       └── skill-edit.md             # Deprecated legacy Agent Skill editing module
└── .cicadas/                         # Cicadas artifacts (managed by scripts)
    ├── config.json                   # Local configuration
    ├── registry.json                 # Global registry (initiatives + feature branches)
    ├── index.json                    # Change ledger (append-only)
    ├── canon/                        # Canon (authoritative, generated)
    │   ├── product-overview.md
    │   ├── ux-overview.md
    │   ├── tech-overview.md
    │   └── modules/
    │       └── {module-name}.md
    ├── drafts/                       # Pre-kickoff staging area
    │   └── {initiative-name}/
    │       ├── prd.md
    │       ├── ux.md
    │       ├── tech-design.md
    │       ├── approach.md
    │       └── tasks.md
    ├── active/                       # Live specs for in-flight work
    │   └── {initiative-name}/
    └── archive/                      # Expired specs (timestamped)
        └── {timestamp}-{name}/
```

## Builder Commands

The Builder interacts via natural-language commands. The Agent handles all scripts, git operations, and agentic operations behind the scenes.

- **"Initialize cicadas"** → Runs `python {cicadas-dir}/scripts/cicadas.py init`. Sets up `.cicadas/` structure. Then settle the review model (`emergence/start-flow.md`).
- **"Kickoff {name}"** → Runs `python {cicadas-dir}/scripts/cicadas.py kickoff ...`. Promotes drafts, registers initiative, creates initiative branch.
- **"Start feature {name}"** → Semantic check + `python {cicadas-dir}/scripts/cicadas.py branch ...`. Creates feature branch from initiative, registers, checks conflicts.
- **"Implement task {X}"** → Creates task branch, implements, ticks the task, opens PR.
- **"Signal {message}"** → Runs `python {cicadas-dir}/scripts/cicadas.py signal ...`. Broadcasts change to initiative.
- **"Complete feature {name}"** → Runs `python {cicadas-dir}/scripts/cicadas.py update-index ...`. Merges feature branch into initiative branch.
- **"Complete initiative {name}"** → On the initiative branch: synthesizes canon, archives specs, commits; then opens the single PR to `main` (the configured default branch). Merging the PR is the Builder's step; only branch cleanup follows.
- **"Code review"** or **"Review feature"** → Runs Code Review in Full mode on current `feat/` branch.
- **"Review fix"** or **"Review tweak"** → Runs Code Review in Lightweight mode on current `fix/` or `tweak/` branch.
- **"Check status"** → Runs `python {cicadas-dir}/scripts/cicadas.py status` and `python {cicadas-dir}/scripts/cicadas.py check`. Surfaces state, conflicts, signals.
- **"Prune {name}"** → Runs `python {cicadas-dir}/scripts/cicadas.py prune ...`. Rollback and restore to drafts.
- **"Abort"** → Runs `python {cicadas-dir}/scripts/cicadas.py abort`. Context-aware escape hatch: detects the current branch type, rolls back the branch(es), deregisters from registry, and prompts whether to move active specs to drafts or delete them.
- **"Project history"** or **"Generate history"** → Runs `python {cicadas-dir}/scripts/cicadas.py history`. Generates `.cicadas/canon/history.html` timeline from archive and index.
- **"Build report {name}"** → Runs `python {cicadas-dir}/scripts/cicadas.py report {name}`. Shows whether the build can be trusted and what is left to do; a check with no saved result shows `not recorded`.
- **"Validate skill {name}"** → Runs `python {cicadas-dir}/scripts/cicadas.py validate-skill {slug}`. Reports spec compliance errors or confirms valid.

---

## CLI Quick Reference

### Scripts (Deterministic)

| Phase | Command | Action |
|-------|---------|--------|
| **Init** | `python {cicadas-dir}/scripts/cicadas.py init` | Bootstrap project structure |
| **Kickoff** | `python {cicadas-dir}/scripts/cicadas.py kickoff {name} --intent "..."` | Promote drafts, register initiative, create branch |
| **Feature** | `python {cicadas-dir}/scripts/cicadas.py branch {name} --intent "..." --modules "..." --initiative {name}` | Register feature branch |
| **Status** | `python {cicadas-dir}/scripts/cicadas.py status` | Show state, signals, and (if lifecycle exists) Merged / Next step |
| **Lifecycle** | `python {cicadas-dir}/scripts/cicadas.py create-lifecycle {name}` | Create lifecycle.json in drafts (use --pr-* flags to override defaults) |
| **Open PR** | `python {cicadas-dir}/scripts/cicadas.py open-pr [--base branch] [--title T] [--body-file F]` | Open PR from current branch (Bitbucket URL, else gh, else glab, else manual steps). Exits 1 if the host CLI fails |
| **Check** | `python {cicadas-dir}/scripts/cicadas.py check` | Check for conflicts & updates |
| **Signal** | `python {cicadas-dir}/scripts/cicadas.py signal "{message}"` | Broadcast to initiative |
| **Archive** | `python {cicadas-dir}/scripts/cicadas.py archive {name} --type {branch\|initiative}` | Expire active specs |
| **Cleanup worktree** | `python {cicadas-dir}/scripts/cicadas.py cleanup-worktree [{branch}...] [--initiative {name}] [--yes] [--keep-branch]` | Remove merged worktrees and local branches (dry-run unless `--yes`; no args = list/prune stale) |
| **Log** | `python {cicadas-dir}/scripts/cicadas.py update-index --branch {name} --summary "..."` | Record history |
| **Prune** | `python {cicadas-dir}/scripts/cicadas.py prune {name} --type {branch\|initiative}` | Rollback & restore to drafts |
| **Abort** | `python {cicadas-dir}/scripts/cicadas.py abort` | Context-aware escape hatch from current branch |
| **History** | `python {cicadas-dir}/scripts/cicadas.py history [--output path]` | Generate HTML timeline to `.cicadas/canon/history.html` |
| **Headless** | `python {cicadas-dir}/scripts/cicadas.py headless {configure\|start\|next\|check\|scope\|decide\|escalate\|resume\|approve\|verify} {name} --json` | Run Emergence with no human; read `{cicadas-dir}/headless/HEADLESS.md` first. Exit 0 ok, 1 failed, 3 retry, 10 needs review, 20 blocked |
| **Record** | `python {cicadas-dir}/scripts/cicadas.py record tests\|qa\|review\|skip\|pr {name} ...` | Save a test run, review, skip or PR address for the report |
| **Amend** | `python {cicadas-dir}/scripts/cicadas.py amend {name} --doc D ...` or `amend {name} --check` | Record a change to an approved spec, or check that none was changed silently |
| **Report** | `python {cicadas-dir}/scripts/cicadas.py report {name} [--output path] [--changes]` | Write one HTML page: verdict, to-do list, what was built, build map, checks (default `report.html` in the initiative folder). `--changes` prints the differences from the request for the PR instead |
| **Validate skill** | `python {cicadas-dir}/scripts/cicadas.py validate-skill {slug-or-path}` | Check Agent Skill spec compliance |
| **Publish skill** | `python {cicadas-dir}/scripts/cicadas.py skill-publish {slug} [--publish-dir DIR] [--symlink] [--force]` | Copy/symlink active skill to publish destination (pre-validates) |

### Agent Operations (LLM)

| Operation | Trigger | Action |
|-----------|---------|--------|
| **Semantic Intent Check** | Before starting a feature branch | Analyze registry intents for logical conflicts |
| **Reflect** | When a partition finishes or changes course | Correct only what unfinished partitions rely on; amend approved documents; never match finished code |
| **Final Check** | After all features merge, before canon | Compare the code with the original request and the amendments; save it with `record review --changes` |
| **Code Review** | Before a feature is complete; before opening PR or merging | Evaluate code against specs, security, correctness, and quality. Emit advisory report with merge verdict. |
| **Signal Assessment** | After Reflect, during status check | Evaluate cross-branch impact. Signal autonomously if needed. |
| **Synthesis** | At initiative completion, on the initiative branch before the PR | Generate canon from code + active specs. Requires Builder review. |

## Templates

Use templates in `{cicadas-dir}/templates/` directory:
- `product-overview.md`, `ux-overview.md`, `tech-overview.md`, `module-snapshot.md`: Canon templates
- `prd.md`, `ux.md`, `tech-design.md`, `approach.md`, `tasks.md`: Active spec templates
- `handoff.md`: Compact context-handoff artifact written at directive reset checkpoints (see Directive Handoff Checkpoints)
- `lifecycle-default.json`, `lifecycle-schema.md`: Per-initiative lifecycle (PR boundaries + steps)
- `synthesis-prompt.md`: System prompt for canon synthesis

---

_Copyright 2026 Cicadas Contributors_
_SPDX-License-Identifier: Apache-2.0_
