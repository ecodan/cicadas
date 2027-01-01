
# Cicadas Method (v0.5)

## A Methodology for Sustainable Spec-Driven Development

### Implementation Manual

---

## Part 1: Summary of the Approach

### The Problem

Traditional Spec-Driven Development (SDD) works well on the first pass but degrades over time:

1. **Documentation entropy**: Every code change must back-propagate to specs, creating exponential maintenance burden.
2. **Waterfall assumptions**: SDD assumes requirements are known before implementation, but real design is emergent.
3. **Single-threaded model**: SDD doesn't address concurrent work by multiple humans and AI agents.
4. **Stale context**: LLMs confidently generate from outdated specs, producing incorrect code.
5. **Spec drift during implementation**: As engineers discover reality, the specs they were given become stale, but there is no mechanism to keep them current during the inner loop of coding.

### The Cicadas Solution

**Why "Cicadas"?** Cicadas emerge in synchronized broods, do their work, leave their husks behind, and repeat on a cycle. This mirrors the methodology: active specs emerge to drive implementation, then expire (leave husks), while the living system continues. Multiple contributors work in synchronized parallel.

**Core principles:**

1. **Active Specs are disposable inputs** — PRDs, designs, and tasks expire after implementation.
2. **Code is the single source of truth** — always authoritative.
3. **Canon are reverse-engineered** — derived from code + expiring specs, not maintained in parallel.
4. **Work is partitioned** — large initiatives are sliced into independent feature branches via an explicit approach doc.
5. **Concurrent work via intent registry** — feature branch registration with both module-level and semantic intent conflict detection.
6. **Specs travel one way** — they steer work that is not built yet and are never rewritten to match finished code. A change to what was asked for is recorded as an amendment, and the finished work is checked against the original request.
7. **Teams coordinate asynchronously** — a "Signal" mechanism broadcasts breaking changes to peer branches without blocking.

**Key innovation:** Instead of fighting to keep docs in sync with code, we let active specs expire and synthesize canon from what was actually built. The canon capture both the "what" (from code) and the "why" (from the expiring active specs). During development, "Reflect" passes changes of course on to partitions that are not built yet, and "Signal" keeps teams informed.

### Terminology

| Concept | Term | Definition |
| :--- | :--- | :--- |
| **Coordination Unit** | **Initiative** | A set of related features with shared context (PRD, UX, Architecture). |
| **Drafting Area** | **Drafts** | Where specs are authored before work begins (`.cicadas/drafts/`). |
| **Live Requirements** | **Active Specs** | The living requirements driving current work (`.cicadas/active/`). Changes to the approved wording are recorded as amendments. |
| **Generated Docs** | **Canon** | Authoritative canon, reverse-engineered from code (synthesized at initiative completion) (`.cicadas/canon/`). Smaller repos can stay flat; larger repos can use adaptive metadata and localized slice packs. |
| **Activation** | **Kickoff** | Promoting drafts to active status, registering the initiative, and creating the initiative branch. |
| **Outer Integration** | **Initiative Branch** | A long-lived git branch (`initiative/{name}`) that integrates all feature branches. Pure code during development; canon and archive are added once at completion, right before it merges to `main` in a single PR. |
| **Inner Integration** | **Feature Branch** | A registered git branch for a partition of the initiative. Forks from and merges back to the initiative branch. |
| **Lightweight Change** | **Fix / Tweak Branch** | A registered branch for a single issue/enhancement. Forks directly from the default branch (`main` by default). |
| **Work Branch** | **Task Branch** | An ephemeral, private git branch for a single task. Unregistered. Merges to feature branch via PR. |
| **Change Ledger** | **Index** | Append-only history of all completed work (`.cicadas/index.json`). |
| **Expired Specs** | **Archive** | Completed active specs, preserved for archaeology (`.cicadas/archive/`).

### System Components

| Component | Purpose | Lifecycle |
|-----------|---------|-----------|
| Active Specs | Drive implementation (PRD, tasks, tokens, lifecycle) | Created at kickoff → amended if the request changes → archived at completion |
| Canon | Authoritative canon | Synthesized at initiative completion (on the initiative branch, before the PR), never manually edited |
| Index | Lightweight change ledger | Append-only, one entry per feature branch |
| Registry | Track concurrent work-in-progress | Entries added/removed with initiatives and feature branches |
| Archive | Historical active specs | Append-only, one entry per initiative |

