# CLAUDE.md

This file provides guidance to **Claude Code** (claude.ai/code) when working with code in this repository. It is not used by Cursor, Antigravity, Rovodev, or other agents — those environments use the Cicadas skill (`SKILL.md` with its `operations/` and `reference/` files, or the combined `cicadas.mdc` for Cursor) alone, which includes the same implementation guardrails.

## Headless mode (agents can drive)

When no human is present and the work is a tweak, bug or initiative with a written requirements file, run Emergence yourself with `cicadas headless`.

- Read `src/cicadas/headless/HEADLESS.md` first. Never ask a human; resolve every question by a preset, a recorded decision in `decisions.md`, or `headless escalate`.
- Loop: `headless next {name} --json`, write the document it names, `headless check {name} --json`; repeat until `drafting_complete`. Then stop.
- Exit codes: 0 ok, 3 check failed (fix and retry), 10 needs review (wait for approval), 20 blocked (questions in `questions.md`), 1 failed.
- The drafting agent never runs `decide`, `approve` or `kickoff`. Default policy is `enforce`: a clean run auto-approves, hard triggers (protected path, migration, new runtime dependency, directive, module overlap, reviewer block, unresolved findings, stale/missing verdict, unread document, sampling) always escalate, and soft signals only warn. `headless policy show|init|set` manages it. With commits enabled a run works in its own worktree; use the `workspace` path the commands return. Interactive mode is unchanged.

## Python / Environment

Tests are written in **`unittest` style** and are commonly run with `uv run pytest`. The project currently declares `pytest` and `pytest-cov` in the dev dependency group in `pyproject.toml`, and recent CLI coverage was verified with `uv run pytest`.

## Commands

**Run all tests:**
```bash
uv run pytest
```

**Run a single test file:**
```bash
uv run pytest tests/test_kickoff.py
```

**Run the context-template regression checks:**
```bash
uv run pytest tests/test_templates.py
```

**Run a single test:**
```bash
uv run pytest tests/test_kickoff.py -k test_basic_kickoff
```

**Run with coverage:**
```bash
uv run pytest --cov=src/cicadas/scripts --cov-report=term-missing
```

**Lint:**
```bash
source .venv/bin/activate && ruff check src/ tests/
```

**Format:**
```bash
source .venv/bin/activate && ruff format src/ tests/
```

