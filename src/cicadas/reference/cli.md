---
summary: "CLI reference: the procedure, moved verbatim from SKILL.md."
read_when: "Read for the exact CLI command, a builder command alias, or the list of templates."
---

## Builder Commands

The Builder interacts via natural-language commands. The Agent handles all scripts, git operations, and agentic operations behind the scenes.

- **"Initialize cicadas"** → Runs `python {cicadas-dir}/scripts/cicadas.py init`. Sets up `.cicadas/` structure. Then settle the review model (`emergence/start-flow.md`).
- **"Kickoff {name}"** → Runs `python {cicadas-dir}/scripts/cicadas.py kickoff ...`. Promotes drafts, registers initiative, creates initiative branch.
- **"Start feature {name}"** → Semantic check + `python {cicadas-dir}/scripts/cicadas.py branch ...`. Creates feature branch from initiative, registers, checks conflicts.
- **"Implement task {X}"** → Creates task branch (`{cicadas-dir}/operations/feature.md`, Task Branches), implements, ticks the task, opens PR.
- **"Signal {message}"** → Runs `python {cicadas-dir}/scripts/cicadas.py signal ...`. Broadcasts change to initiative.
- **"Complete feature {name}"** → Runs `python {cicadas-dir}/scripts/cicadas.py update-index ...`. Merges feature branch into initiative branch.
- **"Complete initiative {name}"** → On the initiative branch: synthesizes canon, archives specs, commits; then opens the single PR to `main` (the configured default branch). Merging the PR is the Builder's step; only branch cleanup follows.
- **"Code review"** or **"Review feature"** → Runs Code Review in Full mode on current `feat/` branch.
- **"Review fix"** or **"Review tweak"** → Runs Code Review in Lightweight mode on current `fix/` or `tweak/` branch (`{cicadas-dir}/emergence/code-review.md`).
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
| **Review** | `python {cicadas-dir}/scripts/cicadas.py review [--initiative name]`, or `review code\|security [--model M] [--builder-model M] [--base REF]` | Check the recorded verdicts (exit 0 pass, 1 block, 2 not found); `code` or `security` runs a separate reviewer on this branch (exit 2 = could not run) |

`skill-publish` reads `publish_dir` from `active/skill-{slug}/emergence-config.json` and runs validation before it writes.

## Templates

Use templates in `{cicadas-dir}/templates/` directory:
- `product-overview.md`, `ux-overview.md`, `tech-overview.md`, `module-snapshot.md`: Canon templates
- `prd.md`, `ux.md`, `tech-design.md`, `approach.md`, `tasks.md`: Active spec templates
- `handoff.md`: Compact context-handoff artifact written at directive reset checkpoints (see Directive Handoff Checkpoints in `{cicadas-dir}/operations/handoff.md`)
- `lifecycle-default.json`, `lifecycle-schema.md`: Per-initiative lifecycle (PR boundaries + steps)
- `synthesis-prompt.md`: System prompt for canon synthesis

---

_Copyright 2026 Cicadas Contributors_
_SPDX-License-Identifier: Apache-2.0_