**Cicadas** is the orchestrator — a set of portable CLI scripts and agent instructions that manages the Cicadas lifecycle: initiative kickoff, branch registration, conflict detection, spec amendments, signaling, synthesis, merging, and queries.

---

## Part 2: Implementation Architecture

### Directory Structure

Cicadas logic resides in `src/cicadas/`, and it manages the `.cicadas/` folder in the project root:

```
project-root/
├── src/                              # Existing source code
├── src/cicadas/                      # Cicadas orchestrator
│   ├── SKILL.md                     # Agent skill definition (entry point)
│   ├── operations/                  # Procedures by activity (start, feature, completion, tweak-fix, review, handoff, events)
│   ├── reference/cli.md             # Exact CLI commands, builder command aliases, templates
│   ├── implementation.md            # Guardrails for agent implementation
│   ├── scripts/                     # Repo-local CLI + deterministic orchestration scripts
│   │   ├── cicadas.py               # Common entrypoint for agent-facing commands
│   │   ├── command_registry.py      # Subcommand registry and wrappers
│   │   ├── utils.py                 # Shared utilities (path resolution, JSON I/O)
│   │   ├── kickoff.py               # Promote drafts → active, register initiative
│   │   ├── branch.py                # Register a feature branch, check module overlaps
│   │   ├── review.py                # Checks and runs code/security reviews
│   │   ├── tokens.py                # Token usage log API
│   │   └── ...                      # Other deterministic lifecycle scripts
│   ├── templates/                   # Markdown templates
│   └── emergence/                   # Instruction modules for spec authoring
└── .cicadas/                         # Cicadas artifacts (managed by scripts)
    ├── config.json                   # Local configuration
    ├── registry.json                 # Global registry (initiatives + feature branches)
    ├── index.json                    # Change ledger (append-only)
    ├── canon/                        # Canon (authoritative, generated)
    │   ├── product-overview.md       # What the product does, goals, personas
    │   ├── ux-overview.md            # Design principles, patterns, flows
    │   ├── tech-overview.md          # Architecture, components, API, schema
    │   ├── summary.md                # Compact branch-start snapshot
    │   ├── repo.json                 # Repo scale + canon planning metadata when adaptive scan is used
    │   ├── repo-tree.jsonl           # Streamable structural inventory
    │   ├── repo-context.md           # Compact orientation and routing context
    │   ├── modules/                  # Module-level snapshots for regular repos when useful
    │   └── slices/                   # Localized canon packs for large/mega repos
    ├── drafts/                       # Pre-kickoff staging area
    │   └── {initiative-name}/
    │       ├── prd.md
    │       ├── ux.md
    │       ├── tech-design.md
    │       ├── approach.md           # MUST define partitions → feature branches
    │       ├── tasks.md
    │       ├── lifecycle.json        # PR boundaries and step list
    │       ├── emergence-config.json # Review cadence; initiative profile
    │       └── tokens.json           # Token usage log
    ├── active/                       # Live specs for in-flight work
    │   └── {initiative-name}/
    │       ├── prd.md
    │       ├── ux.md
    │       ├── tech-design.md
    │       ├── approach.md
    │       └── tasks.md
    └── archive/                      # Expired specs (timestamped)
        └── {timestamp}-{name}/
```

### Portability Principle

All scripts are platform-agnostic, using standard Python 3 libraries. They avoid hardcoded platform-specific paths and instead rely on the project structure and convention.

---

## Part 3: The Workflow

### Phase 1: Emergence (Drafting)

**Location**: `.cicadas/drafts/{initiative-name}/`

Progressive spec authoring using subagents or manual drafting:

| Step | Artifact | Focus |
|------|----------|-------|
| 0. Intake | `requirements.md` / `loom.md` | **Raw Requirements**. Unstructured input for Clarify subagent via Docs, Loom, or Q&A. |
| 1. Clarify | `prd.md` / `technical-brief.md` | **What & Why**. Product problem, technical problem, users/operators, success criteria. |
| 2. UX | `ux.md` / `operator-experience.md` | **Experience**. Product interaction flow plus an HTML/CSS mock-up for screen-based UI, or operator-facing CLI/log/error/docs/agent workflow. |
| 3. Tech | `tech-design.md` | **Architecture**. Components, data flow, schemas. |
| 4. Approach | `approach.md` | **Strategy & Partitioning**. Implementation plan, sequencing, dependencies, and logical partitions. |
| 5. Tasks | `tasks.md` | **Execution**. Ordered, testable checklist. |

**Critical**: `approach.md` MUST define logical partitions (e.g., "Auth Module", "Frontend Shell", "Data Layer"). These partitions become **Feature Branches**.

**Profile, Pace & Limits**: At the start of Clarify, the Builder chooses an initiative profile (`product` / `technical` / `mixed`) and a review cadence (`section` / `doc` / `all`) stored in `emergence-config.json`. Product initiatives use full PRD and UX artifacts. Technical initiatives use `technical-brief.md` and skip UX only when there is no meaningful human-facing or agent-facing surface; otherwise they use `operator-experience.md`. Mixed initiatives choose the appropriate artifact per surface. For screen-based UX work, the completed `ux.md` must reference at least one editable HTML/CSS mock-up under `.cicadas/drafts/{initiative}/mockups/` before approval; screenshot previews are optional. A `tokens.json` log actively captures LLM usage during drafting and updates throughout the initiative.

**Compact Context Contract**: The five core initiative specs (`prd.md`, `ux.md`, `tech-design.md`, `approach.md`, `tasks.md`) now carry machine-readable front matter with:

- `summary`: compact approved summary of the document
- `modules`: likely code areas touched by the work
- `depends_on`: upstream specs or artifacts that inform this document
- `index`: stable section labels pointing to the detailed headings inside the file

This front matter is the low-token re-entry point for later phases and branch starts. Clarify refreshes it as sections are approved, and Reflect corrects it when a change of course affects unfinished partitions.

**Mechanism**: Subagents in `src/cicadas/emergence/` or manual authoring. See `EMERGENCE.md` for details.


### Phase 2: Kickoff

**Trigger**: Drafts are reviewed and approved.

**Action (Script)**: `python src/cicadas/scripts/cicadas.py kickoff {initiative-name} --intent "description"`

**Effect**:
1. Promotes docs from `.cicadas/drafts/{name}/` to `.cicadas/active/{name}/`.
2. Registers the initiative in `registry.json` under `initiatives`.
3. Creates the **initiative branch** — a long-lived integration point where all feature branches merge.
4. Creates a linked initiative worktree only when local config enables initiative worktrees or kickoff is run with `--worktree`.
5. The shared specs become the "constitution" for all feature branches.

**Branch hierarchy**:
```
main
└── initiative/{name}              ← created at kickoff, merges to main once
    ├── feat/{partition-1}         ← registered, forks from initiative
    │   ├── task/.../task-a        ← ephemeral, unregistered
    │   └── task/.../task-b        ← ephemeral, unregistered
    ├── feat/{partition-2}         ← registered, forks from initiative
    └── feat/{partition-3}         ← registered, forks from initiative
```

**Key**: During development the initiative branch is a *pure code integration branch* — canon is not touched. Canon is synthesized once, on the initiative branch, at completion and before the PR (see Phase 5).

### Phase 3: Execution (The Dual Loop)

#### Outer Loop: Start a Feature Branch (Registered)

**When**: Starting a major partition of work defined in `approach.md`.

**Steps**:
1. **Semantic Check (Agent)**: Read `registry.json`. Analyze the new intent against all active feature intents for logical conflicts. This is an LLM reasoning step — module overlap alone is insufficient.
2. **Resolve parent ref**: ensure the initiative parent exists locally or as `origin/initiative/{name}`.
3. **Module Check (Script)**: `python src/cicadas/scripts/cicadas.py branch {branch-name} --intent "description" --modules "mod1,mod2" --initiative {initiative-name}`
4. Review warnings from both the Agent (intent conflicts) and the Script (module overlaps).

**Script effect**:
- Creates git branch (forking from the initiative branch).
- Registers the branch in `registry.json` under `branches`, linked to the initiative.
- Creates `.cicadas/active/{branch-name}/` for branch-specific specs.
- Parallel `feat/` partitions still default to linked worktrees, while initiative and lightweight worktrees are now opt-in through config or `--worktree`.