**CLI scripts**:
```bash
python src/cicadas/scripts/cicadas.py init
python src/cicadas/scripts/cicadas.py status
python src/cicadas/scripts/cicadas.py check
python src/cicadas/scripts/cicadas.py kickoff {name} --intent "..."
python src/cicadas/scripts/cicadas.py kickoff {name} --intent "..." --worktree
python src/cicadas/scripts/cicadas.py branch {name} --intent "..." --modules "mod1,mod2" --initiative {name}
python src/cicadas/scripts/cicadas.py branch {name} --intent "..." --modules "mod1,mod2" --initiative {name} --worktree
python src/cicadas/scripts/cicadas.py signal "message"
python src/cicadas/scripts/cicadas.py archive {name} --type {branch|initiative}
python src/cicadas/scripts/cicadas.py update-index --branch {name} --summary "..."
python src/cicadas/scripts/cicadas.py create-lifecycle {name}  # optional: --pr-specs, --no-pr-initiatives, etc.
python src/cicadas/scripts/cicadas.py open-pr [--base branch] [--title T] [--body-file F]   # open PR from current branch (Bitbucket URL/gh/glab/manual); exit 1 if the host CLI fails; blocks on BLOCK verdict
python src/cicadas/scripts/cicadas.py review [--initiative name]  # check recorded verdicts (exit 0=PASS, 1=BLOCK, 2=not found)
python src/cicadas/scripts/cicadas.py review code|security [--model M] [--builder-model M] [--base REF]  # second agent reviews this branch (exit 2=could not run)
python src/cicadas/scripts/cicadas.py prune {name} --type {branch|initiative}
python src/cicadas/scripts/cicadas.py abort
python src/cicadas/scripts/cicadas.py history [--output path]
python src/cicadas/scripts/cicadas.py record tests|qa|review|skip|pr {initiative} ...   # save results the report shows
python src/cicadas/scripts/cicadas.py amend {initiative} --doc prd.md --section "..." --now "..." --why "..." --effect loosens --by agent --approved-by separate   # record a change to an approved spec
python src/cicadas/scripts/cicadas.py amend {initiative} --check   # exit 1 if a spec was reworded silently
python src/cicadas/scripts/cicadas.py report {initiative} --changes   # differences from the request, as Markdown
python src/cicadas/scripts/cicadas.py report {initiative} [--output path]   # HTML build report; default report.html in the initiative folder
python src/cicadas/scripts/cicadas.py validate-skill {slug-or-path}
python src/cicadas/scripts/cicadas.py skill-publish {slug} [--publish-dir DIR] [--symlink] [--force]
python src/cicadas/scripts/cicadas.py unarchive {name}
python src/cicadas/scripts/cicadas.py emit-event --initiative {name} --type {event.type} [--data '{json}']
python src/cicadas/scripts/cicadas.py get-events --initiative {name} [--type prefix] [--since ISO] [--last N]
python src/cicadas/scripts/cicadas.py headless configure {name} headless=true build_type=initiative initiative_profile=technical requirements=requirements.md
python src/cicadas/scripts/cicadas.py headless start|next|check|scope|decide|escalate|resume|approve|verify {name} [--json]   # exit 0 ok, 1 failed, 3 retry, 10 needs review, 20 blocked
python src/cicadas/scripts/cicadas.py headless policy show [--build-type T] | init --profile default|escalate_all [--force] | set KEY VALUE [--json]
python src/cicadas/scripts/cicadas.py tutorial
python src/cicadas/scripts/cicadas.py init --tutorial    # run tutorial automatically
python src/cicadas/scripts/cicadas.py init --no-tutorial # skip tutorial prompt
```

## Architecture

Cicadas is a **spec-driven development methodology toolset** for human-AI teams. It consists of two parts:

1. **The Skill** (`src/cicadas/`) — portable CLI scripts and agent instructions that can be dropped into any project.
2. **The State** (`.cicadas/`) — filesystem-based state managed by the scripts, living in the project root.

### `src/cicadas/` Structure

