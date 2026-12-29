# Cicadas 
**Version 1.3.0**

**Sustainable, Spec-Driven Development (SDD) for human-AI teams.**

Cicadas reverses the traditional relationship between code and documentation. Instead of fighting to keep specifications in sync with code, **Cicadas treats forward-looking docs (PRDs, plans) as disposable inputs** that drive implementation and then expire. Authoritative system documentation is then **reverse-engineered from the code itself** into canonical snapshots.

---

## The Core Concept

1.  **Active Specs are Disposable**: PRDs, designs, and task lists drive implementation but expire when the initiative completes.
2.  **Code is Truth**: The codebase is the only source of truth.
3.  **Work is Coordinated**: Parallel initiatives and features are registered in a registry, allowing parallel work efforts to minimize overlap and clashes.
4.  **Canon is Synthesized**: Authoritative documentation (`canon/`) is generated from the code + the intent of expired specs. It is never manually maintained, and larger repos use a more selective canon structure than smaller ones.
5.  **Specs Travel One Way**: The approved request stays readable to the end. A change to it is recorded as an **amendment**, and the finished work is checked against the original. **Reflect** and **Signal** pass changes of course on to partitions that are not built yet.

---

## Headless mode (agents can drive)

Cicadas can also run with no human present: an agent drives Emergence through `cicadas headless` (rubric-checked documents, an independent reviewer, a policy decision, and a fail-closed approval gate before kickoff). Clean runs auto-approve by default; anything risky waits for a human. Interactive use is unchanged. See [Headless mode](#headless-mode) below and `src/cicadas/headless/HEADLESS.md`.

## Quick Start (first project)

Requires Python 3.11+ and `git`. Install once per machine, then once per project:

```bash
pipx install git+https://github.com/ecodan/cicadas     # or: uv tool install git+https://github.com/ecodan/cicadas
cicadas install-skill --agent all                      # every vendor-confirmed harness, each folder once (see Supported agent harnesses)

cd my-project && git init                              # if it is not a repository yet
cicadas init                                           # creates .cicadas/ and offers the tutorial
```

Then tell your agent: *"start an initiative called my-feature"*. To let an agent run Emergence with no human present, see [Headless mode](#headless-mode-agents-can-drive).

Upgrade with `pipx upgrade cicadas && cicadas install-skill --agent all --update`; remove the skill with `cicadas install-skill --agent all --uninstall`. `--link` symlinks instead of copying (for working from a checkout), `--dry-run` shows what would change, and `--json` prints one JSON object.

The per-project installer below (`install.sh`) remains available if you prefer a project-local copy of the skill.

## Supported agent harnesses

`cicadas install-skill` writes the skill into each harness's skills folder, at user scope (all your projects) or, with `--project`, into the current project (committed with the repo, so teammates get it). A harness is **supported** only when its folder was read on the vendor's documentation page on the date shown; **experimental** entries come from third-party lists, install only when named explicitly, and are skipped by `--agent all` and `--agent detected`. Paths and sources live in `src/cicadas/scripts/harness_registry.py`.

| Agent | User folder | Project folder | Status | Verified |
|-------|-------------|----------------|--------|----------|
| `claude-code` | `~/.claude/skills/cicadas` | `.claude/skills/cicadas` | supported | 2026-12-24 |
| `codex` | `~/.agents/skills/cicadas` | `.agents/skills/cicadas` | supported | 2026-12-24 |
| `gemini-cli` | `~/.agents/skills/cicadas` | `.agents/skills/cicadas` | supported | 2026-12-24 |
| `opencode` | `~/.config/opencode/skills/cicadas` | `.opencode/skills/cicadas` | supported | 2026-12-24 |
| `antigravity` | `~/.gemini/config/skills/cicadas` | `.agents/skills/cicadas` | supported | 2026-12-24 |
| `agents-shared` | `~/.agents/skills/cicadas` | `.agents/skills/cicadas` | supported | 2026-12-24 |
| `cursor` | `~/.cursor/skills/cicadas` | `.cursor/skills/cicadas` | experimental | not yet |
| `rovodev` | `~/.rovodev/skills/cicadas` | none | experimental | not yet |
| `windsurf` | `~/.codeium/windsurf/skills/cicadas` | `.windsurf/skills/cicadas` | experimental | not yet |
| `goose` | `~/.config/goose/skills/cicadas` | `.goose/skills/cicadas` | experimental | not yet |
| `cline` | `~/.cline/skills/cicadas` | `.cline/skills/cicadas` | experimental | not yet |
| `roo-code` | `~/.roo/skills/cicadas` | `.roo/skills/cicadas` | experimental | not yet |
| `kiro` | `~/.kiro/skills/cicadas` | `.kiro/skills/cicadas` | experimental | not yet |
| `junie` | `~/.junie/skills/cicadas` | `.junie/skills/cicadas` | experimental | not yet |
| `copilot` | `~/.copilot/skills/cicadas` | `.github/skills/cicadas` | experimental | not yet |
| `amp` | `~/.config/agents/skills/cicadas` | `.agents/skills/cicadas` | experimental | not yet |

Several harnesses read the shared `~/.agents/skills` folder, so `--agent codex,gemini-cli,agents-shared` writes it once and reports every agent it serves. `agents-shared` also covers any current or future harness that follows the [Agent Skills](https://agentskills.io) `.agents/skills` convention. OpenCode honors `XDG_CONFIG_HOME`.

```bash
cicadas install-skill --detect                          # which harnesses look installed here (read-only)
cicadas install-skill --agent detected                  # install for exactly those (supported ones)
cicadas install-skill --agent claude-code,cursor --project   # into this project; cursor is experimental but named, so it installs
cicadas install-skill --doctor [--project] [--strict]   # check installs (current, outdated, missing, shadowed, legacy); --strict exits 2 on a problem
cicadas install-skill --agent codex --uninstall --legacy     # remove Cicadas-created installs at old locations
```

**Moved locations.** Older versions installed Codex at `~/.codex/skills` (Codex's documentation lists only `~/.agents/skills`) and Cursor as a `.cursor/rules/cicadas.mdc` copy of `SKILL.md`. Run `cicadas install-skill --doctor` to see any such install marked `legacy`, install at the new location, then remove the old one with `--uninstall --legacy`. Nothing is moved or deleted automatically, and files Cicadas did not create are never touched. Antigravity now installs to `~/.gemini/config/skills`, which its App, CLI and IDE all read; an older install at `~/.agents/skills` keeps working for the App and CLI.

**Companion skills.** Cicadas ships more than one skill. `cicadas-pr-prep` checks a branch before you open a PR, runs the project's own checks, and writes the title and description from the evidence. It works on any git branch. `install-skill` puts it beside the main skill in every folder above (`.../skills/cicadas-pr-prep`), and updates and uninstalls both together. If you have only the main skill, `--doctor` reports the companion as `missing` and any `install-skill` run adds it.

A folder Cicadas did not create is always skipped. `--force` replaces such a `cicadas` folder only; to replace a companion's folder, name it: `--force cicadas-pr-prep`.

The `install.sh` project-local installer below has its own agent list. It links companion skills beside the main link, also on `--update`, and leaves any folder or link it did not create in that place.

## Getting Started

### Installation

**One-liner** (requires Python 3.11+ and `git`):

```bash
curl -fsSL https://raw.githubusercontent.com/ecodan/cicadas/master/install.sh | bash
```

This downloads Cicadas into `.cicadas-skill/cicadas/`, initializes the `.cicadas/` workspace, and optionally sets up agent integrations. Re-running initialization is idempotent: existing registry, index, config, and active state are preserved.

**With agent integration:**
```bash
# Claude Code
curl -fsSL https://raw.githubusercontent.com/ecodan/cicadas/master/install.sh | bash -s -- --agent claude-code

# Codex
curl -fsSL https://raw.githubusercontent.com/ecodan/cicadas/master/install.sh | bash -s -- --agent codex

# Cursor
curl -fsSL https://raw.githubusercontent.com/ecodan/cicadas/master/install.sh | bash -s -- --agent cursor

# Rovodev
curl -fsSL https://raw.githubusercontent.com/ecodan/cicadas/master/install.sh | bash -s -- --agent rovodev

# Multiple agents
curl -fsSL https://raw.githubusercontent.com/ecodan/cicadas/master/install.sh | bash -s -- --agent claude-code,codex
```

**Custom install directory:**
```bash
bash install.sh --dir tools/cicadas --agent claude-code
```

**Update Cicadas files** (preserves your `.cicadas/` workspace):
```bash
bash install.sh --update
```
- or - 
```bash
```

**Supported agents:**

| Agent | Integration |
|-------|------------|
| `claude-code` | `.claude/skills/cicadas` symlink (uses project `CLAUDE.md` if present) |
| `antigravity` | `.agents/skills/cicadas` symlink |
| `cursor` | `.cursor/rules/cicadas.mdc` (one combined file: `SKILL.md` and every operations and reference file; guardrails are in the skill) |
| `rovodev` | `.rovodev/skills/cicadas` symlink |
| `codex` | `$CODEX_HOME/skills/cicadas` or `~/.codex/skills/cicadas` symlink (restart Codex after install) |
| `none` | Skip; configure manually |

**Codex note:** Unlike Claude Code's repo-local `.claude/skills/cicadas` integration, Codex installs Cicadas into your Codex skills directory and continues to use the repo's `.cicadas/` workspace per project. Restart Codex after installation so it picks up the new skill.

**Requirements:** Python 3.11+, `curl`, `unzip`, `git`

---

### Your First Time: Run the Tutorial

After installing, run the interactive tutorial to see the full Cicadas workflow in about 5 minutes:

> 💬 **Tell your agent:** *"Run the Cicadas tutorial"*

Or, if you initialized Cicadas yourself and skipped the prompt:

> 💬 **Tell your agent:** *"cicadas tutorial"*

The tutorial walks you through all 7 steps with mock output so you know exactly what to expect before touching real code.

---

## The Workflow

Cicadas is designed to be driven entirely through natural-language agent prompts — you rarely need to type a CLI command yourself. Here is the full 7-step flow.

### Step 1 — Start an initiative

Tell your agent what you want to build. Cicadas creates a draft folder and begins an agent-guided spec authoring session.

> 💬 **Tell your agent:** *"Start an initiative called \<name\>"*

The agent runs a brief start flow (confirms the name, sets up your PR preference) and then moves into spec drafting.

#### What type of initiative?

Not all work needs the full spec suite. Choose the path that matches the scope of the change:

| Type | When to use | Specs required | Prompt                                      |
| :--- | :--- | :--- |:--------------------------------------------|
| **Full Initiative** | A meaningful new feature, significant refactor, or cross-cutting change | Full suite: PRD → UX → Tech → Approach → Tasks | *"Start an initiative called \<name\>"*     |
| **Tech Initiative** | A technical change with no user-facing UX (e.g. infra, migration, performance) | PRD → Tech → Approach → Tasks (UX skipped) | *"Start a tech initiative called \<name\>"* |
| **Tweak** | A small improvement, < ~100 lines | Single compact tweaklet doc | *"Start a tweak called \<name\>"*           |
| **Bug** | An isolated defect fix | Single compact buglet doc | *"Start a bug fix called \<name\>"*         |

Tweaks and bugs bypass the full Emergence phase — the agent drafts a single lightweight doc and moves straight to implementation. They also fork directly from `main` rather than creating a dedicated initiative branch.

### Step 2 — Define specs (agent-guided)

Your agent guides you through five spec documents, one at a time — each approved before the next begins:

- **PRD** — What and why (problem, users, success criteria)
- **UX** — Experience and interaction flow
- **Tech Design** — Architecture, components, data flow
- **Approach** — Partitions (the feature branches you will implement)
- **Tasks** — Ordered, testable checklist grouped by partition

You review and approve each document. No raw CLI commands needed at this step — the agent handles everything.

### Step 3 — Kickoff the initiative

Once specs are approved, kickoff promotes them from drafts to active, registers the initiative, and creates the initiative branch.

> 💬 **Tell your agent:** *"Kickoff the initiative"*

### Step 4 — Implement a partition

Your agent implements one partition (feature branch) at a time: creates task branches, writes code, and marks tasks complete as it goes. If the work must depart from what you approved, it records an amendment with the reason instead of rewriting the spec.

> 💬 **Tell your agent:** *"Implement partition \<name\>"*

Repeat for each partition defined in your Approach. Partitions that don't depend on each other can run in parallel.

### Step 5 — Code review and complete the partition

Before merging, a second agent that did not build the work reviews it: once for code (specs, correctness, quality) and once for security. A `block` from either stops `open-pr`. Then the partition merges into the initiative branch.

> 💬 **Tell your agent:** *"Code review and complete partition"*

Repeat Steps 4–5 for each partition.

#### Run a review yourself

On any Cicadas project, from the branch to review:

```bash
python {cicadas-dir}/scripts/cicadas.py review code
python {cicadas-dir}/scripts/cicadas.py review security
```

- The reviewer is a new session of your agent tool that can read the repository and change nothing. Claude Code is the supported tool today.
- It gets the original request, the plan and the diff. With no initiative for the branch, it reviews against the default branch and records nothing.
- Set the model once with `cicadas.py init --review-model <model or auto>`; it is saved in `~/.cicadas/config.json`, and a project's `.cicadas/config.json` can override it.
- Exit codes: 0 pass, 1 block, 2 could not run.
- `--base` reviews part of a branch. A pass on part of a branch is not recorded; a block is.
- Reports stay on your machine, in ignored `reviews/` folders. They point at flaws, so Cicadas never commits them. Only the verdict is committed.

### Step 6 — Create a PR

When all partitions are complete, the agent opens a pull request from the initiative branch to `main`.

> 💬 **Tell your agent:** *"Create a PR"*

Review and merge the PR in your usual code review tool.

### Step 7 — Complete the initiative

Once all partitions are merged into the initiative branch, the agent synthesizes updated Canon documentation and archives the active specs on that branch, then opens a single PR to `main` containing code, Canon, and archive. Nothing is left to commit after the merge.

Before the PR, the finished code is compared with your original request, ideally by a different model with a fresh context. The report and the PR list every difference, including any the builder did not record. `cicadas amend {name} --check` tells you whether a spec was reworded silently.

At completion the agent also writes a build report and links to it instead of a long summary. `cicadas report {name}` writes one HTML page: what was built, whether it can be trusted and what is left for you to do. Test runs and reviews are saved with `cicadas record`. Run the report at any time.

> 💬 **Tell your agent:** *"Complete the initiative"*

---

### Context Reset Discipline

Cicadas treats branch starts, approved spec boundaries, and partition handoffs as **reset points**. The skill tells the agent to:

- Prefer approved file-backed state over prior chat history.
- Reload from `canon/summary.md`, then `canon/repo-context.md` when present, plus spec front matter and indexed sections first.
- Opportunistically clear or compact conversational context when the host supports it, without relying on that behavior for correctness.

---

### Quick Reference — 7 Agent Prompts

| Step | What happens | 💬 Tell your agent |
| :--- | :--- | :--- |
| **1 — Start** | Creates draft folder, runs start flow | *"Start an initiative called \<name\>"* |
| **2 — Spec** | Agent-guided PRD → UX → Tech → Approach → Tasks | *(agent-guided — no prompt needed)* |
| **3 — Kickoff** | Promotes specs, creates initiative branch | *"Kickoff the initiative"* |
| **4 — Build** | Implements partition on a feature branch | *"Implement partition \<name\>"* |
| **5 — Complete partition** | Code review + merge to initiative branch | *"Code review and complete partition"* |
| **6 — PR** | Opens pull request to `main` | *"Create a PR"* |
| **7 — Complete** | Synthesizes Canon, archives specs | *"Complete the initiative"* |

> **Tip**: run 💬 *"Check status"* at any time to see what Cicadas suggests as the next step.

---

## Project Structure

The **Cicadas** toolset manages the `.cicadas/` directory:

```text
.
├── src/
│   └── cicadas/                # The Cicadas orchestrator (scripts & agents)
└── .cicadas/
    ├── canon/                  # Authoritative, generated checks
    │   ├── product-overview.md
    │   ├── tech-overview.md
    │   ├── summary.md
    │   ├── repo.json           # Adaptive repo metadata when scan/classification is enabled
    │   ├── repo-tree.jsonl     # Streamable machine inventory for deeper structural inspection
    │   ├── repo-context.md     # Compact routing/reload artifact for agents
    │   ├── modules/            # Module-level snapshots for regular repos when needed
    │   └── slices/             # Seeded canon slices for large/mega repos
    ├── active/                 # Live specs for in-flight initiatives
    │   └── {name}/
    │       └── events.jsonl    # Append-only event log (lifecycle + agent events)
    ├── drafts/                 # Staging area for new initiatives
    ├── archive/                # Expired specs (historical record)
    └── registry.json           # Active initiatives & branch registry
```

### Headless mode

Agents can run Emergence with no human in the loop: `cicadas headless start {name}` creates a CLI-owned run, `next`/`check` walk the agent through each document with rubric checks, an independent reviewer writes a verdict, and `decide` either auto-approves and kicks off a clean run, or escalates (exit 10). The default policy is `enforce` with hard triggers (migrations, new runtime dependencies, protected paths, directives, module overlap, a reviewer block, unresolved findings, a stale verdict, a document the reviewer did not read, and 5% random sampling) that always escalate; softer signals such as assumption count only warn. Inspect or change it with `cicadas headless policy show|init|set`. `kickoff` refuses to run for headless work without a recorded approval. The Gavel evals under `evals/headless/` are advisory checks the maintainer runs on the shipped defaults. See `src/cicadas/headless/HEADLESS.md` and the user guide.

### Additional Resources

For the full practitioner reference (all commands, flags, brownfield/bootstrap flows, and advanced configuration), see:

📘 **[Cicadas User Guide](docs/cicadas-user-manual.md)**

For a comparison of the Cicadas Method to other approaches, see:

📘 **[SDD Comparison](docs/sdd-comparison.md)**


---





## License

Cicadas is licensed under the [Apache License 2.0](LICENSE).
Copyright 2026 Cicadas Contributors

This product includes software developed by Dan and contributors.

---

_Copyright 2026 Cicadas Contributors_
_SPDX-License-Identifier: Apache-2.0_
