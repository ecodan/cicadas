# Cicadas: The Definitive Guide (v2.1)

Welcome to the Cicadas methodology. This guide explains how to install Cicadas, initialize your project, and follow the Cicadas workflow for both new and existing codebases.

---

## 🚀 Installation & Setup

### 1. Install Cicadas

**One-liner** (requires Python 3.11+, `curl`, `unzip`, and a `git` repo):

```bash
curl -fsSL https://raw.githubusercontent.com/ecodan/cicadas/master/install.sh | bash
```

This will:
1. Check for Python 3.11+ (and print OS-specific guidance if missing)
2. Download and extract Cicadas into `.cicadas-skill/cicadas/` (configurable with `--dir`)
3. Initialize the `.cicadas/` workspace
4. Optionally set up your AI coding agent integration

**With agent integration** (skips interactive prompt):
```bash
# Claude Code
curl -fsSL https://raw.githubusercontent.com/ecodan/cicadas/master/install.sh | bash -s -- --agent claude-code

# Codex
curl -fsSL https://raw.githubusercontent.com/ecodan/cicadas/master/install.sh | bash -s -- --agent codex

# Cursor
curl -fsSL https://raw.githubusercontent.com/ecodan/cicadas/master/install.sh | bash -s -- --agent cursor

# Rovodev
curl -fsSL https://raw.githubusercontent.com/ecodan/cicadas/master/install.sh | bash -s -- --agent rovodev
```

**All flags:**
```
--dir <path>     Install location (default: .cicadas-skill/cicadas/)
--agent <list>   Agent integrations: claude-code, antigravity, cursor, rovodev, codex, none (comma-separated)
--update         Re-download skill files only; never touches .cicadas/
```

**Supported agent integrations:**

| Agent | What gets created |
|-------|------------------|
| `claude-code` | `.claude/skills/cicadas` → symlink to install dir |
| `antigravity` | `.agents/skills/cicadas` → symlink to install dir |
| `cursor` | `.cursor/rules/cicadas.mdc` (one combined file: `SKILL.md` and the operations and reference files) |
| `rovodev` | `.rovodev/skills/cicadas` → symlink to install dir |
| `codex` | `$CODEX_HOME/skills/cicadas` or `~/.codex/skills/cicadas` → symlink to install dir |

**Where implementation guardrails come from:** `CLAUDE.md` is used only by **Claude Code** (it lists commands, architecture, and points to `implementation.md` in the skill dir). **Cursor** and other environments do not use `CLAUDE.md`; they get lifecycle and implementation rules from the **skill file** (`SKILL.md` / `cicadas.mdc`) alone. The skill includes an "Implementation agent rules" section so the same guardrails apply in every environment.

**Codex behavior:** Claude Code uses the repo-local `.claude/skills/cicadas` link. Codex uses a global skill install at `$CODEX_HOME/skills/cicadas` or `~/.codex/skills/cicadas`, while each repo still keeps its own `.cicadas/` workspace. Restart Codex after installation so it loads the new skill.

### Installing the skill for any agent harness

