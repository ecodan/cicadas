---
summary: "Headless Cicadas is a set of stdlib-only Python modules behind one `cicadas headless` command group. Control flow is a file-backed state machine (`run.json`) stored with the spec folder, so it moves from drafts/ to active/ at kickoff along with its events. Intake is a rubric-driven decision step; a spec-set hash binds approval to content; the freeze while in review is detected by hash. `decide` is a pure function over parsed facts from the specs, the reviewer's verdict and a committed policy; the reviewer's categorized findings catch what the author did not declare. `kickoff` gains a fail-closed approval gate that cannot be bypassed by deleting run.json. Rubrics are JSON-in-markdown files that drive `check`, self-review, the reviewer and the Eval 1 judge. The Gavel AI harness in evals/headless/ uses Gavel's external ScriptInputProcessor, model-free scorers and python judges; its acceptance record is tied to policy, skill and engine hashes and re-judged against policy-owned thresholds. Partitions are built strictly in sequence."
phase: "tech"
when_to_load:
  - "When implementing or reviewing headless architecture, data models, interfaces, conventions, and sequencing."
  - "When checking whether changes still conform to the agreed technical approach."
depends_on:
  - "technical-brief.md"
  - "operator-experience.md"
modules:
  - "src/cicadas/scripts/: headless.py, run_state.py, spec_hash.py, review_policy.py, rubric.py, headless_config.py (new); kickoff.py, create_lifecycle.py, status.py, archive.py, emit_event.py, get_events.py, validate_skill.py, check.py, command_registry.py (modified)"
  - "src/cicadas/emergence/ (markers, spec-review.md), src/cicadas/headless/HEADLESS.md, src/cicadas/rubrics/, src/cicadas/templates/"
  - "evals/headless/ (Gavel AI harness)"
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
next_section: "Complete; awaiting Builder review"
---

# Tech Design: headless-cicadas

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

**Summary:** Headless mode is an opt-in layer on the existing Cicadas backbone (drafts, active, registry,
events, kickoff). It adds a driver that owns control flow, so an agent never decides what comes next,
plus a review and approval pipeline that decides whether a drafted spec set may be kicked off. Everything
the driver knows lives in plain files inside the initiative's spec folder. Every decision it makes is a
deterministic function of those files and a committed policy, so a decision is reproducible by any agent
or test. The only non-deterministic parts are the drafting agent and the reviewer agent, and both are
bounded: the driver validates the author's output (`check`) and the policy treats the reviewer's verdict
as one input among several, never the sole gate.

### Cross-Cutting Concerns

1. **Fail closed.** Any unreadable, missing, corrupt or ambiguous state makes the command exit 1 (or the
   gate refuse) and never exit 0. Nothing promotes, registers or approves on a read error.
2. **Content binding.** Every approval, verdict and acceptance record names the hash of what it covers.
   A mismatch is a refusal, not a warning.
3. **Files and exit codes only.** Roles communicate through the run folder; commands print one JSON
   object (`--json`) and exit with the contract in `operator-experience.md`.
4. **Interactive unchanged.** All headless behavior is reachable only through `cicadas headless`, the
   `headless` preset, or a policy/env switch that enables the kickoff gate. Non-headless code paths are
   not modified, other than adding markers to module text and one early check in `kickoff`.
5. **Atomic writes.** Every state file is written to a temp file in the same directory and renamed.
6. **Stdlib only** in shipped scripts (the project's only runtime dependency is `pyyaml`, and scripts
   avoid it so the skill stays portable); evals may depend on Gavel AI.

### Brownfield Notes

- `kickoff.py` moves every non-hidden file from `drafts/{name}/` to `active/{name}/`, registers, creates
  `initiative/{name}` without switching and pushes (non-fatal on failure). It returns `None` and prints
  `[ERR]` on an existing initiative with exit 0. The gate must raise a non-zero exit, so it is added as an
  early guard and refusal calls `sys.exit(1)` for headless runs only.
- `emit_event.py` writes only to `.cicadas/active/{initiative}/events.jsonl` and creates that directory.
  A pre-kickoff event would create `active/{name}/` before kickoff exists. It must fall back to
  `drafts/{name}/` when the draft folder exists and the active one does not; `kickoff`'s move then
  carries the log into `active/` and `initiative.kicked_off` appends to it. `get_events.py` gets the same
  lookup. Behavior with no draft folder is unchanged.
- There is no `set-config`. Agents currently write `emergence-config.json` directly. Headless adds
  `cicadas headless configure` as the validated writer and refuses to start on an invalid file, but
  because an agent can still edit files, protection of gate settings comes from where they live
  (committed policy, environment), not from the writer (ADR-6).
- `create_lifecycle.py` rebuilds `lifecycle.json` from the template on every call. In headless mode it
  must refuse when the file exists (unless `--force`).
- Partition and module-overlap logic exists (`utils.parse_partitions_dag`, `check.check_conflicts`).
  `decide` reuses the parser; the overlap test is extracted from `check.py` into a pure function
  `modules_overlap(a, b)` that `check` and `decide` share. `check_conflicts` itself is unchanged. This
  initiative's own `approach.md` declares no partitions DAG (the Builder chose a linear build), so
  `branch.py` falls back to its sequential-only behavior.
- Command wiring goes through `command_registry.py` (`CommandSpec`), with `headless.py` doing its own
  subcommand parsing (like `graph.py`).
