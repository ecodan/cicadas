# Cicadas Orchestrator

Cicadas is a sustainable **spec-driven development** methodology designed for high-velocity, high-quality engineering. It treats specifications as disposable inputs and the codebase as the single source of truth.

## The Cicadas Philosophy

1.  **Disposable Active Specs**: PRDs, Tech Designs, and Task lists are "active" only during development. Once code is merged, they expire.
2.  **Code is Truth**: Documentation is reverse-engineered (synthesized) from the code, not maintained manually in parallel.
3.  **Partitioned Work**: Complex initiatives are sliced into independent, registered feature branches to minimize conflicts.
4.  **Specs Travel One Way**: Specs steer work that is not built yet and are never rewritten to match finished code. A change to what was asked for is recorded as an amendment next to the original wording.

---

## Directory Architecture

The system is split between the **Skill** (logic) and the **Institutional Memory** (data).

### 0. The Installer (`install.sh` — project root)
For installing the skill into agent harnesses globally, `cicadas install-skill` supports every harness with a vendor-documented skills folder, plus `--project`, `--detect` and `--doctor`, and installs companion skills with it; see the "Supported agent harnesses" table in the repository README.

A portable bash script for zero-friction setup. Run once to download Cicadas, check Python 3.11+, initialize `.cicadas/`, and optionally wire up agent integrations (`claude-code`, `antigravity`, `cursor`, `rovodev`, `codex`). Initialization is idempotent and preserves existing registry, index, config, and active state on rerun.

```bash
curl -fsSL https://raw.githubusercontent.com/ecodan/cicadas/master/install.sh | bash
bash install.sh --update   # refresh skill files without touching .cicadas/
```

### 1. The Skill Directory (`src/cicadas/`)
This is the orchestrator itself. It contains:
- `SKILL.md`: The core of the agent manual: the guardrails, the autonomy table, the implementation rules and a routing table. The procedures live in `operations/` (one file per activity: `start`, `feature`, `completion`, `tweak-fix`, `review`, `handoff`, `events`) and `reference/cli.md` (exact commands, builder command aliases, templates). Each file is read when its activity starts. The core keeps the "Implementation agent rules" section so the same guardrails apply in Cursor, Claude Code, and other envs; Cursor receives the core and every file as one combined rule.
- `implementation.md`: Guardrails for implementation agents (pause before commit, Reflect, tasks, Code Review on feat/).
- `scripts/`: The repo-local CLI entrypoint `cicadas.py`, its command registry, and the underlying deterministic tools for project lifecycle operations (kickoff, branch, status, create_lifecycle, open_pr, review, tokens, cleanup_worktree, emit_event, get_events, report, validate_skill, skill_publish, unarchive, tutorial, etc.). `tutorial.py` implements the interactive 7-step tutorial invoked by `cicadas tutorial` or `cicadas init --tutorial`. All lifecycle scripts (kickoff, branch, archive, update_index, open_pr, init) now print a 💬 next-step hint via the `print_hint()` helper in `utils.py`; `status.py` infers the hint from registry state. `utils.py` includes `emit()` — a shared non-fatal event emitter (lazy-imports `emit_event`) used by kickoff, branch, archive, and open_pr.
- `emergence/`: Instruction modules for the drafting phase. Includes `start-flow.md` — the mandatory start sequence for initiatives (a tweak or bug follows `operations/tweak-fix.md`), plus a deprecated legacy skill path retained for compatibility. `skill-create.md` and `skill-edit.md` remain in the repo as deprecated legacy Agent Skill authoring modules. `clarify.md` now refreshes approved front matter fields rather than older `steps_completed` metadata.
- `companions/`: Skills that install beside the main one, one folder each. `cicadas-pr-prep` has its own `SKILL.md` and a self-contained `scripts/pr_prep.py`. To add another, create its folder and add its name to `COMPANION_SKILLS` in `scripts/install_skill.py`. Installed copies of the main skill leave this folder out.
- `templates/`: Standardized markdown templates for specs (including the `skill-SKILL.md` scaffold for Agent Skills), canon, and per-initiative lifecycle (`lifecycle-default.json`, `lifecycle-schema.md`). The five core initiative templates now share machine-readable front matter (`summary`, `modules`, `depends_on`, `index`) to support compact context reloads. `canon-summary.md` is the template for the 300–500 token agent-optimized codebase snapshot produced during synthesis and now includes an explicit branch-start routing cue. Large and mega repos also use slice canon templates (`slice-summary.md`, `slice-boundaries.md`, `slice-architecture.md`, `slice-invariants.md`, `slice-change-guide.md`) for seeded local canon packs.

### 2. The `.cicadas/` Directory
Located at your project root, this folder stores all project-specific state:
- `canon/`: The authoritative, synthesized documentation (Product, UX, and Tech overviews, plus adaptive repo metadata like `repo.json`, `repo-tree.jsonl`, `repo-context.md`, and seeded `slices/` packs for larger repos).
- `drafts/`: Staging area for new initiatives before they are officially "kicked off".
- `active/`: Live specs for work currently in progress.
- `archive/`: Evidence trail of expired specs from completed initiatives.
- `registry.json`: Global state tracking all active initiatives and branches.
- `index.json`: An append-only ledger of every significant change.

---

## The End-to-End Process