- `scripts/` — the repo-local common CLI lives at `cicadas.py`, with `command_registry.py` mapping subcommands to the underlying deterministic tools. Those tools share `utils.py` for root detection (`get_project_root()`), registry path (`get_registry_dir()` — returns `get_project_root() / ".cicadas"`), shared worktree config (`load_config()`, `worktree_policy()`), branch detection (`get_default_branch()`), JSON I/O (`load_json`/`save_json`), worktree helpers (`create_worktree`, `remove_worktree`, `worktree_path`), and `emit()` (non-fatal event emitter, lazy-imports `emit_event`). `scan_repo.py` classifies repo scale and seeds adaptive canon metadata while excluding local Cicadas workspaces (`.cicadas-skill/`), directories containing `SKILL.md` (SDD installs and skill bundles at arbitrary paths), root-level hidden/underscore dirs matching known SDD tool substrings (`bmad`, `cicadas`, `gsd`, `openspec`), and any paths in `config.json`'s `scan_exclude_paths` from routing inputs, while `synthesize.py` supports targeted initiative-end reconcile for large/mega repos. `emit_event.py` appends typed events to `events.jsonl` with `fcntl.flock` concurrent-write safety; `cicadas.py emit-event` forwards the same flags. `get_events.py` reads and filters `events.jsonl` (exit 0 + empty if absent); `cicadas.py get-events` forwards `--initiative`, `--type`, `--since`, and `--last`. `review.py` checks the recorded code and security verdicts, and with `code|security` runs a separate reviewer through `review_run.py`; `open_pr.py` imports it for the merge gate check. `validate_skill.py` checks an Agent Skill directory against the spec (name charset/length/dir-match, description ≤1024 chars, frontmatter delimiters) using stdlib regex. `skill_publish.py` copies or symlinks an active skill to its `publish_dir` with a pre-publish validation gate. `unarchive.py` restores archived state from metadata snapshots. `install_skill.py` installs the skill into coding-agent skills folders (user or `--project` scope, with `--detect`, `--doctor` and `--uninstall --legacy`); every agent name, path, vendor source and verification date lives in `harness_registry.py`, and `--agent all` only selects vendor-confirmed entries.
- `amendments.py` reads, writes and checks spec amendments against the copies kickoff saves in `original/`; `amend.py` is its command; `report_changes.py` turns them and the final check into the report's list of changes and the `open-pr` checks.
- `report.py` renders the build report; `report_evidence.py` reads the initiative folder, registry, ledger and local git (read only) and holds the gate table (`GATES`). A gate or stage is done only with a record.
- `headless/HEADLESS.md` and `rubrics/` — headless-mode runbook and the per-document rubrics; `scripts/headless*.py`, `run_state.py`, `review_policy.py`, `rubric.py`, `spec_hash.py` implement the driver, policy engine and approval gate. `headless_policy.py` implements `policy show|init|set`; `evals/headless/` (outside the shipped skill) holds the Gavel evals and `advise.py`; the evals are advisory for the maintainer, not a gate, and run with any harness or model.
- `companions/` — skills that install beside the main one. `cicadas-pr-prep` has a `SKILL.md` and `scripts/pr_prep.py`, which imports nothing from Cicadas. `COMPANION_SKILLS` in `install_skill.py` names them; a test checks it against the folders.
- `tools/tuner/` (outside the shipped skill) — the maintainer's tuner: `TUNER.md` runbook and `tune.py` (collect, trial). Reports are throwaway, written under the system temp directory.
- `emergence/` — Markdown instruction modules (Clarify, UX, Tech, Approach, Tasks, Bootstrap, Bug-fix, Tweak, Code Review, plus deprecated legacy Skill Create and Skill Edit docs) — inline role files read in the current context window; no separate agent process is spawned. **start-flow.md** defines the standard start flow for initiatives (Name → Draft folder → Requirements source/Pace/PR preference; a tweak or bug follows `operations/tweak-fix.md`), and still documents a deprecated legacy skill path for compatibility. **skill-create.md** and **skill-edit.md** remain only as deprecated legacy Agent Skill authoring docs. Clarify supports intake via Q&A, a requirements doc (`drafts/{initiative}/requirements.md`), or a Loom transcript (`drafts/{initiative}/loom.md`), and refreshes the approved front matter fields on each spec. These are **agent prompts**, not code.
- `templates/` — Markdown templates for specs (`prd.md`, `ux.md`, `tech-design.md`, `approach.md`, `tasks.md`, `buglet.md`, `tweaklet.md`, `review.md`, `skill-SKILL.md`) and Canon docs (`product-overview.md`, `ux-overview.md`, `tech-overview.md`, `module-snapshot.md`, `canon-summary.md`). The five core initiative templates now share a compact front matter contract (`summary`, `modules`, `depends_on`, `index`) for context routing, and `canon-summary.md` includes a branch-start cue for reloading minimal approved state. Large and mega repos also use slice canon templates for seeded local packs.
- `SKILL.md` — The core agent skill definition: guardrails, autonomy table, routing table. Procedures are in `operations/*.md` and `reference/cli.md`; `validate_skill.py` checks gate markers across all of them.
- `implementation.md` — Guardrails for implementation agents.

### `.cicadas/` State Directory

```
.cicadas/
├── registry.json     # Source of truth for all active initiatives + feature branches + signals
├── index.json        # Append-only ledger of completed work
├── canon/            # Authoritative docs synthesized from code (NEVER edited manually; NEVER on feature branches; may include adaptive repo metadata and slices/)
├── drafts/           # Staging area for new initiatives before kickoff
├── active/           # Live specs driving current work
└── archive/          # Timestamped expired specs from completed initiatives
```

### Branching Model