**Branch Reset Rule**:

At branch start, the agent should treat prior chat detail as stale and re-anchor on approved file-backed context:

- load `canon/summary.md`
- load front matter from the active specs
- open only the indexed sections needed for the current branch or task
- if the host/runtime supports context clearing or compaction, use it opportunistically before reloading

The reset rule is behavioral guidance, not a hard dependency. Correctness must still come from the files even if the host ignores the clear-context hint.

#### Outer Loop: Complete a Feature Branch

**When**: All task branches for this feature are merged.

**Steps**:
1. **Update index (Script)**: `python src/cicadas/scripts/cicadas.py update-index --branch {name} --summary "..."` — logs to the change ledger.
2. **Merge to initiative**: `git checkout initiative/{name} && git merge {branch-name}` — merges into the initiative branch, **not** `main`.

**Key**: No synthesis, no archiving at this step. Active specs stay active — they guide the partitions still to be built. Run Reflect once when a partition finishes. Canon is updated only at initiative completion (Phase 5).

#### Inner Loop: Task Branches (Unregistered)

**When**: Daily coding work. These are ephemeral and do NOT touch the registry.

**Steps**:
1. Checkout from Feature Branch: `git checkout -b task/{feature}/{task-name}`
2. Implement code.
3. Tick the finished tasks. Run **Reflect** (see below) if the work changed course.
4. Prepare the PR with the `cicadas-pr-prep` skill if you have it, then open a **PR** against the feature branch using `python src/cicadas/scripts/cicadas.py open-pr`. Include in the PR description:
   - What was implemented
   - **Changes from the request**: any amendments recorded
   - Test results
5. **Review Gate**: Code review and security review each go to an agent that did not build the work. It sees the original request, the plan and the diff, and its verdict (`PASS`, `PASS WITH NOTES`, `BLOCK`) is recorded in `checks.jsonl`. A `BLOCK` stops the PR until a later review that was given what was blocked passes. Findings are never committed.
6. Builder reviews and approves the PR.
7. Merge the PR into the feature branch. Delete the task branch.

#### Inner Loop: Reflect (Agent Operation)

**Purpose**: Tell partitions that are not built yet about a change of course. It does not document finished work; canon does that.

**Trigger**: A partition finishes, or changes course partway.

**Action (Agent)**:
1. Ask: would an unfinished partition build the wrong thing if it followed the specs as written?
2. If not, tick the finished tasks and leave the specs alone.
3. If so, correct only the lines of `approach.md` and `tasks.md` that the remaining work relies on, and **Signal** partitions already underway.
4. Record a departure from the request or from a design decision with `python src/cicadas/scripts/cicadas.py amend`, in every case. The original wording stays and the amendment says what changed, why, and who approved it. `requirements.md` is frozen.

**This is NOT a script** — it is an LLM reasoning + file editing operation performed by the agent.

#### Phase Reset and Partition Reset

Approved spec boundaries and partition starts are also reset points:

- **Phase Reset**: after PRD, UX, Tech, Approach, or Tasks approval, carry forward the approved front matter and the indexed sections needed by the next phase rather than the full drafting dialogue
- **Partition Reset**: when starting a partition, default to that partition's `approach.md` and `tasks.md` sections; do not load unrelated partitions unless ambiguity or conflict requires it

As with Branch Reset, the method may ask the host to clear or compact context when supported, but approved on-disk state remains authoritative either way.

### Phase 4: Coordination (Signals)

**Problem**: Feature A changes an API signature that Feature B depends on. Feature B's developer needs to know.

**Action (Script)**: `python src/cicadas/scripts/cicadas.py signal "Changed Auth API: renamed login() to authenticate()"`

**Effect**:
- Appends a timestamped signal to the Initiative entry in `registry.json`.

**Reception**:
- `python src/cicadas/scripts/cicadas.py status` surfaces unacknowledged signals.
- The Agent should check for signals when performing a **Check Status** operation and assess their relevance.

### Phase 5: Initiative Completion (Outer Loop: Canon Update & Archive)

**Trigger**: All feature branches for the initiative are merged into the initiative branch.

