
# Canon Summary

> Auto-generated during canon synthesis. Consumed by agents at branch start.

## Purpose

Cicadas is a spec-driven development orchestrator for human-AI teams that treats forward-looking specs as disposable inputs and synthesizes authoritative documentation from code at initiative completion.

## Architecture

- Filesystem state machine: all state lives in `.cicadas/` (registry.json, active/, archive/, canon/); no database or server.
- Logic/state separation: the Skill (`src/cicadas/`) is portable and installable; the state (`.cicadas/`) stays in the project.
- Scripts are pure Python stdlib — no required external dependencies at runtime; only `git` and Python 3.11+ required. Optional `tracing` extras group (`opentelemetry-api/sdk/exporter-otlp-proto-http`) adds opt-in OTel distributed tracing (off by default; null-object fallback when absent or disabled).
- Agent operations (Reflect, Code Review, Final Check, Synthesis) are LLM tasks defined in `emergence/` markdown prompts, not scripts. Clarify supports intake via Q&A, doc, or Loom.
- Context injection: `branch.py` writes `context.md` at branch creation time (canon summary + scoped module snapshots + specs); gitignored.
- Hint subsystem: `utils.py` provides `hints_enabled(args, config)` (priority: `--no-hints` flag → `config['hints'] == False` → not TTY → True) and `print_hint(lines, args, config)` (66-char cyan box). Every lifecycle script (kickoff, branch, archive, update_index, open_pr, init) prints a next-step hint after its main output. `status.py` infers and prints a hint from registry state. Hints auto-suppress in non-TTY environments (CI/pipes).
- Compact context contract: core initiative specs now carry machine-readable front matter (`summary`, `modules`, `depends_on`, `index`) so agents can reload approved context from the specs themselves.
- Reset workflow: `operations/handoff.md` defines Branch Reset, Phase Reset, and Partition Reset rules. They prefer `canon/summary.md`, spec front matter, and indexed sections before full-doc loading, and only use host-supported clear/compact behavior opportunistically.

## Modules

scripts/init.py: bootstrap `.cicadas/` directory structure (idempotent); on first run prompts "Would you like to run the Cicadas tutorial now? [Y/n]"; supports --tutorial (auto-run) and --no-tutorial (skip prompt) flags
scripts/kickoff.py: save approved specs in `original/`, promote drafts → active, register initiative, create initiative branch
scripts/branch.py: create and register feature/fix/tweak branches; write context.md bundle
scripts/status.py: report active initiatives/branches; Merged/Next when lifecycle.json present; _infer_next_step() emits next-step hint based on registry state (no .cicadas → init; no initiatives → start; no branches → implement; no lifecycle → complete partition)
scripts/check.py: detect module overlap conflicts across active branches
scripts/create_lifecycle.py: create lifecycle.json with PR boundaries and step list; default is one PR at the initiative merge (--pr-features opts into one per feature)
scripts/open_pr.py: open PR (Bitbucket link, else gh, else glab, else manual steps); optional --title/--body-file; exits 1 if the host CLI fails; blocks on BLOCK verdict
scripts/report.py, report_view.py, report_evidence.py: `report {initiative}` writes one offline HTML page (verdict and to-do list, what was built, build map, checks); a ticked task without a saved result is never shown as passed
scripts/build_record.py: `record tests|qa|review|skip|pr` saves results with their commit to `checks.jsonl` in the build folder; worktree create/remove is logged in the shared git directory
scripts/amendments.py, amend.py: record changes to approved specs beside the original wording; `--check` finds silent edits against `original/` and git history
scripts/report_changes.py: joins amendments with the final check for the report, `report --changes` and open-pr
scripts/review.py: check recorded verdicts (0=PASS, 1=BLOCK, 2=not found); `review code|security` starts a read-only second agent
scripts/review_run.py: builds the reviewer's prompt, runs it, saves findings locally and records the verdict; refuses a pass that did not see what was blocked
scripts/install_skill.py + harness_registry.py: registry-driven skill install, grouped by directory; detect, doctor, legacy removal; installs the main skill and every companion as one set
companions/cicadas-pr-prep: separate skill run before open-pr; scripts/pr_prep.py checks branch hygiene, records real gate results and changed-line coverage, ends READY / READY WITH NOTES / NOT READY, writes the PR description and an optional HTML page; advisory, open-pr does not require it
scripts/signal.py: broadcast breaking change to peer branches
scripts/update_index.py: append completed-work entry to index.json
scripts/archive.py: deregister and expire active specs on initiative completion
scripts/abort.py: context-aware rollback for any branch type
scripts/history.py: generate HTML timeline from archive + index; includes token summaries
scripts/tokens.py: append-only token usage log API (init_log, append_entry, load_log)
scripts/worktrees.py: worktree owner records in the shared git directory; default_ref and has_landed, used by status, cleanup-worktree and branch
scripts/headless_workspace.py: creates the headless run's worktree and copies older runs into it
scripts/utils.py: shared utilities (root detection, git helpers, JSON I/O, worktree ops, emit() non-fatal event emitter, ANSI color constants, hints_enabled(), print_hint() 66-char box, print_tutorial_banner(), print_tutorial_checkmark())
scripts/tutorial.py: interactive 7-step tutorial; invoked by `cicadas tutorial` or `init.py --tutorial`; each step prints banner + concept + agent prompt + explanatory text + checkmark + pause; completion screen shows Quick Reference cheatsheet
scripts/emit_event.py: append typed event to events.jsonl with fcntl.flock; CLI: --initiative, --type, --data
scripts/get_events.py: read/filter events.jsonl; CLI: --initiative, --type, --since, --last; exits 0+empty if absent
scripts/tracing.py: optional OTel tracing facade (init_tracer, flush, get/store_trace_context, parent_context_for_initiative, span_context_hex); _NullTracer/_NullSpan fallback when disabled or SDK absent; persists {trace_id, span_id} in registry.json for cross-process trace continuity (each cicadas command is its own subprocess)
emergence/: markdown prompts for Clarify, UX, Tech, Approach (incl. Step 4b: Artifact Type, How to Run, AC generation per partition), Tasks, Bootstrap, Bug-fix, Tweak, Code Review; start-flow runs name, draft folder, requirements source/pace (initiatives), then PR preference
emergence/clarify.md: refreshes approved front matter fields as sections are completed; no longer relies on `steps_completed`
templates/approach.md: partition blocks include Artifact Type, How to Run, and Acceptance Criteria subsections
templates/: spec templates (prd, ux, tech-design, approach, tasks, buglet, tweaklet, review), canon templates, synthesis prompt; core initiative templates share the front matter contract
tests/test_templates.py: regression checks for the front matter contract and compact context routing hints