| Prefix | Forks From | Registered | Purpose |
|--------|-----------|------------|---------|
| `initiative/` | default branch (`main` by default) | Yes | Integration branch for a full initiative |
| `feat/` | `initiative/` | Yes | One partition of an initiative |
| `fix/` | default branch (`main` by default) | Yes | Lightweight bug fix |
| `tweak/` | default branch (`main` by default) | Yes | Lightweight enhancement (<100 LOC) |
| `skill/` | default branch (`main` by default) | Yes | Agent Skill authoring |
| `task/` | `feat/` | No | Ephemeral; never registered |

Parallel `feat/` partitions still default to linked worktrees. `fix/`, `tweak/`, and `skill/` branches now stay in the current workspace unless config or `--worktree` opts into a linked worktree.

### Initiative Lifecycle

1. **Emergence** — Draft specs in `.cicadas/drafts/{name}/` using instruction modules in `emergence/`.
2. **Kickoff** — `kickoff.py` promotes drafts → `active/`, registers in `registry.json`, and creates `initiative/{name}` without switching the main worktree. Initiative worktrees are now opt-in through `.cicadas/config.json` or `--worktree`.
3. **Feature Branches** — `branch.py` creates `feat/{name}`, declares module scope to detect overlaps.
4. **Inner Loop** — Task branches → tick tasks → PR to feature branch (if lifecycle has PR at tasks).
   Reflect runs when a partition finishes or changes course and corrects only what unfinished partitions rely on. Changes to approved documents are recorded with `amend`. Before canon, the final check (`emergence/final-check.md`) compares the code with `original/`.
5. **Complete Initiative** — Merge the initiative into the default branch (`main` by default), after updating Canon and archiving specs (move to `archive/` and deregister) on the initiative branch, so the single PR carries code + canon + archive.
   `normal-repo` uses broad synthesis; `large-repo` and `mega-repo` use targeted reconcile over touched slices plus selective global doc refresh.
6. **Lifecycle** — Per-initiative `lifecycle.json` (drafts/active) sets PR boundaries and steps; `cicadas.py status` reports Merged/Next (git-based).

### Key Invariants (Guardrails)

- **Never manually edit `registry.json`** — always use the scripts.
- **Write `.cicadas/canon/` only at completion** — once, on the integration branch (initiative/fix/tweak/skill) right before the PR. Never on `feat/` or `task/` branches during development.
- **No code without a reviewed `tasks.md`** — agents must stop after Emergence and wait for Builder approval.
- **Specs travel one way** — never rewrite a spec to match finished code. `requirements.md` is frozen after kickoff; `prd.md`, `ux.md`, `technical-brief.md`, `operator-experience.md` and `tech-design.md` change only through `cicadas.py amend`; `approach.md` and `tasks.md` may be edited to guide unfinished work.
- **Prefer file-backed context resets** — at branch starts and spec/partition boundaries, reload from `canon/summary.md`, spec front matter, and indexed sections before trusting prior conversation. If the host supports context clearing or compaction, use it opportunistically, but do not rely on it for correctness.

### Test Conventions

Tests live in `tests/` and inherit from `CicadasTest` in `tests/base.py`. The base class:
- Creates a temp directory and `chdir`s into it.
- Sets up a minimal `.cicadas/` structure with empty `registry.json` and `index.json`.
- Provides `init_git()` for tests that need a real git repo.
- Cleans up in `tearDown`, including removing any linked worktrees created during the test.

Tests are written in `unittest` style and run cleanly under `pytest`. `tests/conftest.py` keeps `src/cicadas/scripts` importable during collection, and many tests still inherit from `CicadasTest` in `tests/base.py` for real filesystem and git setup.

Scan and slice changes should keep `tests/test_scan_repo.py` current. That suite covers repo inventory, exclusion of local Cicadas workspaces from repo inventory, and the SDD install/state-dir exclusion logic (SKILL.md detection, SDD substring matching, and `scan_exclude_paths` config).

**Testing bias — real filesystems over mocks:** Prefer tests that operate on real temporary filesystems and real git repositories over mocks. Cicadas scripts touch the filesystem and git directly; mocking these layers hides the integration bugs that matter. Mocks are acceptable only for pure logic with no I/O side-effects (e.g., string parsing, slug computation).