`cicadas install-skill` (see the README's "Supported agent harnesses" table) installs the skill into the folder each harness reads, at user scope or with `--project` into the current project:

- `--agent NAMES` takes registry names (`claude-code`, `codex`, `gemini-cli`, `opencode`, `antigravity`, `agents-shared`, and experimental ones such as `cursor`), plus `all` (vendor-confirmed only) and `detected` (only harnesses found on this machine).
- `--detect` and `--doctor [--strict]` are read-only. Doctor reports `current`, `outdated`, `absent`, `missing` (a companion skill is not beside the main one), `shadowed` (a project install overriding a different user install), `legacy` (an older Cicadas location) or `foreign` (not created by Cicadas), with the command that fixes each. `--strict` exits 2 if any problem is found.
- `--uninstall --legacy` removes only Cicadas-created installs at old locations (`~/.codex/skills`, a `.cursor/rules/cicadas.mdc` copy).
- Companion skills install, update and uninstall with the main skill, each in its own folder. `cicadas-pr-prep` prepares a pull request: ask your agent to *"prepare the PR"* and it checks the branch, runs the project's checks, and reports READY, READY WITH NOTES or NOT READY. It is advice; `open-pr` does not require it.
- `--force` replaces a `cicadas` folder that Cicadas did not create. A companion's folder is replaced only when named: `--force cicadas-pr-prep`.
- Project installs are committed with the repo; some harnesses ask you to trust a project before loading its skills.

### 2. Update Cicadas

To refresh the Cicadas skill files without touching your `.cicadas/` workspace:

```bash
bash install.sh --update
```

Or re-run the one-liner with `--update`:
```bash
curl -fsSL https://raw.githubusercontent.com/ecodan/cicadas/master/install.sh | bash -s -- --update
```

---

## 🧠 Core Concepts & Hierarchy

### Branching Model

Cicadas uses a two-layer branching hierarchy to manage concurrent work and ensure documentation integrity:

1.  **Initiative Branch (`initiative/{name}`)**: A long-lived branch created at **Kickoff**. It serves as the integration point for all code in a release. No documentation is synthesized here.
2.  **Feature Branch (`feat/{name}`)**: A registered branch for a specific **Partition** (defined in the Approach). It forks from the Initiative branch and merges back when the partition is complete.
3.  **Task Branch (`task/{feat}/{name}`)**: (Optional) Ephemeral, unregistered branches for individual PRs into a feature branch.

### Terminology

| Term | Definition |
| :--- | :--- |
| **Canon** | Authoritative documentation reverse-engineered from code + rationale. Lives in `.cicadas/canon/`. |
| **Drafts** | Staging area for new requirements before work starts (`.cicadas/drafts/`). |
| **Active Specs** | The living requirements driving current work (`.cicadas/active/`). |
| **Approach** | The strategy doc where you define the **Initiative** and its **Partitions**. |
| **Reflect** | Passing a change of course on to partitions that are not built yet. Specs are never rewritten to match finished code. |
| **Amendment** | A recorded change to an approved spec: the original wording stays, and an entry says what changed, why, and who approved it (`cicadas amend`). |
| **Final Check** | Before the PR, a reviewer (ideally a different model with a fresh context) compares the code with your original request. The report and the PR list every difference. |
| **Code and Security Review** | Run before a partition or a fix/tweak is complete. Each review goes to its own agent that did not build the work (`python src/cicadas/scripts/cicadas.py review code\|security`, or your tool's own subagent). The reviewer sees the original request, the plan and the diff. Verdicts (`PASS` / `PASS WITH NOTES` / `BLOCK`) are recorded in `checks.jsonl`, and `open-pr` refuses on a `BLOCK`. Findings stay on your machine and are never committed. |
| **Signal** | Broadcasting breaking changes to other peer branches. |
| **Synthesis** | Updating Canon on the initiative branch at the end of an initiative, before the PR. Full for normal repos; targeted reconcile for large/mega repos. |
| **Lifecycle** | Per-initiative `lifecycle.json` (in drafts/active) defines PR boundaries (specs, initiatives, features, tasks) and an ordered step list. Created during Approach (for example, `python src/cicadas/scripts/cicadas.py create-lifecycle {name}`). |
| **Status (Merged/Next)** | When lifecycle exists, `python src/cicadas/scripts/cicadas.py status` reports which branches are merged and suggests the next step (git-based; no host API). |
| **Open PR** | `python src/cicadas/scripts/cicadas.py open-pr` opens a PR from the current branch: a link for Bitbucket remotes, otherwise `gh` or `glab` if installed, otherwise manual steps. Optional `--title` and `--body-file`. If `gh` or `glab` fails, its error is shown and the command exits 1. |

---

## 📁 Directory Structure (`.cicadas/`)

```text
.cicadas/
├── config.json        # Local configuration.
├── registry.json      # Global state of active initiatives and feature branches.
├── index.json         # Append-only history of all completed feature branches.
├── canon/             # Authoritative snapshots of the system.
├── drafts/            # Staging area for upcoming initiatives.
├── active/            # Living specs for in-flight work.
└── archive/           # Expired specs from completed initiatives.
```

---

## Starting any initiative, tweak, or bug

Whenever you ask to **start an initiative**, **start a tweak**, or **start a bug**, the agent runs a **start flow** first: name (confirmed even if you already said it) → create draft folder → requirements source and pace (initiatives only) → PR preference → then collect requirements or draft the spec. This keeps the "start" experience repeatable. For initiatives the flow is defined in the skill at `emergence/start-flow.md`, which also keeps a deprecated legacy skill-authoring path for compatibility. For tweaks and bugs it is part of `operations/tweak-fix.md`.

## Compact Context Contract

To keep long-running agent work from bloating context, the five core initiative specs now use a shared machine-readable front matter contract:

- `summary`: compact approved summary of the document
- `modules`: code areas most likely to be touched
- `depends_on`: upstream specs or artifacts this document relies on
- `index`: stable section labels pointing to the detailed headings inside the file

This lets the agent restart from approved file state instead of dragging full drafting conversations forward. Clarify refreshes this front matter as sections are approved, and Reflect corrects it when a change of course affects unfinished partitions.

## Reset Boundaries

Cicadas now treats three moments as context-reset boundaries:

- `Branch Reset`: at branch start, reload `canon/summary.md`, the active spec front matter, and only the indexed sections needed for the current task
- `Phase Reset`: after each approved spec phase, treat the detailed drafting conversation as stale and carry forward only the approved file-backed summaries and indexed sections
- `Partition Reset`: when starting a partition, default to the current partition's approach/tasks sections and avoid loading unrelated partitions unless ambiguity forces it

If the host agent/runtime supports context clearing or compaction, the skill asks it to do that at these boundaries. If not, Cicadas still works because file-backed state remains authoritative.

---

## 🎓 Interactive Tutorial

Cicadas ships with an interactive 7-step walkthrough that shows the complete workflow using mock output — no real code required. It takes about 5 minutes.

### Running the tutorial

**On first `cicadas init`**: Cicadas detects that `.cicadas/` was just created and prompts:

```
Would you like to run the tutorial now? [Y/n]:
```

Type `Y` (or just press Enter) to start immediately.

**Any time after that**, tell your agent:

> 💬 *"Run the Cicadas tutorial"*

Or pass a flag directly to init:

```bash
# Run tutorial without the interactive prompt:
cicadas init --tutorial

# Skip the tutorial prompt entirely:
cicadas init --no-tutorial
```

### What the tutorial covers

The tutorial walks through all 7 steps of the Cicadas workflow with realistic mock CLI output at each step:

| Step | Title | 💬 Agent prompt shown |
| :--- | :--- | :--- |
| 1 | Start an initiative | *"Start an initiative called my-project"* |
| 2 | Define specs (agent-guided) | *(agent-guided — no prompt needed)* |
| 3 | Kickoff the initiative | *"Kickoff the initiative"* |
| 4 | Implement a partition | *"Implement partition 1"* |
| 5 | Code review and complete partition | *"Code review and complete partition"* |
| 6 | Create a PR | *"Create a PR"* |
| 7 | Complete the initiative | *"Complete the initiative"* |

At the end, the tutorial prints the full 7-prompt cheatsheet so you have it handy.

> **Note**: The tutorial is purely informational — it makes no changes to your git state or `.cicadas/` workspace.

---

## ⚙️ Hint Toggling

Cicadas prints contextual next-step hints after key lifecycle commands (kickoff, branch, archive, open-pr, status, etc.). Each hint shows the natural-language agent prompt to use next, formatted in a bordered box.

### Disabling hints globally

Add `"hints": false` to `.cicadas/config.json`:

```json
{
  "hints": false
}
```

Hints are shown by default (no key needed). To re-enable, set `"hints": true` or remove the key entirely.

### Disabling hints for a single command

Pass `--no-hints` to any lifecycle command:

```bash
python src/cicadas/scripts/cicadas.py kickoff my-project --intent "..." --no-hints
python src/cicadas/scripts/cicadas.py status --no-hints
```

### When hints are suppressed automatically

Hints are automatically suppressed when stdout is not a TTY (e.g., piped output, CI environments, script capture). This means CI logs stay clean without any extra configuration.

---

## 🟢 Greenfield: Starting a New Project

1.  **Initialize**: *"Initialize cicadas for this project."*
    - On first run, Cicadas offers the interactive tutorial. Type `Y` to run it.
2.  **Clarify**: *"I want to build [Product Name]. Help me clarify the requirements."* You can provide requirements via **Q&A** (interactive), a **doc** (`.cicadas/drafts/{initiative}/requirements.md`), or a **Loom transcript** (`.cicadas/drafts/{initiative}/loom.md`); the agent fills the PRD from the doc or transcript.
3.  **Draft Appearance**: Use prompts like *"Draft the UX"* and *"Draft the tech design"*.
4.  **Define Strategy (Approach)**: *"Draft the approach."*
    - **Note**: This is where you define the **Partitions** (future Feature Branches).
5.  **Draft Tasks**: *"Draft the tasks."*
6.  **Kickoff**: *"Kickoff [initiative-name]."*
    - Agent promotes drafts to active and creates the **Initiative Branch**.
    - By default work continues in the current workspace. To create a linked initiative worktree, enable it in `.cicadas/config.json` or use `--worktree`.
7.  **Implementation Loop**:
    - **Start Feature**: *"Implement partition [partition-name]."* (Forks from Initiative Branch).
      - Parallel `feat/` partitions still create linked worktrees by default.
      - Lightweight `fix/`, `tweak/`, and `skill/` branches now stay in the current workspace unless config or `--worktree` opts into a worktree.
    - **Reflect**: When a partition finishes or changes course, the Agent corrects what the remaining partitions rely on. If the work departs from what you approved, it records an amendment.
    - **Code and security review**: *"Code review"* — the agent commits, then sends each review to a separate agent. A `BLOCK` from either stops `open-pr` until a later review passes.
    - **Complete Feature**: *"Code review and complete partition"* — merges back to the Initiative Branch.
8.  **Complete Initiative**: *"Complete the initiative."*
    - On the Initiative Branch, updates Canon and **Archives** the specs, then opens the single PR to `main` (code + Canon + archive). No follow-up commit on `main`.
    - `normal-repo` initiatives run the traditional broad synthesis pass.
    - `large-repo` and `mega-repo` initiatives run targeted canon reconcile: touched slices first, neighboring slices only when the work changed interfaces, boundaries, or invariants, and global orientation docs only when repo-wide truth changed.

---

## 🔵 Bootstrap: Migrating a Legacy Project

If you are starting with an existing codebase that lacks Cicadas documentation, use the Bootstrap workflow to bring it into the methodology.

1.  **Initialize**: *"Initialize cicadas for this project."*
2.  **Bootstrap**: *"Bootstrap the baseline Canon."*
    - The Agent autonomously performs code discovery, classifies the repo, writes orientation docs, and seeds only the canon structure appropriate for that scale.
    - `normal-repo`: stays flat and module-oriented.
    - `large-repo` / `mega-repo`: writes `repo.json`, `repo-tree.jsonl`, `repo-context.md`, and a small set of lazy starter `slices/` packs meant to deepen on first real use rather than upfront.
3.  **Reference**: See the **Bootstrap** instruction module in `{cicadas root}/emergence/bootstrap.md` for a deep-dive on legacy migration.

---

## 🟠 Brownfield: New Features (Canon-Aware)

1.  **Read Canon**: The Agent uses existing `.cicadas/canon/` as context automatically.
2.  **Draft Delta**: *"I want to add [Feature X]."* (Agent authors specs aware of the existing system).
3.  **Standard Cycle**: Follow the Approach -> Kickoff -> Feature loop.
4.  **Update Canon**: Synthesis on the Initiative Branch (before the PR) **updates** the existing Canon with the new reality.
    - `normal-repo`: broad/full canon refresh.
    - `large-repo` / `mega-repo`: targeted reconcile of touched slices, neighboring slices only when interfaces or boundaries changed, and top-level orientation only when durable repo-wide truth changed.

---

## 🟡 Lightweight Paths (Fixes & Tweaks)

For trivial changes, Cicadas supports a "fast path" that reduces documentation overhead.

-   **Fix**: An isolated defect with no architectural impact.
-   **Tweak**: A small enhancement requiring < 100 lines of code.

**Workflow**:
1.  **Draft**: *"Draft the buglet"* or *"Draft the tweaklet"*.
2.  **Kickoff**: Promotes the single spec to active.
3.  **Branch**: Forks directly from `main`.
    - Default behavior is to keep work in the current workspace.
    - Pass `--worktree` or enable lightweight worktrees in `.cicadas/config.json` to opt into a linked worktree.
4.  **Review**: Code review and security review must both pass before the work is archived.
5.  **Complete**: Update Canon if the change warrants it and archive on the branch, then open the PR to `main`. You merge it. If you chose no PR, the agent stops and merges only after you say so.
    - **Note**: The PR holds the code and the archived spec. Use `unarchive` if you need to revert and make further changes.

**Aborting a Lightweight Path**: Say *"Abort"* at any point. The agent rolls back the branch and registry entry, and prompts whether to move the promoted spec back to drafts or delete it entirely.

---

## 🤖 Headless Mode (no human actors)

Headless mode lets an agent run the Emergence phase end to end. The CLI owns the run state; the agent writes documents; rubrics and an independent reviewer decide whether a human must look.

Unless `commit=false` is set, a run works in its own linked worktree on `initiative/{name}`, so your checkout is left alone. Use the `workspace` path the commands return; `status` shows the worktree and its owner.

```bash
cicadas headless configure {name} headless=true build_type=auto requirements=requirements.md   # or initiative / tweak / bug; initiative_profile=product|technical|mixed
cicadas headless start {name} --json
cicadas headless next {name} --json            # what to write next; the agent writes it
cicadas headless check {name} --json           # rubric checks; exit 3 = fix and re-check
cicadas headless next {name} --role reviewer   # reviewer writes spec-review.json (see emergence/spec-review.md)
cicadas headless decide {name} --json          # auto_approve -> kickoff, or escalate (exit 10) or blocked (exit 20)
cicadas headless approve {name} [--by who]     # a human or CI approves an escalated run
cicadas headless resume {name}                 # kick off an approved run, or continue after feedback / answers.md
cicadas headless verify {name}                 # exit 0 only when the run ended kicked off
```

Exit codes: 0 ok, 1 failed or invalid use (also abandoned runs), 3 check failed (retry), 10 needs review, 20 blocked (questions in `questions.md`; write `answers.md` and `resume`).

**Safety.** The default policy is `enforce` and needs no setup: a run with no hard trigger auto-approves and kicks off. These always escalate for a human: a protected path, a migration, a new runtime dependency, a suspected directive, module overlap with active work, a reviewer `BLOCK`, unresolved consistency findings, a stale or missing reviewer verdict, a required document the reviewer did not read, and a random 5% sample of runs. Softer signals (reviewer confidence, number of assumptions, build-time dependencies, partitions, tasks) are recorded as warnings and escalate only past an extreme limit that depends on the build type. The default ships with **no protected paths**; set them for sensitive areas.

```bash
cicadas headless policy show [--build-type tweak] [--json]     # the effective policy and where it came from
cicadas headless policy init --profile default|escalate_all    # write .cicadas/review-policy.json (never overwrites without --force)
cicadas headless policy set assumptions.initiative 12          # SIGNAL.BUILD_TYPE[.warn|.extreme]; also mode, sampling.rate, protected_paths
```

`policy init --profile escalate_all` (or a schema 1 policy file with no `mode`) sends every run to an approver, as before. The Gavel evals under `evals/headless/` are advice the maintainer runs on the shipped defaults, not a gate; they do not run on your machine and say nothing about a policy you edit, which is your choice. `kickoff` refuses headless initiatives without an approval for the current spec-set hash. Optional approver allowlist: `headless.approvers` in the policy or in `~/.cicadas/config.json`; when set, `approve --by` is required.

Full agent runbook: `{cicadas-dir}/headless/HEADLESS.md`.

## 🤖 Agents & Skills

- **Emergence Agent**: Authors specs (PRD, UX, Tech, Approach, Tasks).
- **Implementation Agent**: Focuses on `tasks.md` and writing code.
- **Synthesis Agent**: Operates on the Initiative Branch, before the PR, to update the authoritative Canon.

### Registering Cicadas as a Claude Code Skill

To use Cicadas as a native Claude Code skill (enabling auto-invocation and the `/cicadas` slash command), register it by symlinking the skill directory into `.claude/skills/`:

```bash
mkdir -p .claude/skills
ln -s ../../{cicadas-dir} .claude/skills/cicadas
```

Where `{cicadas-dir}` is the relative path from `.claude/skills/` to wherever you installed the Cicadas scripts (e.g., `../../.cicadas-skill/cicadas`).

Alternatively, copy or symlink the directory directly:

```bash
# If installed at the default location:
mkdir -p .claude/skills
ln -s ../../.cicadas-skill/cicadas .claude/skills/cicadas
```

Once registered, Claude Code will automatically load the skill and recognize Cicadas lifecycle commands like "kickoff", "start feature", and "check status".

> [!IMPORTANT]
> The **Code is the single source of truth**. Specs are active inputs that expire once implemented, while Canon is the permanent record synthesized from reality.

---

_Copyright 2026 Cicadas Contributors_
_SPDX-License-Identifier: Apache-2.0_