Synthesis and archiving are **outer loop functions** — they happen once, when all inner loops are done. Before synthesis, a reviewer (ideally a different model with a fresh context) compares the code with the original request and lists every difference, following `src/cicadas/emergence/final-check.md`.

#### Step 1: Prepare the Initiative Branch

1. Make sure every feature is merged into `initiative/{name}` and the code is final.
2. If `main` has moved, merge or rebase it into the initiative branch. If canon files conflict, resolve by re-synthesizing (Step 2) — canon is *replaced*, not merged.

**Why synthesize on the initiative branch**: Once the features are merged, the initiative branch's code is exactly what will land on `main`, so canon synthesized from it describes the merged result. Doing it *before* the PR means a single PR carries code + canon + archive, and nothing has to be committed to `main` afterward. Canon is still written only once, at completion — never on `feat/` or `task/` branches during development.

#### Step 2: Update Canon on the Initiative Branch (Agent Operation)

**Inputs**:
- The complete codebase on the initiative branch (all feature code merged)
- Active specs from `.cicadas/active/{initiative}/` (the original plan plus its amendments; where they differ from the code, the code wins)
- Existing canon from `.cicadas/canon/` (may be empty on greenfield)
- Change ledger from `.cicadas/index.json`

**Outputs**:
- `canon/product-overview.md` (Goals, Personas, Metrics)
- `canon/ux-overview.md` (Design Principles, Patterns, Flows)
- `canon/tech-overview.md` (Architecture, Components, API, Schema)
- `canon/summary.md` for compact branch-start context
- For adaptive repos: `canon/repo.json`, `canon/repo-tree.jsonl`, and `canon/repo-context.md`
- Module-level snapshots in `canon/modules/` for regular repos when useful
- Slice packs in `canon/slices/` for large and mega repos

**Protocol**:
1. **Read**: Code on the initiative branch, active specs, existing canon, change ledger.
2. **Synthesize**: Write canon to reflect the *new reality* of the code. On greenfield, create from scratch. On subsequent initiatives, update existing canon.
   - `normal-repo`: broad canon synthesis remains the default.
   - `large-repo` / `mega-repo`: use targeted reconcile. Update touched slices first, expand to neighboring slices only when boundaries, interfaces, or invariants changed, and refresh top-level orientation docs only when durable repo-wide truth changed.
3. **Crucial**: Extract "Key Decisions" from the active specs and embed them in canon. This preserves the "why" before the specs are archived.
4. **Verify**: Ensure the new canon accurately describes the code as it exists *now* on the initiative branch.

Use the prompt in `src/cicadas/templates/synthesis-prompt.md` to guide this process.

**Builder review**: The Builder reviews the synthesized canon before proceeding.

#### Step 3: Archive, Commit & PR

1. Run: `python src/cicadas/scripts/cicadas.py archive {initiative-name} --type initiative` — moves all active specs to `archive/` and deregisters the initiative.
2. Add the index entry: `python src/cicadas/scripts/cicadas.py update-index --branch {initiative-name} --summary "..."`.
3. Commit canon + archive on the initiative branch and push.
4. Prepare the PR with the `cicadas-pr-prep` skill if you have it, then open it to `main` (`open-pr`). The Builder reviews and merges it.
5. Delete the initiative branch locally and on remote.

**Result**: `main` receives the initiative as one PR containing code, canon, and archive. There is no follow-up commit.

---

## Part 4: Reference Guides

### Guide 1: Bootstrapping an Existing Project
When starting Cicadas on a codebase that already has code:
1. **Initialize**: Run `python src/cicadas/scripts/cicadas.py init`.
2. **Reverse Engineer**: Follow `src/cicadas/REVERSE_ENGINEERING.md` for disciplined code discovery.
3. **Analyze**: Identify core modules and architectural patterns.
4. **Draft Canon**:
    - Run adaptive scan/bootstrap to classify the repo and seed orientation docs.
    - For `normal-repo`, keep the canon flat and add module snapshots only where they improve local understanding.
    - For `large-repo` / `mega-repo`, seed a small set of lazy `slices/` packs and deepen them later on first real use.
5. **Seed Index**:
    - Run `python src/cicadas/scripts/cicadas.py update-index --branch "bootstrap" --summary "Initial bootstrap"`.