## Headless mode

`cicadas headless` runs Emergence with no human: CLI-owned `run.json` state machine, per-document rubrics, independent reviewer verdict, policy `decide`, fail-closed kickoff approval gate. The shipped default policy is `enforce` (`src/cicadas/headless/default-policy.json`, schema 2): hard triggers always escalate (protected path, migration, runtime dependency, suspected directive, module overlap, reviewer block, unresolved findings, stale or missing verdict, unread document, 5% sampling); soft signals (assumptions, confidence, build dependencies, partitions, tasks) warn and escalate only past an extreme limit. Tune it with `cicadas headless policy show|init|set`; a schema 1 policy file keeps the old `escalate_all` behavior. No acceptance record or hash check runs at runtime. Exit codes 0/1/3/10/20. Advisory maintainer evals in `evals/headless/` (any harness or model); runbook in `src/cicadas/headless/HEADLESS.md`.

A commit-enabled run works in its own linked worktree on `initiative/{name}`, leaving the caller's checkout unchanged; module overlap is checked across every worktree.

## Spec-quality smoke check

`evals/spec-quality/run.py` checks that drafts keep the facts of three fixed requests. The free offline tier checks saved known-good drafts; the paid live tier judges a control gate (planted defects C1 and C2) before drafting, three votes per spec set, majority per fact. Default judge `thinkingmachines/inkling-2-small` (10 of 10 gates); default live cap $3, last full run $0.59. Advisory, not shipped; see tech-overview.md.

## Maintainer tuner

`tools/tuner/` (not shipped; runbook `TUNER.md`): on demand, reviews runs in any project for token use, the value of checks and newer techniques; optional trials of leaner drafting instructions; writes a throwaway report under the system temp directory, in general terms with no project details.

## Global install

`pipx install git+https://github.com/ecodan/cicadas` gives a `cicadas` command; `cicadas install-skill --agent all` installs the skill into each vendor-confirmed harness's user-level folder (stamped copies, `--update`, `--uninstall`); `--agent NAME` also reaches experimental harnesses, `--project` installs into the repo, `--detect`/`--doctor` are read-only. All agent names and paths live in `scripts/harness_registry.py` (supported = vendor docs read; else experimental). `install.sh` remains for per-project installs and keeps its own agent list.

## Conventions

- Never manually edit `registry.json` — always use scripts.
- Write `.cicadas/canon/` only at completion, once, on the integration branch (initiative/fix/tweak/skill) right before the PR — never on feat/task branches. Canon and archive ship in the same PR; no post-merge commit.
- Specs travel one way: never rewrite one to match finished code. `requirements.md` is frozen; prd, ux, technical-brief, operator-experience and tech-design change only through `cicadas amend`; approach and tasks may be edited for unfinished work.
- Reflect only when a partition finishes or changes course, and only for what unfinished partitions rely on.
- Before canon, run the final check (`emergence/final-check.md`) against `original/`, ideally with a different model and fresh context.
- Code and security review each go to a separate agent; findings are never committed. open_pr.py enforces a code or security BLOCK, silent spec edits and unmet requirements.
- Hints are on by default; disable globally via `hints: false` in `.cicadas/config.json`, or per-command via `--no-hints` flag.
- Tracing is opt-in via `tracing.enabled: true` in `.cicadas/config.json`; all `tracing.*` calls must be wrapped in `try/except Exception` and must never duplicate or gate the wrapped operation — only `_run_script`-style work runs; tracing failures are swallowed.
- Tests use real temp filesystems + real git repos (no mocks for I/O); base class in `tests/base.py`.
- PYTHONPATH=src/cicadas/scripts:tests for all test runs; system python3 (not .venv) for tests.
- Ruff for lint/format; pre-commit hooks enforced.