### 1. Emergence (Planning)
When starting an initiative, tweak, or bug, the agent runs a **start flow** first (`emergence/start-flow.md` for an initiative, `operations/tweak-fix.md` for a tweak or bug): name, draft folder, then requirements source and pace for initiatives, then PR preference. A deprecated legacy skill path still exists in `start-flow.md` for compatibility, including publish-destination handling. Vague ideas are refined into structured drafts in `.cicadas/drafts/{initiative}/`.
- **Clarify**: Define the "What & Why" (PRD). At Clarify start, the Builder can choose **Q&A** (interactive), **Doc** (place a file at `drafts/{initiative}/requirements.md`), or **Loom** (save transcript to `drafts/{initiative}/loom.md`); the agent fills the PRD from the doc or transcript.
- **UX**: Map the interaction and UI.
- **Tech**: Design the architecture.
- **Approach**: Slice the work into logical partitions (Feature Branches).
- **Tasks**: Create a testable checklist.
- **Lifecycle** (optional): Run `python {cicadas-dir}/scripts/cicadas.py create-lifecycle ...` to add `lifecycle.json` with PR boundaries and steps; promoted to active at kickoff.

The skill now defines explicit `Branch Reset`, `Phase Reset`, and `Partition Reset` rules. These rules tell the agent to prefer approved file-backed state over prior conversation, reload front matter and indexed sections first, and opportunistically clear or compact conversational context when the host supports it.

### 2. Kickoff
Promote drafts to `active`, register the initiative, and create the `initiative/{name}` branch without switching the main worktree. By default Cicadas now continues in the current workspace; create a linked worktree only when `.cicadas/config.json` enables initiative worktrees or when kickoff is run with `--worktree`. Headless runs are the exception: with commits enabled they always work in their own worktree. `status` shows each worktree's owner, state and age.

### 3. Execution (The Inner Loop)
- **Start Feature**: Create a registered feature branch for a partition.
- **Implement Task**: Work on ephemeral task branches.
- **Reflect**: When a partition finishes or changes course, correct only what unfinished partitions rely on.
- **Amend**: Kickoff saves the approved wording in `original/`. Record a change to it with `cicadas amend`; `amend {name} --check` finds a spec that was reworded silently.
- **Code and security review**: Each goes to its own new agent. `python {cicadas-dir}/scripts/cicadas.py review code|security` starts one that can only read, saves its report in an ignored `reviews/` folder and records the verdict. `open-pr` blocks on a recorded `BLOCK`. Check verdicts anytime with `python {cicadas-dir}/scripts/cicadas.py review`.
- **Signal**: Broadcast breaking changes to other active branches.

### 4. Completion & Synthesis
First a reviewer, ideally a different model with a fresh context, compares the code with the original request (`emergence/final-check.md`). The build report and the PR list every difference.

Canon synthesis and archive happen on the initiative branch before the PR, so one PR to `main` carries code, canon, and archive and no follow-up commit is needed. Feature and initiative worktrees are then removed with `cleanup-worktree` (dry-run by default; only merged, pushed, clean worktrees, and `git branch -d` never `-D`); `archive --type initiative` does this for its features and `status` flags stale worktrees. Before the PR, the agent updates Canon from the code and active specs (including `canon/summary.md` — a 300–500 token agent-optimized snapshot used for context injection at branch start), then archives the specs on the branch. `normal-repo` keeps the broad synthesis flow; `large-repo` and `mega-repo` use targeted reconcile over touched slices plus selective orientation refresh.

## Verification

`tests/test_templates.py` provides lightweight regression coverage for the context contract: it checks the shared front matter structure in the core templates, the branch-start cue in `canon-summary.md`, and the Clarify instructions that keep the new metadata current.

`tests/test_scan_repo.py` covers repo inventory, source-aware scale classification, slice seeding, and scan exclusion logic — including that markdown-heavy SDD/spec/docs trees remain visible as context without independently forcing large/mega repo mode.

Focused regression tests also cover initialization rerun preservation, safe synthesis apply path handling, token-log concurrent appends, active-dir naming for lightweight branches, deterministic temporary git defaults, and out-of-repo module context rejection.

---

## Operational Formulas

### Greenfield Formula (New Feature)
**Flow**: `Idea -> Clarify -> Tech -> Approach -> Tasks -> Kickoff`
> **Prompt**: "Initialize a new initiative for [IDEA]. Run the Emergence instruction modules to draft the PRD and Tech Design."

### Brownfield Formula (Legacy/Existing Code)
**Flow**: `Code -> Bootstrap -> Clarify -> Approach -> Tasks -> Kickoff`
> **Prompt**: "Bootstrap cicadas for this project. Reverse-engineer the current architecture into Canon, then draft an initiative to [CHANGE]."

---

## Builder Command Quick Reference

| Action | Builder Command |
| :--- | :--- |
| **Setup** | "Initialize cicadas" |
| **Start Initiative** | "Kickoff {initiative-name}" |
| **Start Work** | "Start feature {partition-name}" |
| **Do Coding** | "Implement task {X}" |
| **Code Review** | "Code review" / "Review feature" / "Review fix" / "Review tweak" |
| **Review** | "Check status" |
| **Broadcast** | "Signal: {your message}" |
| **Finish Feature** | "Complete feature {name}" |
| **Finish Initiative** | "Complete initiative {name}" |
| **Abort** | "Abort" |
| **Project History** | "Project history" or "Generate history" |
| **Record a check** | `cicadas record tests\|qa\|review\|skip\|pr {name}` |
| **Amend a spec** | `cicadas amend {name} --doc D ...`, `cicadas amend {name} --check` |
| **Changes from the request** | `cicadas report {name} --changes` |
| **Build Report** | "Build report {name}" (`cicadas report {name}`) |
| **Create Skill** | "Create skill {name}" or "Build a skill for X" |
| **Edit Skill** | "Edit skill {name}" |
| **Validate Skill** | "Validate skill {name}" |
| **Publish Skill** | "Complete skill {name}" or "Publish skill {name}" |

---

_Copyright 2026 Cicadas Contributors_
_SPDX-License-Identifier: Apache-2.0_