### Guide 2: Canon Synthesis (The LLM's Core Task)
**When to run**: At initiative completion, on `main`, after the code merge. NOT per-feature-branch.
**Goal**: Produce canon that reflects the *complete reality* of the code being merged.

**Protocol**:
1. **Read**:
    - The codebase on `main` (now includes all initiative code).
    - The active specs in `.cicadas/active/{initiative}/` (the original plan plus its amendments; the code wins).
    - The existing canon in `.cicadas/canon/` (may be empty on greenfield).
    - The change ledger in `.cicadas/index.json` (for feature branch summaries).
2. **Synthesize**:
    - On greenfield: create canon from scratch.
    - On subsequent initiatives: update existing canon — overwrite, don't merge.
    - Update `product-overview.md` if product scope changed.
    - Update `tech-overview.md` if architecture changed.
    - For `normal-repo`, update relevant `modules/{name}.md` files when needed.
    - For `large-repo` / `mega-repo`, reconcile touched `slices/{name}/` packs first and expand only when the initiative changed interfaces, boundaries, or invariants.
    - **Crucial**: Extract "Key Decisions" from the active specs and embed them in canon. This preserves the "why" before the specs are archived.
3. **Verify**: Ensure the new canon accurately describes the code as it exists *now* on the initiative branch.
4. **Builder review: Present canon for review before archiving and committing.

### Guide 3: Conflict Resolution
Run: `python src/cicadas/scripts/cicadas.py check`

**Interpreting Output**:
- **Module Overlap**: Another branch is touching the same modules. *Action*: Check their active specs, coordinate.
- **Signals**: Another branch broadcast a change. *Action*: Assess relevance and update your approach.
- **Main Updates**: New commits on main. *Action*: Rebase your branch.
- **Registry Desync**: Branch not registered. *Action*: Run `python src/cicadas/scripts/cicadas.py branch ...` to register it.

### Guide 4: Agent Guardrails
1. **No Unplanned Work**: Never start writing code until you have a reviewed `tasks.md`.
2. **Branch Only**: Only implement code on a registered feature branch, fix branch, tweak branch, or a task branch off of one.
3. **Hard Stop**: After drafting specs, STOP and wait for the Builder to approve. After synthesis, STOP and wait for the Builder to review canon.
4. **Tool Mandate**: NEVER manually edit `registry.json`. ALWAYS use the scripts.
5. **Merge Boundaries**: A per-initiative `lifecycle.json` defines PR boundaries and step lists, with `python src/cicadas/scripts/cicadas.py open-pr` refusing on a recorded code or security `BLOCK`.
6. **Specs Travel One Way**: Never rewrite a spec to match finished code. Record a change to an approved document with `amend`, and list the changes in the PR description.
7. **Canon Only at Completion**: Write to `.cicadas/canon/` only at completion, once, on the integration branch (initiative, fix, tweak, or skill) immediately before opening the PR. Never on `feat/` or `task/` branches during development.

### Guide 5: Agent Autonomy Boundaries
The Agent handles all ceremony behind natural-language commands from the Builder. Some actions are autonomous; others require Builder confirmation.

| Action | Autonomy | Rationale |
|--------|----------|----------|
| **Reflect** | Autonomous | It only passes on what unfinished work needs. |
| **Signal** | Autonomous | The Agent assesses cross-branch impact and signals when needed. |
| **Semantic Intent Check** | Autonomous | Conflict detection is informational. |
| **PR creation** | Autonomous | The Agent opens PRs with a summary and the changes from the request. |
| **PR merge** | **Builder approval** | Code review is a human gate. |
| **Synthesis** | Autonomous (execution) | The Agent produces canon, but... |
| **Canon commit** | **Builder approval** | ...canon must be reviewed before committing (on the initiative branch, before the PR). |
| **Archive** | **Builder approval** | Archiving is irreversible — specs move to archive after Builder confirms canon. |

### Guide 6: Builder Commands
The Builder interacts via natural-language commands. The Agent handles all scripts, git operations, and agentic operations behind the scenes.