- Tests inherit `CicadasTest` (temp dir, `.cicadas/`, `init_git()`); real files and real git over mocks.
- Must NOT change: interactive prompts and text (other than markers), registry shape, canon rules, event
  schema, existing exit codes of existing commands.

---

## Tech Stack & Dependencies

| Category | Selection | Rationale |
|----------|-----------|-----------|
| **Language/Runtime** | Python 3.11+ (project minimum), type hints everywhere | Matches the scripts; user preference for typed signatures |
| **Framework** | `argparse` subcommands in `headless.py` | Same as `cicadas.py`; no new dependency |
| **State storage** | JSON files, atomic write + `fcntl.flock` | Same mechanism as `events.jsonl`; git-friendly |
| **Hashing** | `hashlib.sha256` | Stdlib |
| **Pattern matching** | `fnmatch` for `protected_paths` | Stdlib |
| **Testing** | `unittest` style, run with `uv run pytest` | Project convention |
| **Eval harness** | Gavel AI (`gavel-ai`), DeepEval judges, python custom judges | Builder's chosen framework; external-subject processors fit a CLI-driven agent |
| **Logging** | `LOG_FORMAT` as in the existing scripts | User preference; scripts use `logging.basicConfig` with the same format |

**New dependencies introduced:**
- None in `src/cicadas/` (stdlib only).
- `gavel-ai` (pinned) in a separate `evals/headless/pyproject.toml` or an optional dependency group, so
  installing the skill never pulls it.

**Dependencies explicitly rejected:**
- `pyyaml` in the shipped scripts: the repo's own partition parser avoids it for portability.
- `jsonschema`: schemas are validated by small hand-written validators in `run_state.py` and friends; the
  files are few and stable.
- A database or lock service: a flock on a file is enough for single-repo runs.

---

## Project / Module Structure

```
src/cicadas/
├── scripts/
│   ├── headless.py            # dispatcher: configure|start|next|check|scope|decide|escalate|resume|approve|verify|acceptance-hashes
│   ├── run_state.py           # RunState dataclass, load/save (atomic), transitions, lock, exit-code mapping, approval_required/approval_valid
│   ├── spec_hash.py           # document list per type/profile, normalization, spec-set hash
│   ├── review_policy.py       # policy + verdict loading, fact extraction, decide(), acceptance check
│   ├── rubric.py              # rubric loader, deterministic check registry, check runner
│   ├── headless_config.py     # preset key table, validation on merged config, approver resolution
│   ├── kickoff.py             # [MODIFIED] approval gate guard at the top
│   ├── create_lifecycle.py    # [MODIFIED] refuse to rebuild in headless mode
│   ├── emit_event.py          # [MODIFIED] draft-folder fallback for pre-kickoff events
│   ├── get_events.py          # [MODIFIED] same lookup
│   ├── check.py               # [MODIFIED] extract modules_overlap()
│   ├── status.py              # [MODIFIED] Headless line
│   ├── archive.py             # [MODIFIED] keep run artifacts (no change expected; verify)
│   ├── validate_skill.py      # [MODIFIED] markers and rubric validation
│   └── command_registry.py    # [MODIFIED] register "headless"
├── headless/HEADLESS.md       # runbook and marker→resolution table
├── rubrics/{type}.md          # one per document type plus requirements-intake (12 files)
├── emergence/spec-review.md   # reviewer module
├── emergence/*.md             # [MODIFIED] [Builder gate: id] markers
└── templates/                 # decisions.md, consistency-findings.md, review-policy.json
evals/headless/                # NOT packaged; excluded from scan_repo via scan_exclude_paths
├── fixture-repo/              # fictitious code base, pinned commit (tarball or git bundle)
├── scenarios/                 # NN-name.md (requirements) + NN-name.labels.json (gold)
├── synthetic/                 # Eval 2 artifact sets + gold decisions
├── gavel/                     # eval_config.json, agents.json, scenarios.json generators
├── tools/                     # run_scenario.py (ScriptInputProcessor), run_decide.py, judges/
└── run_evals.py               # one command: both evals, writes report and acceptance block
tests/test_headless_*.py       # unit and e2e tests
```

**Key structural decisions:**
- One module per concern, none over about 400 lines; `headless.py` only parses arguments and delegates.
- `run_state.py` is the only writer of `run.json`; nothing else imports `json.dump` for it.
- Pure functions (`spec_hash`, `decide`, rubric deterministic checks) take paths or parsed data and
  return values; I/O sits in thin wrappers. This keeps unit tests on real temp dirs simple.
- Evals live outside `src/` so `pip install` of the skill never includes them.

---

## Architecture Decisions (ADRs)

### ADR-1: A file-backed state machine owns control flow

**Decision:** `run.json` holds `phase`, `step`, a precomputed `plan` (ordered steps) and history;
`headless next` reads it and returns the one step to perform; `headless check` validates the step's
output and advances `step`. The agent never chooses the next document.

**Rationale:** Prose workflows (the existing modules) are skipped, reordered or narrated away by agents.
A pure CLI transition function is testable and gives the orchestrator one authoritative answer. Files
(not a daemon) keep it host-agnostic and crash-resumable.

