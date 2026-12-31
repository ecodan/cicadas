# Tech Overview

> Canon document. Updated by the Synthesis agent at the close of each initiative.

## Architecture Summary

Cicadas is a filesystem-based state machine that orchestrates development via Git and JSON-based registries. It separates logic (the "Skill") from state (the `.cicadas/` directory). Distribution and installation is managed by a standalone bash script (`install.sh`) that requires only `bash`, `curl`, and `unzip`.

### Key Decisions

- **Expiring Specs** — Active specs live in `.cicadas/active/` and are moved to `.cicadas/archive/` upon completion. This prevents developers from relying on outdated documents.
- **Hierarchical Branching** — Complex work uses `initiative/{name}` and `feat/{name}` branches. Lightweight work forks directly from `master` using `fix/` or `tweak/`.
- **Registry Source of Truth** — `registry.json` is the definitive map of all in-flight work and cross-branch signals.
- **Harness Registry** — `scripts/harness_registry.py` is the only place agent names, skills folders, vendor `source_url` and `verified` date live. A harness is `supported` only when its path was read on the vendor's documentation; otherwise it is `experimental` (installable by name, never selected by `all` or `detected`). Cursor is experimental because its docs host redirects off-site and could not be read in full. Antigravity installs to `~/.gemini/config/skills`, which its App, CLI and IDE all read, and older installs at `~/.agents/skills` remain valid. Codex moved from `~/.codex/skills`, which its docs do not list, to `~/.agents/skills`; the old path is a legacy location.
- **Install by Physical Directory** — harnesses that share a folder (Codex, Gemini CLI and `agents-shared` all use `~/.agents/skills`) resolve to one install target that lists every agent it serves, so each directory is written once.
- **Distribution-First Design** — `install.sh` is the primary entry point; uses GitHub archive URL for zero-friction distribution without requiring a release pipeline.
- **Universal Installation** — Installer works on any project stack (Go, Java, React, etc.); only requires Python 3.11+ and `git` at runtime.
- **Lifecycle & PR Boundaries** — Per-initiative `lifecycle.json` (in drafts/active) defines at which boundaries to open PRs (specs, initiatives, features, tasks) and an ordered step list; completion is detected via git only (no host API).
- **Token Usage Logging** — Each initiative carries an append-only `tokens.json` (drafts → active → archive) that captures input/output/cached token counts per phase and subphase. Scripts write null phase-boundary entries (`source: unavailable`); agents self-append real counts when the runtime exposes them (`source: agent-reported`). `history.py` rolls up per-initiative token summaries into the HTML timeline.
- **Emergence Pace** — At the start of Clarify, the Builder chooses a review cadence (`section` / `doc` / `all`) stored in `emergence-config.json`. Every subsequent emergence agent reads this file and enforces the stop rule, preventing agents from silently drafting all specs without review gates.
- **Clarify Intake** — At Clarify start, the Builder can provide requirements via **Q&A** (interactive), **Doc** (place a file at `.cicadas/drafts/{initiative}/requirements.md`), or **Loom** (save the video transcript to `.cicadas/drafts/{initiative}/loom.md`). The agent fills the PRD from the doc or transcript. All intake logic lives in `emergence/clarify.md`; no scripts read these files. `EMERGENCE.md` documents the convention for discoverability.
- **Partition parsing** — `parse_partitions_dag()` in `utils.py` uses PyYAML when available and a regex fallback when not, so partition parsing works in environments without PyYAML.
- **Separate Reviewers** — Self-review mostly does not catch things, so code review and security review each go to their own agent that did not build the work. `cicadas review code|security` is the default (`review_run.py`); a harness's own subagent with `record review` is the fallback; `--by self` is recorded when neither can run. The reviewer gets the original request, the plan and the diff, can only read, and is not given the builder's account or earlier findings. The reviewed repository is treated as untrusted: no project settings or hooks are loaded, repository text is fenced with a random marker, git attributes cannot hide changes, and a program inside the repository is never run. Tool command lines live in `harness_registry.REVIEW_LAUNCHES`; only Claude Code has one so far. The model comes from `--model`, then the `review_model` setting (project `.cicadas/config.json`, then `~/.cicadas/config.json`), else the builder's model.
- **Review Gate** — The committed records in `checks.jsonl` decide; `review.md` counts only for code review in a build with no such record. `open-pr` refuses on a code or security `block`: a `feat/` PR checks its own branch, any other PR the whole build. A pass may lift a block only if the review was given what was blocked: the block's own branch from a base that takes in all of it, or the build's final branch holding the blocked commit. Otherwise the pass is not recorded. The exception: a blocked commit that was rebased or squashed away cannot be compared, so the pass is recorded with a warning. A skip lifts nothing.
- **Findings Stay Local** — Review findings point at flaws, so they are never committed. They go to ignored `reviews/` files in the build folder (`utils.LOCAL_ONLY`, rules anchored to build folders); records keep only verdict, reviewer, models, commit and base. Headless forced adds exclude the same names.
- **Context Injection at Branch Start** — `branch.py` writes a `context.md` bundle to the branch's working directory on creation (worktree root for parallel branches; project root for sequential branches). Bundle contains: `canon/summary.md` (if present), full module snapshots for the branch's declared scope, and the initiative's `approach.md` + `tasks.md`. Provides agents with the right context immediately without requiring manual file reads. `context.md` is gitignored.
- **Spec-Native Context Contract** — The five core initiative templates (`prd.md`, `ux.md`, `tech-design.md`, `approach.md`, `tasks.md`) now share machine-readable front matter with `summary`, `modules`, `depends_on`, and `index` fields. Semantic routing lives with the spec it describes rather than in a separate context manifest.
- **Reset Boundaries over Memory Assumptions** — Cicadas now defines Branch Reset, Phase Reset, and Partition Reset rules in `operations/handoff.md`. These rules tell agents to prefer approved file-backed state and indexed sections first, and only ask the host to clear or compact context opportunistically when supported.
- **Front Matter Refresh During Clarify** — `emergence/clarify.md` refreshes approved front matter fields. After kickoff only the front matter of `approach.md` and `tasks.md` may be corrected, for unfinished partitions.
- **Specs Travel One Way** — Rewriting specs to match code let a builder move the goalposts, and cost tokens on documents that are archived anyway. So `requirements.md` is frozen, the other approved documents change only by appended amendments with the original wording kept in place, and `approach.md` and `tasks.md` stay editable to guide unfinished work. Editing is detected, not prevented, so headless runs never wait for a person: the builder may approve its own amendment, which is recorded and shown as a warning.
- **Event Log** — Each initiative carries an append-only `events.jsonl` at `.cicadas/active/{initiative}/events.jsonl` (moves to archive with specs). `emit_event.py` is the sole write path; uses `fcntl.flock` for concurrent-write safety. `get_events.py` is the sole read interface; exits 0 + empty output if the file is absent (design invariant: consumers never read `events.jsonl` directly, ensuring future storage refactors don't break callers). All lifecycle scripts emit typed events automatically via `utils.emit()` (non-fatal; failure never crashes a script). Implementation agents emit `task.complete` and `partition.complete` per Rules 9–10 in `implementation.md`.
- **Machine-Testable Partition Specs** — `approach.md` template includes **Artifact Type**, **How to Run**, and **Acceptance Criteria** subsections per partition block. `emergence/approach.md` Step 4b guides automated generation of these subsections by artifact type (unit tests, integration tests, visual output, CLI output, etc.). Together these fields provide enough information for an evaluator agent to verify partition completion without reading the full spec.
- **Opt-In OpenTelemetry Tracing** — `tracing.py` encapsulates all OTel SDK interaction behind a `_NullTracer`/`_NullSpan` null-object fallback (Null Object Pattern), so every instrumented call site writes `with tracer.start_as_current_span(...) as span:` unconditionally regardless of whether the SDK is installed or tracing is enabled (`config.json["tracing"]["enabled"]`, default `false`). The OTel packages (`opentelemetry-api`, `opentelemetry-sdk`, `opentelemetry-exporter-otlp-proto-http`) are an optional `tracing` dependency group in `pyproject.toml`, lazily imported only inside `init_tracer()` so the module stays importable when the SDK is absent. `SimpleSpanProcessor` (not `BatchSpanProcessor`) exports synchronously on span end — appropriate for short-lived CLI subprocesses — with `force_flush(5000)` as a safety net via `tracing.flush()`. Because each `cicadas` command runs as its own subprocess, OTel context cannot propagate in-band; cross-process trace continuity is achieved by persisting the kickoff span's `{trace_id, span_id}` hex pair into `registry.json["initiatives"][name]["trace_context"]` (`store_trace_context`/`get_trace_context`), which subsequent commands read back via `parent_context_for_initiative()` to reconstruct a `NonRecordingSpan` parent context. All tracing code is wrapped in `try/except Exception` so a broken backend, missing SDK, or corrupt `trace_context` never affects CLI exit codes, JSONL writes, or — critically — causes a command to execute more than once (the `cicadas.command.{name}` wrapper in `command_registry._handle_script_command` keeps `_run_script` outside any exception path that could re-trigger it).

---

## Directory Schema

```
.cicadas/
├── registry.json                 # Global state (initiatives + feature branches)
├── index.json                    # Change ledger (append-only)
├── canon/                        # Authoritative documentation (synthesized)
├── drafts/                       # Pre-kickoff staging area (may include lifecycle.json, tokens.json, emergence-config.json)
├── active/                       # Specs for in-flight work (may include lifecycle.json, tokens.json; original/ holds the approved copies)
└── archive/                      # Expired spec trail
```

---

## Branching Model

| Prefix | Source | registered? | Purpose |
|--------|--------|-------------|---------|
| `initiative/` | `master` | Yes | Parent branch for multi-partition work. |
| `feat/` | `initiative/` | Yes | Vertical slice of an initiative. |
| `fix/` | `master` | Yes | Lightweight bug fix. |
| `tweak/` | `master` | Yes | Lightweight enhancement. |
| `task/` | `feat/` | No | Ephemeral implementation branch. |

---

## Installation & Distribution

### `install.sh` — Entry Point

A portable bash script in the project root that handles installation, setup, and updates. Requires only `bash`, `curl`, `unzip`, and `git`.

**Key features:**
- **Python 3.11+ Check**: Validates version; prints OS-specific install guidance if missing.
- **GitHub Archive Distribution**: Downloads `master.zip`, extracts to `.cicadas-skill/cicadas/` (configurable via `--dir`).
- **Workspace Initialization**: Calls `init.py` to initialize the `.cicadas/` directory structure.
- **Agent Integration Setup**: Optionally creates symlinks/configs for `claude-code` (`.claude/skills/cicadas`), `antigravity` (`.agents/skills/cicadas`), `cursor` (`.cursor/rules/cicadas.mdc`), and `rovodev` (`.rovodev/skills/cicadas`).
- **Update Workflow**: `--update` flag re-downloads skill files without touching `.cicadas/` state or re-running init.

```bash
curl -fsSL https://raw.githubusercontent.com/ecodan/cicadas/master/install.sh | bash
bash install.sh --dir tools/cicadas --agent claude-code,cursor
bash install.sh --update
```

---

## CLI Orchestration

The system uses a set of Python scripts in `src/cicadas/scripts/`:
- `init.py`: Initializes `.cicadas/` directory on fresh install (idempotent; called by `install.sh`); seeds `config.json` with a `tracing` stub (`enabled: false`, `endpoint`, `service_name`, `headers`).
- `tracing.py`: Optional OpenTelemetry tracing facade — `init_tracer()`, `flush()`, `get_trace_context()`/`store_trace_context()`/`parent_context_for_initiative()` (cross-process trace continuity via `registry.json`), `span_context_hex()`; returns `_NullTracer`/`_NullSpan` when disabled or the SDK is absent so call sites are unconditional.
- `kickoff.py`: Promotes drafts (including `lifecycle.json` when present) and registers initiatives. Emits the root `cicadas.initiative.kickoff` span and persists its `trace_context` into `registry.json` so all subsequent per-process spans for the initiative share one trace.
- `branch.py`: Creates and registers feature/fix/tweak branches. Writes `context.md` (canon summary + scoped module snapshots + approach.md + tasks.md) to the branch's working directory on creation for all branch types. Emits a `cicadas.branch.create` span linked to the initiative's stored trace context.
- `status.py`: Reports global project state; when `lifecycle.json` exists for an initiative, reports Merged (branch pairs) and Next (suggested step) via git-based merge detection.
- `create_lifecycle.py`: Creates `lifecycle.json` in drafts or active with PR boundaries and default steps.
- `open_pr.py`: Opens a PR from current branch (tries `gh` → `glab` → Bitbucket URL → fallback); host-agnostic. Pre-flight checks the review records (see Review Gate): blocks on `BLOCK`, warns on `PASS WITH NOTES`. Also blocks an approved spec that was changed without an amendment and, on an initiative branch, a requirement the final check found not met; loosened or unrecorded differences are warnings.
- `review.py`: With no argument, reports the recorded verdicts and exits 0 (safe to merge), 1 (BLOCK) or 2 (none found). With `code` or `security`, runs that review through `review_run.py` (2 also when it could not run). Imported by `open_pr.py`.
- `update_index.py`: Logs changes to the ledger.
- `archive.py`: Concludes work, deregisters branches, and expires specs (includes `lifecycle.json` when present). Emits `cicadas.initiative.archive` or `cicadas.branch.archive` spans linked to the initiative's trace context.
- `abort.py`: Context-aware rollback for any branch type.
- `signal.py`: Broadcasts breaking changes across peer branches.
- `tokens.py`: Append-only token usage log API (`init_log`, `append_entry`, `load_log`); called by `kickoff.py` and `branch.py` at phase boundaries.
- `history.py`: Generates HTML timeline of completed initiatives; includes per-initiative token summary when `tokens.json` is present.
- `check.py`: Validates for module conflicts across active branches.
- `emit_event.py`: Appends a typed event to `.cicadas/active/{initiative}/events.jsonl` with `fcntl.flock` concurrent-write safety. Called by lifecycle scripts via `utils.emit()` and directly by agents. Also emits a `cicadas.{event.type}` OTel span (non-fatal, `try/except`-wrapped) carrying `cicadas.event.*` attributes for each scalar payload field.
- `get_events.py`: Reads and filters `events.jsonl`; exits 0 + empty output if file absent. Supports `--type` prefix filter, `--since` ISO timestamp, and `--last N` tail.
- `tests/test_templates.py`: Verifies the shared front matter contract in the five core templates, the branch-start cue in `templates/canon-summary.md`, and Clarify's use of the current front matter contract.

---

## Packaging and Global Install

- `pyproject.toml` uses hatchling; `src/cicadas` is the `cicadas` package (whole skill included, tests/evals/.cicadas excluded) and `cicadas = "cicadas._cli:main"` is the console command. `_cli.py` loads `scripts/cicadas.py` by path and puts `scripts/` on `sys.path`; scripts remain flat modules and still run directly from a checkout. `cicadas --version` uses `utils.package_version()` (metadata, then pyproject fallback).
- `scripts/install_skill.py` (`cicadas install-skill`) copies the bundled skill into each selected harness's user or `--project` skills folder, as resolved by `harness_registry.py` (`Harness` dataclass, `REGISTRY`, `find`, `resolve_selection`). Selectors: names, aliases (`claude`, `gemini`), `all` (supported only) and `detected` (supported harnesses found by home directory or executable on `PATH`). Targets are grouped by physical directory (`group_targets`), and the tree hash is computed once per run. Each install carries a `.cicadas-install.json` stamp (version, source, mode, tree hash), with `--update/--force/--link/--dest/--dry-run/--json/--uninstall`. Only stamped copies or links to the current source are replaced or removed without `--force`.
- Read-only modes: `--detect` lists harnesses present on the machine; `--doctor` classifies each install as current, absent, outdated, shadowed (project install overriding a different user install), legacy or foreign, with a fix command per state, and exits 2 only with `--strict` and a problem. `--uninstall --legacy` removes only Cicadas-owned legacy paths (a stamped directory, a symlink to this source, or a rule file whose frontmatter says `name: cicadas`); per-path failures are reported and exit 1, and flags it would ignore are rejected.
- Skill text changes no longer invalidate anything at runtime: the skill and engine hashes were removed with the acceptance record. Only the spec-set hash (`spec_hash.py`) is kept.
- Companion skills live in `src/cicadas/companions/{name}/`, are listed in `COMPANION_SKILLS` and install beside `cicadas/` as their own folders. Main copies leave `companions/` out. Plain `--force` never replaces a companion folder Cicadas did not create. `--doctor` reports a companion that is not there as `missing`; `--json` returns one row per skill with a `skill` key. `install.sh` links companions beside the main link.
- `cicadas-pr-prep` is stdlib-only and imports nothing from Cicadas. Its evidence lives in a self-ignoring `.pr-prep/` folder tied to a commit. It never rewrites history, and it consumes code review and QA results without producing them.

## Build Report
`record` saves what happened as it happens: test and functional runs that Cicadas executes itself (exit code, commit, JUnit counts, Cobertura or LCOV coverage of all and of newly added lines), reviews with reviewer and model as the agent reports them, skips with a reason, and the PR address. Worktree creation and removal are logged in the shared git directory, so they are never committed.

`report {name}` renders `report.html` into the initiative's folder (drafts, active or archive) from those records, the specs, `events.jsonl`, `review.md` and git; no network or model call, and agent logs are not read. `report_evidence.py` holds the task and git rules, `report_view.py` decides what the page says, `report.py` renders it. A ticked task without a saved result reads `not recorded`; a result from older code reads `out of date`.

## Amendments and the Final Check
- `kickoff.py` copies the approved documents to `original/`, committed with the specs; `prune` and `abort` remove the copies.
- `amendments.py` wraps the changed block in `<!-- amended: An -->` tags and appends an entry (original, now, why, effect, stage, by, approved by). `amend.py` is the command; `--check` compares each document with its copy, and the copies and entries with git history, ignoring formatting-only differences. A committed entry must keep its text, the entry it replaces and the wording its tags enclose; numbers may change in a merge. `amend` rereads its result and writes nothing if it cannot be read back.
- `emergence/final-check.md` instructs the reviewer. `record review --kind requirements --changes FILE` stores a result per requirement, a judgment per amendment and the differences nobody recorded, in `checks.jsonl`. A later skip or bare count does not replace it.
- `report_changes.py` joins both into the report section "What changed from the original request" and into Markdown the Builder reviews before the PR (`report {name} --changes`); PR descriptions do not include it.
- Values read from `checks.jsonl` arrive with a branch, so they are validated before they reach git and escaped before they reach HTML or Markdown.

## Headless Mode

- **Driver:** `scripts/headless.py` dispatches `configure|start|next|check|scope|decide|escalate|resume|approve|verify|policy` (all `--json`; `policy` is a nested `show|init|set`). State lives in `run.json` beside the specs (`drafts/{name}` then `active/{name}`), managed by `run_state.py` (phases, transitions, flock, git preflight/commit per step). Exit codes: 0 ok, 1 failed (also abandoned), 3 check failed, 10 needs review, 20 blocked.
- **Rubrics:** `src/cicadas/rubrics/{type}.md`, 12 files each with a ```json rubric``` block; `rubric.py` runs ten deterministic checks, judged criteria are applied by the drafting agent and reviewer.
- **Policy:** `review_policy.py` — `collect_facts` then a pure `decide(facts, verdict, policy, run_data, spec_set_hash)` (fixed reason order, deterministic sampling). `load_policy` picks the policy by schema: no file or `schema_version: 2` gives the packaged `headless/default-policy.json` (`enforce`); a schema 1 file (or none declared) merges over the legacy `escalate_all` default and keeps its own `mode`; unknown versions fail closed (`policy_unreadable`). Each `Reason` is `hard` (always escalates: `protected_path`, `migration`, `new_dependency`, `suspected_directive`, `module_overlap`, `reviewer_block`, `unresolved_findings`, `stale_verdict`, `missing_verdict`, `unread_document`, `source_changed`, `previously_escalated`, `sampled`, `policy_escalate_all`) or `soft`. Soft signals (`confidence` floor, `assumptions`, `build_dependencies`, `partitions`, `tasks`) have per-build-type `warn` and `extreme` limits: past `warn` they add a `Decision.warnings` entry, past `extreme` they escalate. Dependencies are `build-time:` or `runtime:` (default runtime). The reviewer's `files_read` is compared to the required documents. `headless_policy.py` implements `policy show|init|set` (atomic writes, warn <= extreme enforced, schema 1 files refused).
- **Approval gate:** `kickoff._approval_gate` fails closed when `run.json` exists, `emergence-config.json` has `headless:true`, `CICADAS_REQUIRE_APPROVAL=1`, or policy `gate_all_kickoffs`. `spec_hash.py` hashes the spec set (CRLF-normalized); `approve --by` honors an optional approver allowlist (policy or `~/.cicadas/config.json`).
- **Skill surface:** `headless/HEADLESS.md` runbook; `[Builder gate: id]` markers in emergence modules map to its gate table, enforced by `validate-skill`; `emergence/spec-review.md` is the reviewer module.
- **Evals (advisory):** `evals/headless/` (not shipped) — tasktracker fixture, 24 scenarios, 66 synthetic sets (schema 1 regression and schema 2), Gavel configs, adapters, judges, `run_evals.py`, `reference-policy.json` (schema 1) and `reference-policy-v2.json`, `reports/`, and `advise.py`. `acceptance_missing_or_stale` is no longer produced.

## Worktree Ownership and Run Isolation
- Each worktree Cicadas creates has an owner record inside git's per-worktree directory, readable from any checkout and removed with the worktree. Unowned worktrees are never flagged as archived or inactive.
- Merge state is judged against the default branch, or `origin/{default}` when it is ahead; the default branch is never cleaned up. A branch with no commits of its own is never reported as merged.
- Commit-enabled headless runs live in a workspace worktree. `decide` combines the registries of all worktrees for module overlap and escalates when one cannot be read.

## Spec-Quality Smoke Check (advisory)

- **Where:** `evals/spec-quality/` (not shipped; outside `src/cicadas`). `run.py` is the command; `checks.py` holds the deterministic checks, the quote rule, the forbid rule and the pass rule (`verdict`); `live.py` runs the drafter (Claude Code `claude -p`) and the judge, and the control gate, the vote and the trial; `judge_openrouter.py` is the OpenRouter judge adapter with its price table and output limit.
- **Requests and fixtures:** three fixed requests, 01 product reminders, 04 technical SQLite and 09 mixed CSV import, each with `request.md`, `facts.json` and saved known-good drafts in `examples/` (from the approved live run 20261230T025458Z). `controls/01-product-reminders/` holds the good copy and two copies with planted defects: C1 (fact F5 removed) and C2 (FR-1.1 criteria reduced to "works correctly").
- **Free tier:** `run.py` with no flag checks the saved examples (structure, forbidden lines, offline fact check); `tests/test_spec_quality.py` is unittest, no model calls.
- **Live tier:** the control gate runs first (good copy clean, C1 caught, C2 caught); any gate failure is invalid before a draft is paid for. Each spec set is judged three times independently. The majority decides per fact and per requirement; a `specified` vote counts only with a quote that appears in the draft. No majority, or fewer than three usable replies after one retry each, is not confirmed; a majority of `missing` or `blurred` is a confirmed miss and fails the run.
- **Trial:** `--judge-trial N` runs the whole control gate N times for one judge and reports the gates passed, every wrong vote and whether the cap stopped it. A judge is usable only at 10 of 10 gates.
- **Caps:** `--live` default $3 (worst case $2.61); `--controls-only` $0.25; `--judge-trial` $0.50. The cap refuses any call it cannot pay for.
- **Judge default:** `thinkingmachines/inkling-2-small` (10 of 10 gates on 2026-12-30; `z-ai/glm-5.3-flash` 8 of 10). A new judge must pass `--judge-trial 10` first. The key comes only from `OPENROUTER_API_KEY`, is never printed, logged or put on a command line.
- **Limits:** a pass shows three small requests kept their 17 facts, one draft each; it does not prove the specs for large or vague requests are good, and three votes at temperature 0 are not independent. The S4 acceptance-criteria and citing-task check applies to technical briefs only, not PRDs (`FR-n` headings are read only in technical briefs). The 01 F5 anchor (`email` or `push`) only notices the topic being dropped altogether. The "nothing invented beyond the request" check (S6) is dropped from this version (owner, 2026-12-29).

## Maintainer Tuner

`tools/tuner/` sits outside the packaged `src/cicadas`, so installs never include it. `tune.py` fronts two modules: `collect.py` (read-only counts from `.cicadas/`, git and transcripts by level) and `trial.py` (copies `src/cicadas` and the headless eval slice into two arms, drafts each scenario at least twice per arm, judges blind with current rubrics, needs the exact agent-run count confirmed). Output goes to new folders under the system temp directory. Trials cover drafting instructions only and compare documents, not built code. Judgement, web search and writing the report stay with the agent following `TUNER.md`; there is no privacy filter, only the instruction to write in general terms.

## Implementation Conventions

- **Module-Awareness**: Feature branches declare their module scope in the registry to prevent silent merge conflicts.
- **Reflect Operation**: Runs when a partition finishes or changes course. Corrects only what unfinished partitions rely on; never matches specs to finished code.
- **Compact Context First**: At branch start and other reset boundaries, agents should reload `canon/summary.md`, the active specs' front matter, and only the indexed sections needed for the current task before opening full documents.
- **Code Review Operation**: `emergence/code-review.md` is the reviewer's instruction module: a code review algorithm (task completeness, acceptance criteria, architectural conformance, module scope, spec amendments, correctness, quality) in full and lightweight modes, and a separate security review. Who runs it, what it reads and what blocks a PR are described under Separate Reviewers, Review Gate and Findings Stay Local above.
- **Significance Check**: Lightweight paths must be evaluated for Canon updates before archiving.
- **Relative Symlinks**: Agent integrations use relative symlinks for portability across machines with different mount paths.
- **Non-Interactive Pipe Support**: Installer detects `curl | bash` context (`[ -t 0 ]`) and skips interactive prompts, printing manual setup guidance instead.
- **Tracing Is Always Non-Fatal**: Any code that touches `tracing.*` (init, span attributes, flush, context persistence) must be wrapped in `try/except Exception` and must never gate, retry, or duplicate the underlying operation. Lifecycle scripts call `tracing.init_tracer(load_config())` once per invocation, wrap their body in `with tracer.start_as_current_span(...) as span:`, and call `tracing.flush()` only on success paths (early-return/validation checks happen before the span is opened).

---

_Copyright 2026 Cicadas Contributors_
_SPDX-License-Identifier: Apache-2.0_