- **"Initialize cicadas"**: Runs `python src/cicadas/scripts/cicadas.py init`. Sets up `.cicadas/` structure.
- **"Kickoff {name}"**: Runs `python src/cicadas/scripts/cicadas.py kickoff`. Promotes drafts, registers initiative, creates the initiative branch/worktree.
- **"Start feature {name}"**: Semantic check + `python src/cicadas/scripts/cicadas.py branch`. Creates feature branch from initiative branch, registers, checks conflicts.
- **"Implement task {X}"**: Creates task branch, implements, ticks the task, opens PR.
- **"Signal {message}"**: Runs `python src/cicadas/scripts/cicadas.py signal`. Broadcasts change to initiative.
- **"Complete feature {name}"**: Runs `python src/cicadas/scripts/cicadas.py update-index`. Merges feature branch into initiative branch.
- **"Complete initiative {name}"**: On the initiative branch, updates canon, archives specs, commits, and opens the single PR to `main`.

---

## Part 5: Workflow Quick Reference

### Scripts (Deterministic)

| Phase | Command | Action |
|-------|---------|--------|
| **Init** | `python src/cicadas/scripts/cicadas.py init` | Bootstrap project structure |
| **Kickoff** | `python src/cicadas/scripts/cicadas.py kickoff {name} --intent "..."` | Promote drafts, register initiative |
| **Feature** | `python src/cicadas/scripts/cicadas.py branch {name} --intent "..." --modules "..." --initiative {name}` | Register feature branch |
| **Status** | `python src/cicadas/scripts/cicadas.py status` | Show global state & signals |
| **Check** | `python src/cicadas/scripts/cicadas.py check` | Check for conflicts & updates |
| **Signal** | `python src/cicadas/scripts/cicadas.py signal "{message}"` | Broadcast to initiative |
| **PR** | `python src/cicadas/scripts/cicadas.py open-pr` | Reads review target and creates PR |
| **Archive** | `python src/cicadas/scripts/cicadas.py archive {name}` | Expire active specs & initiative |
| **Log** | `python src/cicadas/scripts/cicadas.py update-index --branch {name} --summary "..."` | Record history |
| **Prune** | `python src/cicadas/scripts/cicadas.py prune {name} --type {branch\|initiative}` | Rollback & restore to drafts |

### Agent Operations (LLM)

| Operation | Trigger | Action |
|-----------|---------|--------|
| **Semantic Intent Check** | Before starting a feature branch | Analyze registry intents for logical conflicts |
| **Reflect** | When a partition finishes or changes course | Correct only what unfinished partitions rely on; amend approved documents |
| **Final Check** | After all features merge, before canon | Compare the code with the original request and the amendments |
| **Signal Assessment** | After Reflect, during status check | Evaluate cross-branch impact. Signal autonomously if needed. |
| **Synthesis** | At initiative completion, on the initiative branch before the PR | Update canon from code + active specs. Full for normal repos; targeted reconcile for large/mega repos. Requires Builder review. |

### File Locations
- Orchestrator: `src/cicadas/`
- Artifacts: `.cicadas/`
- Agent Manual: `src/cicadas/SKILL.md` (core), with `src/cicadas/operations/` and `src/cicadas/reference/cli.md`

---

## Part 6: Known Issues & Future Directions

Issues identified through dry-run exercises (greenfield, brownfield, and parallel multi-developer scenarios). These are documented limitations of the current method — not blockers, but areas to improve as real-world usage reveals patterns.

### 8.1 Synthesis

| # | Issue | Severity | Mitigation |
|---|-------|----------|------------|
| S1 | **Greenfield bootstrap mode**: First synthesis creates canon from scratch — different from update synthesis. The synthesis prompt needs to handle both modes. | Medium | Detect empty `canon/` and switch to creation mode automatically. |
| S2 | **Update synthesis fidelity**: On brownfield, the LLM must distinguish "preserve this" from "update this." Risk of accidentally dropping existing canon content. | High | Synthesis should output a change plan (sections added/modified/untouched) before writing. Builder reviews the plan. |
| S3 | **Context window pressure**: Synthesis reads the entire codebase + active specs + existing canon + change ledger. On mature projects, this exceeds context limits. | High | Prioritize by module. Synthesize module-by-module rather than holistically. Use code summaries rather than full source. |
| S4 | **Unchanged module verification**: Synthesis should verify that modules declared "unchanged" truly are — by diffing source code against existing module snapshots. | Medium | Add a verification pass to the synthesis prompt. |
| S5 | **Canon diff review**: Builders review synthesis output as full files. A diff view (old canon → new canon) would be dramatically faster. | Low | Tooling improvement — generate a git diff of `canon/` after synthesis, before commit. |