**Alternatives rejected:** a per-module "headless section" in every instruction file (drifts, untestable,
was the fork's first design); an in-memory driver process (not resumable across agent restarts).

**Affects:** `headless.py`, `run_state.py`, `HEADLESS.md`, every emergence module's markers.

**Phases and transitions** (all others refused with exit 1):

```
configured --start--> drafting --(plan done, check ok)--> drafted
drafting --(intake check: blocking criterion failed)--> blocked
drafted --decide:auto_approve--> approved --(kickoff ok)--> kicked_off
drafted --decide:escalate--------> needs_review --resume(feedback)--> revising --(check ok)--> drafted
needs_review --approve--> approved
drafting|drafted --escalate --blocked--> blocked --resume(answers)--> drafting
any --catastrophic--> failed        needs_review --escalate --abandon--> abandoned
```

Terminal phases: `kicked_off`, `failed`, `abandoned`. A run is "live" in any other phase. `start` on a
live run exits 1; on a `failed` run it needs `--restart`, which archives the old `run.json` as
`run.failed.{n}.json`. The `intake` plan step and the freeze are specified in ADR-10.

### ADR-2: Run state lives with the spec folder and moves with it

**Decision:** `run_state.run_dir(name)` resolves `active/{name}/` if it exists, else `drafts/{name}/`.
`run.json`, `intake.json`, `decisions.md`, `spec-review.json`, `escalation.md`, `feedback/` and the event
log all live there. `kickoff`'s existing move carries them into `active/`.

**Rationale:** No new directories or registry fields; lineage that starts in drafts continues in active
and is archived with the initiative by the existing `archive` (which moves the whole folder).

**Affects:** `run_state.py`, `emit_event.py`, `get_events.py`, `status.py`.

**Persistence:** After each accepted `check`, `escalate`, `decide`, `approve` and `resume`, the driver
runs `git add` for `.cicadas/{drafts|active}/{name}/` only and commits
`headless({name}): {step}` on the current branch, unless `commit=false` or the directory is not a git
repo. It never creates or switches branches, never pushes (kickoff's own push is unchanged), and refuses
to commit when other staged changes exist (exit 1, `git_dirty`). The orchestrator chooses the branch.

### ADR-3: The spec-set hash binds approval to content

**Decision:** `spec_hash.compute(name)` returns `sha256:<hex>` over an ordered list of
`(relative_path, normalized_bytes)` for: the build type's documents (table below), `decisions.md`,
`consistency-findings.md` (initiatives), and `lifecycle.json`. Normalization: UTF-8, CRLF→LF, a single
trailing newline; front matter is included (Builder decision). Excluded: `run.json`, `intake.json`,
`spec-review.json`, `escalation.md`, `feedback/`, `questions.md`, `answers.md`, `events.jsonl`,
`emergence-config.json`. The requirements source's own sha256 is stored separately as
`run.json.source_hash`; if it changes after `start`, `check` fails with reason `source_changed` and
`decide` escalates.

| Type | Hashed documents, in order |
|------|----------------------------|
| initiative / product | `prd.md`, `ux.md`, `tech-design.md`, `approach.md`, `tasks.md` |
| initiative / technical | `technical-brief.md`, `operator-experience.md` (if present), `tech-design.md`, `approach.md`, `tasks.md` |
| initiative / mixed | the variants present among the product and technical names, in the order above |
| tweak | `tweaklet.md` |
| bug | `buglet.md` |

**Rationale:** The gate must refuse anything the reviewer did not see. Including decisions and findings
means an edited assumption invalidates approval. Excluding run artifacts avoids a self-referential hash.

**Affects:** `spec_hash.py`, `kickoff` gate, `decide`, `verify`.

### ADR-4: `decide` is a pure function over declared facts plus reviewer-tagged findings

**Decision:** `review_policy.decide(facts, verdict, policy, run) -> Decision` takes only parsed data.
Facts come from fixed, machine-readable places so no NLP is needed:

| Fact | Source |
|------|--------|
| partitions, modules | `utils.parse_partitions_dag(approach.md)` when a DAG block exists; otherwise the fallback parser reads each heading matching `^### Partition \d+: (.+?)( → `(feat/[^`]+)`)?$` and the first `**Modules**:` line (up to the next blank line) under it, splitting on commas; front matter `modules` |
| task count | count of checkbox items in `tasks.md` / `## Tasks` section |
| new dependency | non-empty list under `**New dependencies introduced:**` in `tech-design.md`; a `kind: dependency` entry in `decisions.md` |
| migration | a `Yes` in the `Migration Required?` column of Modified Models; a `kind: migration` entry |
| assumptions | count of `kind: assumption` entries in `decisions.md` |
| directive | any `kind: directive` entry |
| unresolved findings | items under `## Unresolved` in `consistency-findings.md` |
| protected path | `fnmatch` of every module / proposed path against `policy.protected_paths` |
| module overlap | `modules_overlap` of partition modules against modules of registered `branches` in `registry.json` of other initiatives |
| reviewer flags | `spec-review.json` findings whose `category` is `new_dependency`, `migration`, `protected_path` or `directive` |

The reviewer flags exist because the author controls the declared facts: a hidden migration the author
did not declare is caught when the reviewer tags it. Any flag from either source triggers escalation.
`decide` collects all reasons (it does not stop at the first), orders them by a fixed code order, and
returns:

0. exit 1 (`malformed_verdict`) if `spec-review.json` exists but fails schema validation; a missing or stale verdict is not an error, it is an escalate reason (below).
1. `blocked` if `run.json` records `intake.met == false` (normally `check` has already blocked the run), else
2. `escalate` if any trigger fires, the verdict is missing or stale, the run previously escalated, mode
   is `escalate_all`, `enforce` lacks a valid `acceptance` record, or the sample fires, else
3. `auto_approve`.

Sampling: `int(sha256(spec_hash + policy.sampling.salt)[:8], 16) % 10000 < rate * 10000`. No clocks, no
randomness. Ties and missing inputs resolve to `escalate`.

**Rationale:** Determinism lets the same function run in production, unit tests and Eval 2 without a
model. Declared-plus-flagged facts give two independent chances to catch a risky change.

**Affects:** `review_policy.py`, `spec-review.md` (reviewer must tag categories), templates.

### ADR-5: The kickoff gate is fail-closed and not bypassed by deleting state

**Decision:** At the top of `kickoff()`, a guard calls `run_state.approval_required(name)`. It returns
true when any of these hold: `drafts/{name}/run.json` exists; `emergence-config.json` has
`headless: true`; `CICADAS_REQUIRE_APPROVAL=1` is set in the environment; or the committed policy has
`gate_all_kickoffs: true`. If required, kickoff proceeds only when `run.json` exists, parses, has
`approval.hash == spec_hash.compute(name)`, and the approval path is valid; otherwise it prints
`[ERR] approval_required|hash_mismatch|state_unreadable: …` and exits 1 before touching anything.

**Rationale:** If the gate keyed only on `run.json`, an agent could delete it. If it keyed only on a
config flag, an agent could clear the flag. The environment and committed policy give the orchestrator
two switches an agent in a sandboxed run cannot silently change. This is a guardrail, not security: an
agent with unrestricted shell access can alter anything the process can write.

**Auto path:** `decide` writes `approval = {path: "auto", hash, verdict_confidence, reasons: []}` then
calls the same `kickoff()` the CLI uses, passing `intent` from `run.json`. The auto approval is only
written by `decide`; `approve` writes `{path: "human", by, at}`.

**Affects:** `kickoff.py`, `run_state.py`, `headless.py`, `review_policy.py`.

### ADR-6: Gate settings live in the committed policy and the environment

**Decision:** `.cicadas/review-policy.json` (committed, code-reviewed) holds mode, thresholds,
`protected_paths`, sampling, `approvers`, `gate_all_kickoffs` and the `acceptance` record. A different
path may be set with `CICADAS_REVIEW_POLICY`. `headless configure` writes only the preset keys in
`emergence-config.json`, and refuses keys that belong to the policy.

**Rationale:** The policy is the file reviewers already inspect in a diff. Presets are per-run and may be
written by the orchestrator; gates are per-repo and must not travel with a run.

**Approver allowlist:** `headless_config.resolve_approvers()` returns the policy's `approvers` if
present, else the global config's (`~/.cicadas/config.json`, key `headless.approvers`, overridable with
`CICADAS_GLOBAL_CONFIG`). If a list exists, `approve` requires `--by` and refuses an unlisted id; if
none, `--by` is optional. Documented as a guardrail.

**Affects:** `headless_config.py`, `review_policy.py`, `HEADLESS.md`.

### ADR-7: Rubrics are JSON-in-markdown files, one per document type

**Decision:** Each `rubrics/{type}.md` contains prose for agents and a fenced block
```` ```json rubric ```` listing criteria. `rubric.py` extracts the block with a regex (as the partition
parser does) and validates it. Deterministic criteria name a built-in check and arguments; judged
criteria carry a prompt. Built-in checks: `front_matter_keys`, `progress_complete`,
`sections_nonempty`, `no_placeholders`, `table_has_rows`, `every_fr_has_acceptance`,
`partitions_have_modules`, `tasks_map_to_partitions`, `tasks_cover_requirements`, `links_resolve`.
There are twelve rubrics: the eleven document types and `requirements-intake` (ADR-10).

```json
{"id": "tech-design.interfaces-defined", "severity": "blocking", "kind": "judged",
 "statement": "Every new command or interface has syntax, inputs, outputs and errors.",
 "prompt": "For each interface named in the design, locate its contract..."}
{"id": "tech-design.progress-complete", "severity": "blocking", "kind": "deterministic",
 "check": "progress_complete", "args": {}}
```

**Rationale:** Markdown keeps the rubric readable by agents and humans; a JSON block keeps criteria
machine-addressable without YAML. Hashing the files into the skill hash means a rubric edit stales
the acceptance record.

**Affects:** `rubric.py`, `headless.py check`, `spec-review.md`, Eval 1 judges, `validate_skill.py`.

### ADR-8: Acceptance is hash-tied and re-judged against policy-owned thresholds

**Decision:** `headless acceptance-hashes` prints `policy_hash` (policy minus `mode` and `acceptance`),
`skill_hash` (all of `emergence/`, `rubrics/`, `headless/`, `templates/`, `SKILL.md`) and `engine_hash`
(the headless scripts: `headless.py`, `run_state.py`, `spec_hash.py`, `review_policy.py`, `rubric.py`,
`headless_config.py`). The harness writes an `acceptance` record containing those hashes and raw metrics.
`decide` in `enforce` mode recomputes the hashes, compares them, and re-evaluates the metrics against the
policy's `acceptance_thresholds`, so a harness cannot set its own pass bar.

**Rationale:** The brief says "Cicadas version"; a package version does not change when scripts change.
Hashes of the code that implements the decision are stricter and testable.

**Affects:** `headless.py`, `review_policy.py`, `evals/headless/run_evals.py`.

### ADR-9: The eval harness drives the real CLI through Gavel's external subject

**Decision:** Gavel's `test_subject_type: "external"` with `ScriptInputProcessor` runs
`tools/run_scenario.py` per scenario. That script copies the pinned fixture repo to a temp dir, writes
presets, runs the configured agent command (an env-selected runner: `CICADAS_EVAL_AGENT_CMD`), runs the
reviewer command, runs `decide --evaluate-only` and `verify`, and prints one JSON result with artifact
contents and exit codes. Eval 1 scores that with Gavel: `json_schema` and `contains` scorers for
deterministic checks, a `GEval`-style judge against gold labels for content completeness and a separate
judge for rubric conformance. Eval 2 uses `tools/run_decide.py` as the subject over synthetic artifact
sets and `exact_match` against the gold decision, plus a rubric-applying judge for disagreement
reporting. `run_evals.py` runs both, applies gates and writes the `acceptance` block.

**Rationale:** Evaluating the real CLI and files tests what ships. Gavel provides trials, scorers,
reports and CI gating (`gates`, exit 3) already.

**Affects:** `evals/headless/`; nothing in `src/`.

### ADR-10: Intake and the freeze are simple, rubric-driven and detect-not-prevent

**Decision (intake):** Sufficiency of the requirements source is decided by a decision model applied to a
rubric, not by a word-count heuristic. The first step of every plan is `intake`. `next` returns the
source path and `rubrics/requirements-intake.md`; the drafting agent applies the rubric and writes
`intake.json`:

```json
{"schema_version": 1, "source_hash": "sha256:…", "met": false,
 "criteria": [{"id": "intake.states-a-goal", "severity": "blocking", "pass": true, "note": ""},
              {"id": "intake.has-acceptance-signal", "severity": "blocking", "pass": false,
               "note": "No statement of what done looks like.",
               "question": "What observable result shows this change is complete?"}]}
```

`check` validates the schema, that every rubric criterion appears exactly once, and that `source_hash`
matches the source. The only deterministic rule is: any `blocking` criterion with `pass: false` makes
`met` false, moves the run to `blocked`, writes `questions.md` from the failed criteria's `question`
fields and exits 20. A missing or malformed `intake.json` is exit 3 (retry). The outcome is recorded as
`run.json.intake`. `intake.json` is excluded from the spec-set hash. If the agent passes a thin source,
the reviewer and `decide` are still downstream defenses.

**Decision (freeze):** `escalate` and `decide` (on escalate) store the current spec-set hash as
`run.json.frozen_hash`. While the phase is `needs_review`, `check`, `next` and `decide` recompute the
hash and exit 1 with `spec_frozen_modified` if it differs. `resume` clears `frozen_hash` when it moves
the run to `revising`. The freeze is detection only; the real enforcement is that `kickoff` refuses a
hash other than the approved one.

**Resume after blocked:** `resume` in blocked mode copies `answers.md` into `feedback/round-N/answers.md`, then re-issues the step that blocked (recorded as `run.json.blocked_step`, here `intake`) with `answers.md` added to that step's `inputs`. The agent re-applies the rubric to the source plus answers and rewrites `intake.json`; `check` validates it as usual (`source_hash` still refers to the source, and `answers_hash` is recorded when present).

**Source change:** `check` and `decide` recompute the source's sha256; a difference from `run.json.source.sha256` fails `check` with `source_changed` (exit 3 while drafting, escalate in `decide`).

**Verify on unfinished runs:** `verify` exits 1 with `run_incomplete` for phases `configured`, `drafting`, `drafted`, `revising`, `approved` (not yet kicked off) and `abandoned`.

**Rationale:** The Builder chose a model-judged, rubric-based intake over a brittle heuristic, and
"simple and good enough" for the freeze. Both reuse the hash and rubric machinery already in the design.

**Affects:** `rubrics/requirements-intake.md`, `headless.py` (`next`, `check`, `escalate`, `resume`),
`run_state.py`, Eval 1 blocked scenarios.

---

## Data Models

### New Models

`run.json` (schema_version 1):

```json
{
  "schema_version": 1,
  "run_id": "2026-12-23T18:04:11Z-4f2a",
  "name": "headless-cicadas",
  "build_type": "initiative",
  "initiative_profile": "technical",
  "intent": "string, first heading of source unless preset",
  "source": {"path": "requirements.md", "sha256": "sha256:…", "references": []},
  "phase": "drafting",
  "step": {"index": 2, "id": "draft:tech-design.md", "attempts": 0},
  "plan": ["intake", "draft:technical-brief.md", "draft:operator-experience.md", "draft:tech-design.md",
           "draft:approach.md", "draft:tasks.md", "consistency", "drafting_complete"],
  "intake": {"met": true, "failed_criteria": []},
  "frozen_hash": null,
  "spec_set_hash": "sha256:…",
  "review": {"hash": "sha256:…", "verdict": "PASS", "confidence": 0.86},
  "decision": {"value": "escalate", "reasons": [{"code": "policy_escalate_all", "detail": "…"}],
               "at": "…"},
  "escalated_once": true,
  "feedback_rounds": [{"n": 1, "files": ["feedback/round-1/a.md"], "at": "…"}],
  "approval": {"path": "human", "hash": "sha256:…", "by": "approver-agent", "at": "…"},
  "outcome": null,
  "failure": null,
  "history": [{"at": "…", "phase": "drafting", "event": "start"}]
}
```

`spec-review.json` (schema_version 1): `{"schema_version":1,"spec_set_hash":"sha256:…",
"verdict":"PASS|PASS_WITH_NOTES|BLOCK","confidence":0.0-1.0,"reviewer":"free text",
"findings":[{"id":"F1","severity":"blocking|advisory","category":"new_dependency|migration|
protected_path|directive|completeness|consistency|other","criterion":"tech-design.interfaces-defined",
"file":"tech-design.md","message":"…"}]}`. Validation: required keys, enum values, `confidence` in range.

`intake.json`: see ADR-10.

`.cicadas/review-policy.json` (schema_version 1):

```json
{
  "schema_version": 1,
  "mode": "escalate_all",
  "gate_all_kickoffs": false,
  "thresholds": {"min_confidence": 0.8, "max_partitions": 5, "max_tasks": 40, "max_assumptions": 3},
  "protected_paths": ["src/billing/**"],
  "sampling": {"rate": 0.05, "salt": "change-me"},
  "approvers": [],
  "acceptance_thresholds": {"eval1_f1": 0.8, "eval2_wrong_auto_approvals_max": 0.05,
                            "eval2_planted_wrong_auto_approvals_max": 0,
                            "directive_auto_approvals_max": 0, "outcome_mismatches_max": 0},
  "acceptance": null
}
```

`acceptance` (when set): `{"run_id","at","policy_hash","skill_hash","engine_hash","eval1":{"f1","worst_rep_f1","n"},"eval2":{"accuracy","wrong_auto_approval_rate","planted_wrong_auto_approvals","directive_auto_approvals","outcome_mismatches"}}`.

`emergence-config.json` additions: `headless` (bool), `build_type`, `requirements` (path), `references`
(list), `intent` (optional), `commit` (bool, default true), `max_check_attempts` (default 3).

### Modified Models

| Model | Change | Migration Required? |
|-------|--------|-------------------|
| `emergence-config.json` | Add the keys above; existing keys unchanged | No — all optional; absent means interactive |
| `registry.json` | None | No |
| `events.jsonl` | New `headless.*` event types; draft-folder location pre-kickoff | No — additive, same schema |
| `lifecycle.json` | None; protected from rebuild in headless mode | No |

### Schema / Migration Notes

Every new JSON file carries `schema_version`. Loaders refuse a newer major version (exit 1) and ignore
unknown fields. No data migration is needed. Rollback is deleting the new files and setting the policy to
`escalate_all`; `kickoff` for non-headless runs is untouched.

---

## API & Interface Design

### New Endpoints / Commands

Syntax, JSON fields and exit codes are specified in `operator-experience.md` (Affected Surfaces,
Exit-code contract, Reason codes). This section pins the internals.

```
python cicadas.py headless configure {name} key=value [key=value ...]   # validated preset writer
python cicadas.py headless start    {name} [--restart] [--json]
python cicadas.py headless next     {name} [--role drafter|reviewer] [--json]
python cicadas.py headless check    {name} [--json]
python cicadas.py headless scope    {name} --type initiative|tweak|bug --reason TEXT [--profile P] [--json]
python cicadas.py headless decide   {name} [--evaluate-only] [--json]
python cicadas.py headless escalate {name} --reason TEXT [--blocked|--abandon] [--json]
python cicadas.py headless resume   {name} [--json]
python cicadas.py headless approve  {name} [--by ID] [--json]
python cicadas.py headless verify   {name} [--json]
python cicadas.py headless acceptance-hashes [--json]
```

`operator-experience.md` lists the same eleven forms (the Builder ruled that this document takes
precedence where they differ).

Internal call graph: `headless.py` → `headless_config` (validate) → `run_state` (load, transition, save)
→ `spec_hash` / `rubric` / `review_policy` (pure) → `kickoff.kickoff()` (auto path and `resume`) →
`utils.emit` (events). Every subcommand follows one shape:

```python
def cmd_check(args: argparse.Namespace) -> int:
    run: RunState = run_state.load(args.name)           # exits 1 (fail closed) on any read error
    with run_state.locked(args.name):
        result: CheckResult = rubric.run_checks(run, ...)
        run = run_state.apply(run, result)             # pure transition
        run_state.save(run)
        persist.commit_step(run)                       # git add/commit under ADR-2
    return emit(result.to_json(), args.json, exit_code=result.exit_code)
```

### Interface Contracts

```python
# run_state.py
Phase = Literal["configured","drafting","drafted","needs_review","revising","blocked",
                "approved","kicked_off","failed","abandoned"]

@dataclass(frozen=True)
class RunState: ...                                    # fields mirror run.json

def load(name: str) -> RunState: ...                   # raises RunStateError (maps to exit 1)
def save(run: RunState) -> None: ...                   # atomic write
def transition(run: RunState, event: str, **data) -> RunState: ...   # pure; raises on illegal move
@contextmanager
def locked(name: str) -> Iterator[None]: ...           # fcntl.flock on run.lock, non-blocking
def approval_required(name: str) -> bool: ...          # run.json, headless flag, env var or policy switch
def approval_valid(name: str) -> ApprovalCheck: ...    # recompute hash, compare with the approval record

# spec_hash.py
def documents_for(build_type: str, profile: str | None, folder: Path) -> list[Path]: ...
def compute(folder: Path, build_type: str, profile: str | None) -> str: ...

# review_policy.py
@dataclass(frozen=True)
class Decision:
    value: Literal["auto_approve", "escalate", "blocked"]
    reasons: list[Reason]                               # code, detail; fixed ordering

def collect_facts(folder: Path, registry: dict) -> Facts: ...        # parsing only
def decide(facts: Facts, verdict: Verdict | None, policy: Policy, run: RunState) -> Decision: ...

# rubric.py
@dataclass(frozen=True)
class Criterion: id: str; severity: str; kind: str; check: str | None; args: dict; prompt: str | None
def load(doc_type: str) -> list[Criterion]: ...
def run_deterministic(doc: Path, doc_type: str) -> list[Failure]: ...
```

### Backward Compatibility

- Existing commands keep their signatures and outputs. `kickoff` differs only when approval is required
  (ADR-5); a repo with no headless run, flag, env var or policy behaves exactly as before.
- `emit_event` and `get_events` fall back to the draft folder only when `active/{name}/` does not exist
  and `drafts/{name}/` does, which does not happen in today's flows after kickoff.
- `create-lifecycle` refuses only when `headless` is true in the config and the file exists.
- Reserved exit codes (2, 4–9, 11–19) leave room to extend without breaking pipelines.

### Gate marker enforcement

Markers match `\[Builder gate: ([a-z0-9][a-z0-9-]*)\]`. `validate_skill` scans `emergence/*.md` and
`SKILL.md` and requires `HEADLESS.md` to contain a table row starting with `` | `{id}` | ``. The same
check fails when `HEADLESS.md` maps an id that no module uses (a stale map). Initial inventory, from
reading this repo: `start-name`, `start-source`, `start-pace`, `start-pr`, `start-lifecycle-rebuild`,
`scope-gate`, `untrusted-input`, `tasks-present`, `consistency-wait`, `approach-artifact-type`,
`multirepo-escalation`, `tweak-intake`, `bug-repro`, `escalate-to-initiative`, `no-proceed-without-approval`.
The set is finalized when the markers are added; it is open until then.

---

## Implementation Patterns & Conventions

### Naming Conventions

| Construct | Convention | Example |
|-----------|-----------|---------|
| Python functions/modules | `snake_case` | `compute_spec_hash`, `run_state.py` |
| Classes | `PascalCase` | `RunState`, `Decision` |
| Constants | `UPPER_SNAKE` | `EXIT_NEEDS_REVIEW = 10` |
| Reason codes | `lower_snake` strings | `protected_path` |
| Criterion ids | `{doc-type}.{kebab}` | `tasks.map-to-partitions` |
| Event types | dotted lower | `headless.decided` |
| Commits | `headless({name}): {step}` | `headless(x): draft:tech-design.md` |

### Error Handling Pattern

```python
class HeadlessError(Exception):
    code: str          # stable reason code, e.g. "state_unreadable"
    fix: str           # exact corrective command or file

def main(argv: list[str] | None = None) -> int:
    try:
        return dispatch(argv)
    except HeadlessError as e:
        run_state.record_failure_best_effort(e)          # never raises
        return report_error(e)                           # "[ERR] code: msg" + "fix: …", exit 1
```

**Rules:**
- Catch broad exceptions only at `main`, where they become `failed`; everywhere else catch specific types.
- Never swallow a read error. Missing optional files are explicit (`path.exists()`), corrupt ones raise.
- Every `[ERR]` line carries a reason code and a `fix:` line (see `operator-experience.md`).
- No command prompts, reads stdin or waits.
- `--json` writes exactly one object to stdout; everything else goes to stderr.

### Testing Pattern

```python
class TestDecide(CicadasTest):
    def test_protected_path_escalates(self) -> None:
        folder: Path = self.make_run(build_type="initiative", modules=["src/billing/x.py"])
        decision: Decision = decide(collect_facts(folder, {}), PASS_VERDICT, ENFORCE_POLICY, RUN)
        self.assertEqual(decision.value, "escalate")
        self.assertIn("protected_path", [r.code for r in decision.reasons])
```

**Coverage expectations:** 90%+ on `run_state`, `spec_hash`, `review_policy`, `rubric`; every reason code
has a test; every exit code has an e2e test per build type.
**Mocking strategy:** None for filesystem and git (real temp repos). The agent is faked by a scripted
function that writes fixture documents when `next` asks, so the e2e tests exercise the real driver.
`FakeAgent` and `FakeReviewer` live in `tests/headless_support.py` and are reused by Eval 2 setup.

---

## Security & Performance

### Security

| Concern | Mitigation |
|---------|-----------|
| Requirements source, feedback, answers contain directives | Treated as data; `decisions.md` records suspected directives (`kind: directive`); reviewer also tags; policy escalates; no command executes content |
| Agent edits policy or `run.json` | Gate also keyed on env var and committed policy; approval hash recomputed from the files at kickoff; `verify` re-derives outcomes; orchestrator should diff changed paths. Documented limitation: not enforceable inside Cicadas |
| Forged approval or reviewer identity | `--by` and `reviewer` are labels, not authentication; the orchestrator is the trust boundary and should run `approve` and the reviewer itself |
| Stale verdict reused | `spec-review.json` carries the hash; `decide` rejects mismatch |
| Path traversal in `requirements` or `references` | Resolve and require the path be inside the repo root unless an absolute path is explicitly allowed by the policy (`allow_external_sources`, default false) |
| Concurrent runs corrupt state | `fcntl.flock` per command, live-phase check, atomic writes |
| Secrets in eval runs | Gavel `{{VAR}}` substitution from `.env`; fixtures contain no real credentials; `.env` is gitignored |
| Eval agent runs arbitrary shell | Harness runs the agent command in a temp copy of the fixture repo; not in the real repo |

### Performance

| Concern | Target | Approach |
|---------|--------|---------|
| Driver command latency | under 2 s excluding agent time on a typical repo | No network; hash a handful of files; read `registry.json` once |
| `decide` / `verify` | no model calls | Pure functions |
| Eval cost | bounded per run | `max_budget` setting in the harness; repetitions configurable; real-agent Eval 1 on demand |
| Event log growth | negligible | One small line per step |

### Observability

- **Logs:** `[OK]/[WARN]/[ERR]` lines plus Python logging at `LOG_FORMAT` to stderr.
- **Events:** `headless.started|step|checked|reviewed|decided|escalated|resumed|approved|abandoned|failed`
  via `emit`, each with `run_id`, `phase` and key data (hash, reasons, identity).
- **Traces:** existing `tracing` spans are reused through `emit_event`; no new tracing code.

---

## Implementation Sequence

Partitions run strictly one after another (no declared DAG, no parallel worktrees), in this order. Each
merges into the initiative branch before the next starts.

1. **Config and presets** — `headless_config.py`, `configure`, `create_lifecycle` protection,
   `command_registry` wiring, `emit_event`/`get_events` draft fallback.
2. **Run state and driver** — `run_state.py` (including `approval_required`/`approval_valid`),
   `spec_hash.py`, `headless.py` (`start`, `next`, `check`, `scope`, `verify`), the `intake` step and
   `intake.json`, persistence, freeze detection, exit codes, rubric loader with the deterministic checks
   for every document type.
3. **Review and policy** — verdict schema and validation, `review_policy.py`, `decide`, `escalate`,
   sampling, `acceptance-hashes`, templates.
4. **Approval and resume** — `kickoff` gate, `approve`, `resume` (feedback, blocked), events, `status`,
   `archive` verification.
5. **Skill integration** — markers across modules, `HEADLESS.md`, `spec-review.md`, `validate_skill`
   rules, judged-criteria text in every rubric.
6. **Eval assets** — fixture repo, 24 scenarios and gold labels, Eval 2 synthetic sets and gold
   decisions, Gavel config, adapters, Eval 1 and Eval 2 judges, rubric-applying judge, hand-labeled judge
   validation sample, `run_evals.py` and the acceptance writer, reference policy. Built against the real
   CLI, so there is no stub.
7. **Verification and docs** — `FakeAgent`/`FakeReviewer`, e2e per exit code and build type,
   interactive regression, the contract test over the eval fixtures, agent-in-the-loop check, docs.
8. **Eval run and acceptance** — judge validation, full Eval 1 and Eval 2 runs, report, the `acceptance`
   record, review of Eval 2 disagreements. The only step that spends model budget; it gates documenting
   `enforce` as usable. Defects found in earlier partitions are fixed on a new `fix/` branch from the
   initiative branch, then the affected evals re-run.

**Contract discipline:** The schemas, reason codes, exit codes and fact-extraction formats in this
document are frozen once the Builder approves the spec set. Because the evals are built after the driver,
they are written against the real CLI. If the Builder starts partition 6 earlier in a separate worktree,
it uses canned CLI outputs, and the contract test in partition 7 catches any drift before the final run.

**Known implementation risks:**
- **Pre-kickoff event location** touches `emit_event`/`get_events`, which every lifecycle script uses.
  Spike first and cover with tests that no existing flow changes.
- **Gavel config schemas** are not in its README (`docs/specs/schema-configs.md` holds them). Read them
  and spike one scenario through `ScriptInputProcessor` before committing to the harness layout.
- **Declared-fact parsing** depends on stable template headings; changes to `tech-design.md` template
  headings must update the parser and the rubric together, covered by a template regression test.
- **Eval variance and cost** are unknown until a first full run; budget and repetitions may need tuning.
- **Eval assets drifting from the CLI** is low risk because they are built after the driver, against the
  real CLI; the contract test in partition 7 catches drift if they are started earlier.
- **Judge reliability** must be demonstrated on hand-labeled samples (built in partition 6) before F1 is
  used as a gate in partition 8.
- **Intake judged by a model** can pass a thin source; the reviewer, the policy and the blocked-scenario
  evals are the defenses, and the intake rubric is part of the skill hash.

**Resolved here from the brief's Tech Design questions:** commit per step on the current branch with no
branch creation or push by the driver (ADR-2); hash file lists (ADR-3); approver identity and global
allowlist (ADR-6); eval location `evals/headless/` (Structure); Gavel: external `ScriptInputProcessor`,
pinned version to be chosen at spike time, agent runner via `CICADAS_EVAL_AGENT_CMD`, judge model and
budget remain open. Eval thresholds are policy-owned and still the Builder's proposals.

## Implementation Deviations (Reflect)

- `RunState` wraps a dict rather than being a frozen dataclass.
- `abandon` exits 1 (per operator-experience). Added reason code `escalation_requested`; error codes `malformed_verdict`, `run_incomplete`, `approver_not_allowed`, `policy_unreadable`, `kickoff_failed`.
- `next` for the intake step returns `schema` and `source_sha256`; tweak and bug draft steps carry a scope note (found by Eval 1).
- The tweaklet rubric counts stored-field renames and compatibility handling as migrations.
- Migration detection reads any `Migration Required` table column, not only Data Models.
- Eval harness: agents and judges run through `claude -p`; one repetition per scenario was run; judge validation against a hand-labelled sample was not done.