### 8.2 Canon Lifecycle

| # | Issue | Severity | Mitigation |
|---|-------|----------|------------|
| C1 | **Canon accumulation**: Canon grows each initiative but never shrinks. Key Decisions span all historical initiatives. Over time, canon drifts toward exhaustive reference docs. | Medium | Tag Key Decisions with the initiative that produced them. Add a "prune" pass to synthesis — remove obsolete sections. |
| C2 | **Intermediate plan states lost**: `approach.md` and `tasks.md` may be edited for unfinished work. | Low | The approved originals are kept in `original/` and amendments are never removed. Git history has the rest. |

### 8.3 Coordination & Signals

| # | Issue | Severity | Mitigation |
|---|-------|----------|------------|
| X2 | **Stale canon at Emergence for concurrent initiatives**: Builder B drafts specs against current `main` canon, but another initiative may be modifying the same modules. Specs are drafted against outdated context. | Medium | During Emergence, the Agent should read not just canon but also the active specs of in-flight initiatives — surfacing planned changes to shared modules. |
| X3 | **Active specs are initiative-scoped**: At synthesis time, the LLM reads only its own initiative's specs. If Initiative B merges before Initiative A, B's synthesis won't have A's key decisions (since A hasn't synthesized yet). | Low | Synthesis prompt should read active specs from *all* in-flight initiatives, not just its own. |

### 8.4 Branching & Merging

| # | Issue | Severity | Mitigation |
|---|-------|----------|------------|
| B1 | **Rebase timing is undefined**: The method doesn't prescribe when initiative branches should rebase against `main`. | Low | Recommend: rebase before starting each new feature branch within the initiative. Document as a best practice. |
| B2 | **Initiative merge ordering**: When two initiatives finish simultaneously, merge order affects which synthesis sees which canon. | Low | Rule of thumb: merge in completion order. If truly simultaneous, coordinate between builders. |
| B3 | **Migration ordering across initiatives**: Parallel initiatives adding database migrations create migration sequence conflicts at rebase/merge. | Medium | Use timestamp-based migration naming, or add a central sequence counter to `registry.json`. |
| B4 | **Shared `tasks.md` conflict risk**: `tasks.md` at the initiative level. Two parallel branches Reflecting simultaneously could create merge conflicts. | Low | Split tasks into per-partition sections with clear markers, or per-branch task files. |

### 8.5 Scripts & Tooling

| # | Issue | Severity | Mitigation |
|---|-------|----------|------------|
| T2 | **Initiative kickoff depends on git metadata writes**: Environments that can edit the worktree but not `.git` internals can promote specs without creating the initiative branch or worktree. | Medium | Detect git permission failures explicitly and offer a sequential single-worktree fallback or a clear retry path with elevated git access. |
| T3 | **`branch.py` should enforce parent branch**: Forks from current HEAD. A `--from` flag (defaulting to the linked initiative branch) would prevent mistakes. | Low | Add `--from` flag to `branch.py`. |

### 8.6 Process & Ergonomics

| # | Issue | Severity | Mitigation |
|---|-------|----------|------------|
| P1 | **Overhead for solo builders**: Full ceremony (registrations, intent checks, Reflect, PRs) is significant for one person. | Low | Document a "light mode": fewer partitions, combined steps, optional PRs for solo. |
| P2 | **No explicit test phase**: The method doesn't prescribe where testing fits in the lifecycle. | Low | Tasks should include acceptance criteria. Task branches aren't merge-ready until tests pass. Document as convention. |
| P3 | **Module boundary crossings on brownfield**: Existing code has implicit ownership. Modifications to shared components outside a feature's declared modules need special attention. | Low | Reflect already flags these. Formalize as a "boundary crossing" annotation in PRs. |

---

_Copyright 2026 Cicadas Contributors_
_SPDX-License-Identifier: Apache-2.0_
