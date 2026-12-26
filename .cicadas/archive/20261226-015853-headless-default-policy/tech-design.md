---
summary: "Extend the existing headless policy engine (review_policy.py) rather than replace it: a packaged default-policy.json (schema 2, enforce mode, no acceptance record) is the base layer under any schema 2 project policy file; schema 1 project files merge over the legacy defaults and behave as before. decide() splits reasons into hard triggers (always escalate, listed once here) and soft warnings (escalate only past per-build-type extreme thresholds); a sampled run escalates. Verdicts gain files_read checked against spec_hash.required_docs; dependencies carry a build-time/runtime class; headless_policy.py implements `policy show|init|set`. All runtime acceptance machinery (acceptance_valid, policy/skill/engine hashes, acceptance-hashes, acceptance block, acceptance_thresholds) is removed; the spec-set hash is unchanged; evals become a maintainer release gate under evals/."
phase: "tech"
when_to_load:
  - "When implementing or reviewing the policy engine, default policy file, hard/soft trigger split, reason codes, files_read check, policy CLI, or the eval release gate."
  - "When checking whether changes still conform to the agreed technical approach."
depends_on:
  - "technical-brief.md"
  - "operator-experience.md"
modules:
  - "src/cicadas/scripts/review_policy.py"
  - "src/cicadas/scripts/headless_policy.py"
  - "src/cicadas/headless/default-policy.json"
  - "evals/headless"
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
next_section: "Implementation Sequence"
---

# Tech Design: headless-default-policy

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

**Summary:** The current engine in `review_policy.py` already has the right shape: `load_policy()` merges a project file over `DEFAULT_POLICY`, `collect_facts()` extracts facts from the drafts, and a pure `decide()` collects reasons ordered by `REASON_ORDER`. This design keeps that shape and changes three things: (1) the base layer for schema 2 becomes a packaged `default-policy.json` in enforce mode; (2) `decide()` classifies each reason as a hard trigger or a soft signal, where soft signals become warnings unless they pass an extreme threshold chosen per build type; (3) the runtime acceptance mechanism is removed entirely (approver direction, round 1): quality of the shipped tooling is proven by the maintainer's release-time evals, not checked by the user's runtime. A new `headless_policy.py` exposes `policy show|init|set`.

### Cross-Cutting Concerns

1. **Fail closed** — an unknown, unreadable or unclassifiable input (missing `files_read`, unclassified dependency, malformed policy) escalates; it never auto-approves.
2. **Legacy equivalence** — a policy file with `schema_version` 1 merges over the legacy `DEFAULT_POLICY` (including its own `mode`, default `escalate_all`) and evaluates as today (R9). New behavior is selected by `schema_version` 2, which the packaged default and `policy init` write.
3. **Pure decision function** — `decide()` stays pure and fully unit-testable on real fixture folders; all I/O stays in `collect_facts()` and the CLI layer.
4. **Reasons are data** — each reason carries a `code`, `detail` and a `kind` of `hard` or `soft`, so `status`, `verify`, `escalation.md` and evals read one structure.
5. **No runtime acceptance** — nothing at runtime computes or compares policy, skill or engine hashes. The spec-set hash (run integrity) is a different thing and is unchanged.

### Brownfield Notes

- Touches: `review_policy.py` (DEFAULT_POLICY, load_policy, load_verdict, collect_facts, decide; removes `policy_hash`, `skill_hash`, `engine_hash`, `acceptance_valid`), `headless.py` and the driver (dispatch `policy`, drop `acceptance-hashes` and acceptance output), `run_state.py`, decisions parsing, the spec-review instructions, templates, `evals/headless`, `release-notes.md`.
- Must not change: exit codes, the approver allowlist and `--by` handling, existing reason codes and their meaning (except `acceptance_missing_or_stale`, which is no longer emitted), the `escalate_all` code path, spec-set hash computation (`spec_hash.py`).
- Existing patterns to follow: `HeadlessError(code, message, hint)` for failures, `--json` output through `headless_common`, stdlib-only code, type hints on all signatures.

---

## Tech Stack & Dependencies

| Category | Selection | Rationale |
|----------|-----------|-----------|
| **Language/Runtime** | Python 3.10+ stdlib only | Project constraint; matches existing scripts |
| **Framework** | None | CLI scripts dispatched by `cicadas.py` and `headless.py` |
| **Database** | None | State is JSON and Markdown files |
| **Testing** | `unittest` style, run with pytest, real temp dirs and git | Project test conventions |
| **Key Libraries** | `json`, `fnmatch`, `re`, `secrets`, `argparse` | All stdlib |

**New dependencies introduced:**
- none

**Dependencies explicitly rejected:**
- `jsonschema` — would add a runtime dependency; verdict and policy validation stay hand-written like `load_verdict`.

---

## Project / Module Structure

```
src/cicadas/
├── headless/
│   ├── HEADLESS.md                  # [MODIFIED] default, trigger model, no-protected-paths note, "eval results describe shipped defaults"; gate table unchanged in shape
│   └── default-policy.json          # [NEW] packaged schema 2 default, enforce mode, no acceptance record
├── scripts/
│   ├── review_policy.py             # [MODIFIED] layered load, hard/soft split, files_read; acceptance and hash functions removed
│   ├── headless_policy.py           # [NEW] policy show / init / set
│   ├── headless.py                  # [MODIFIED] dispatch `policy`; `acceptance-hashes` removed
│   ├── spec_hash.py                 # [UNCHANGED] spec-set hash and required_docs
│   ├── command_registry.py          # [UNCHANGED] `headless` already forwards its subcommands
│   └── run_state.py                 # [MODIFIED] persist warnings and reasons for status/verify
├── emergence/spec-review.md         # [MODIFIED] files_read in the verdict schema
└── templates/decisions.md           # [MODIFIED] build-time / runtime dependency form
evals/headless/
├── advise.py                        # [NEW] reads run reports and prints advisory notes (never fails)
├── reference-policy.json            # [MODIFIED] schema 2 reference for new scenarios; schema 1 kept for regression
├── scenarios/                       # [MODIFIED] one case per hard trigger and warn-only signal
└── reports/                         # [MODIFIED] one report per run
release-notes.md                     # [MODIFIED] eval summary per release
tests/
├── test_review_policy.py            # [MODIFIED] acceptance-validity test removed
├── test_headless_policy.py          # [NEW]
└── test_eval_advice.py              # [NEW] advisory read-out on synthetic reports
```

**Key structural decisions:**
- Policy CLI logic lives in its own module so `review_policy.py` stays the pure engine.
- The packaged default is data, not code, so `policy show` and `policy init` read the same file the engine uses.
- Anything that inspects eval results lives under `evals/` and `tests/`, never in `src/`.

---

## Architecture Decisions (ADRs)

### ADR-1: Layered policy with a packaged default; schema 1 stays on legacy defaults

**Decision:** `load_policy()` selects the base layer by the project file's `schema_version`. No project file: the packaged `default-policy.json` is the effective policy (schema 2, `enforce`). Project file with `schema_version` 2: deep-merged over the packaged default (dict keys merged, others replaced). Project file with `schema_version` 1 (or absent): merged over the legacy `DEFAULT_POLICY` exactly as today, so its own `mode` (default `escalate_all`) governs and no schema 2 key (`soft_signals`, sampling defaults) leaks in. A unit test covers a schema 1 file with and without `mode`.

**Rationale:** The default must work with no setup (goal 1) and the merge mechanism exists. A schema 1 file is an explicit user choice made against the old defaults and must behave as before (R9, review F2). Rejected: generating a project file during `start` (surprising writes, drift) and keeping the default in Python code (`policy show` and `init` should read the same data the engine uses).

**Affects:** `load_policy`, `policy show`, `policy init`, evals reference policies.

### ADR-2: Hard and soft reasons, escalation only on hard or extreme

**Decision:** Each reason has a `kind`. The hard-trigger list and exact reason codes are defined once, in the table below. A soft signal becomes a hard reason only when it passes the extreme threshold for the run's build type; below that it is a warning. A breached extreme threshold reuses the legacy code with an `extreme` note in the detail.

| # | Hard trigger (R2) | Reason code(s) | Kind |
|---|-------------------|----------------|------|
| 1 | Protected path touched | `protected_path` | hard |
| 2 | Migration | `migration` | hard |
| 3 | New runtime dependency (build-time is a warning; unclassified is runtime) | `new_dependency` | hard |
| 4 | Directive in untrusted input | `suspected_directive` | hard |
| 5 | Module overlap with active work | `module_overlap` | hard |
| 6 | Reviewer BLOCK verdict | `reviewer_block` | hard |
| 7 | Unresolved consistency findings | `unresolved_findings` | hard |
| 8 | Stale or missing reviewer verdict (one trigger, two codes) | `stale_verdict`, `missing_verdict` | hard |
| 9 | Required document the reviewer did not read, or no `files_read` | `unread_document` | hard |

Nine triggers, ten codes. Existing safety reasons that stay and are also hard: `intake_incomplete`, `source_changed`, `previously_escalated`, `policy_escalate_all`, and `sampled` (a run selected by sampling escalates for human review). `acceptance_missing_or_stale` is no longer produced. Soft signals: `low_confidence`, `too_many_assumptions`, `too_large` (partitions, tasks), and build-time dependencies, reported as warnings with codes `low_confidence`, `too_many_assumptions`, `too_large`, `build_dependency`. Tests cover every code in the table and every soft code both as warning and as extreme escalation.

**Rationale:** Matches R2 and R3 and the first run's evidence that assumption counts and build-time dependencies are poor risk proxies. Existing codes are kept so evals and docs remain valid.

**Affects:** `decide`, `REASON_ORDER`, `Decision`, `run_state`, `escalation.md`.

### ADR-3: Per-build-type extreme thresholds in schema 2

**Decision:** Schema 2 policies hold `soft_signals` with a `warn` value and an `extreme` value for each of `confidence`, `assumptions`, `partitions`, `tasks` and `build_dependencies`, keyed by build type (`tweak`, `bug`, `initiative`). Confidence uses a floor (escalate below `extreme`); the others use a ceiling (escalate above `extreme`). Numbers are chosen in Approach from existing eval data and the first run's findings, then fixed in `default-policy.json`; the tweak values must be strictly lower than the initiative values for `assumptions` so the tweak/initiative difference is testable.

**Rationale:** A tweak with 8 assumptions is a different signal from an initiative with 8. Keeping `warn` separate from `extreme` makes warnings visible without gating. Rejected: one global threshold set (the failure mode in the first run).

**Affects:** `default-policy.json`, `decide`, `policy set`.

### ADR-4: Remove runtime acceptance; keep the spec-set hash

**Decision:** Remove `acceptance_valid()`, `policy_hash()`, `skill_hash()`, `engine_hash()`, the `acceptance-hashes` subcommand, the `acceptance` block handling and `acceptance_thresholds`. `enforce` mode needs nothing but the policy. `load_policy` ignores `acceptance` and `acceptance_thresholds` keys when present (no error, no warning), and `policy set` and `init` never write them. The spec-set hash in `spec_hash.py`, which binds a verdict and an approval to the exact reviewed documents, is unchanged; `stale_verdict` and `missing_verdict` stay hard triggers.

**Rationale:** Approver direction: tool quality is the maintainer's release job. With no runtime comparison there is nothing to narrow, no legacy hash to keep, and no migration of existing acceptance records (review finding F1 disappears). A user who edits their own policy owns that choice; HEADLESS.md says the eval results describe the shipped defaults. The spec-set hash is run integrity, not tooling quality, so it stays.

**Affects:** `review_policy.py`, `headless.py`, `run_state.py`, `evals/headless` (reference policy and the acceptance-validity test), docs.

### ADR-5: Evals are advisory maintainer tooling under evals/

**Decision (amended after approver feedback, 2026-12-25):** The evals are advice for the maintainer, not a release gate. The maintainer runs Eval 1 and Eval 2 when useful, with any agent harness and model; a run worth keeping writes a report in `evals/headless/reports/`. `evals/headless/advise.py` reads a report and prints a note for anything below the reference levels (wrong, planted and directive auto-approvals 0, outcome mismatches 0, Eval 1 F1 at least 0.8). It always exits 0 (2 if the report is unreadable), so it never fails a build or a release. `tests/test_eval_advice.py` tests it on synthetic reports; `test_reference_policy_acceptance_valid_if_present` is removed. Nothing under `src/` reads eval results, and nothing at runtime depends on them.

**Rationale:** Keeps the evidence in the repo, out of the shipped runtime, and keeps Cicadas neutral about harness and model (the agents default to `claude -p` but can be pointed at any CLI). Exact report fields are confirmed from `evals/headless/README.md` when the partition starts.

**Affects:** `evals/headless`, `tests/`, `release-notes.md`.

### ADR-6: Reviewer coverage via files_read, unclassified dependencies as runtime

**Decision:** `load_verdict` accepts an optional `files_read` list of paths; `decide` compares basenames against `spec_hash.required_docs(build_type, profile)`. For schema 2 policies a missing field or a missing required document yields hard `unread_document` naming the document. For schema 1 policies a verdict without `files_read` is accepted as today; if the field is present it is checked. Dependencies parsed from `decisions.md` and the `New dependencies introduced` list carry a class from a `build-time:` or `runtime:` prefix; no prefix means runtime.

**Rationale:** Makes confidence trustworthy (goal 3) while preserving old verdicts under old policies. Defaulting to runtime keeps the failure mode safe.

**Affects:** `load_verdict`, `Verdict`, `collect_facts`, `Facts`, spec-review instructions, `decisions.md` template.

### ADR-7: A sampled run escalates

**Decision:** Sampling is deterministic per run from the policy salt and rate, as today. A run selected by sampling yields hard reason `sampled` ("selected for random human review") and exit 10; it is never auto-approved with a flag. Rate 1.0 escalates every run that would otherwise auto-approve; rate 0.0 never samples.

**Rationale:** Matches existing code and the approver's direction (review F4); a flag nobody reads is not an audit.

**Affects:** `decide`, operator-experience, tests.

---

## Data Models

### New Models

Default policy file (schema 2), abbreviated:

```json
{
  "schema_version": 2,
  "profile": "default",
  "mode": "enforce",
  "soft_signals": {
    "confidence": {"initiative": {"warn": 0.8, "extreme": 0.5}},
    "assumptions": {"initiative": {"warn": 3, "extreme": 15}},
    "build_dependencies": {"initiative": {"warn": 1, "extreme": 10}},
    "partitions": {"initiative": {"warn": 5, "extreme": 12}},
    "tasks": {"initiative": {"warn": 40, "extreme": 120}}
  },
  "protected_paths": [],
  "sampling": {"rate": 0.05, "salt": "change-me"},
  "approvers": []
}
```

Each signal has the same shape under `tweak` and `bug` with their own numbers. The values shown are starting points, finalized in Approach from eval data. There is no `acceptance` block and no `acceptance_thresholds`.

**Key field decisions:**
- `profile` — names the profile the file was written from (`default` or `escalate_all`), reported by `policy show`.
- `warn` — the level at which a warning is recorded; `extreme` — the level at which the signal becomes a hard reason.
- `protected_paths` ships empty: the default enforces no protected paths until the user sets them. `policy show` prints a notice and HEADLESS.md says so (review F6).

Run record additions: `warnings` (list of reason objects with `kind: soft`) and `reasons` (list with `kind`), written by the decide step.

### Modified Models

| Model | Change | Migration Required? |
|-------|--------|-------------------|
| Policy file | New schema 2; schema 1 loads over legacy defaults unchanged; `acceptance` and `acceptance_thresholds` keys ignored in any schema | No |
| Reviewer verdict `spec-review.json` | Optional `files_read` list | No |
| `Facts` | Add `runtime_dependencies`, `build_dependencies`, `build_type`, `doc_profile` (renamed from `profile` so it is not confused with the policy file's `profile`; `new_dependencies` stays as every new dependency) | No |
| `Decision` | Add `warnings` list; `Reason` gains `kind` | No |
| `decisions.md` dependency lines | Optional `build-time:` / `runtime:` prefix | No |

### Schema / Migration Notes

No data migration: every change is additive or a removal of runtime-only behavior, and defaults preserve old behavior (schema 1 equals legacy path, missing prefix equals runtime, leftover acceptance keys ignored). Old run directories keep verifying because `verify` recomputes from files and treats absent `warnings` as empty.

---

## API & Interface Design

### New Endpoints / Commands

```
cicadas headless policy show [--build-type T] [--json]
Output:  profile, source (default|project), mode, schema_version, soft_signals (all build types, or only T), protected_paths, sampling
Text:    when protected_paths is empty, a line: "No protected paths are set; set protected_paths for sensitive areas."
Errors:  policy_unreadable (exit 1) when the project file is malformed; exit 1 for an unknown build type

cicadas headless policy init --profile NAME [--force] [--json]
Input:   NAME is default or escalate_all
Output:  path written, profile
Errors:  exit 1 when the file exists and --force is absent; exit 1 for an unknown profile

cicadas headless policy set KEY VALUE [--json]
Input:   KEY is MODE, sampling.rate, or SIGNAL.BUILD_TYPE[.warn|.extreme] (SIGNAL is confidence, assumptions, build_dependencies, partitions, tasks; default level is extreme)
Output:  key, old, new
Errors:  exit 1 for an unknown key, a value of the wrong type or range, or an unreadable file; the file is left unchanged
```

`policy set` creates the project file from the default profile if absent and writes atomically. No command reports acceptance. The `acceptance-hashes` subcommand is removed from `headless.py` and returns the standard unknown-subcommand failure.

### Interface Contracts

```python
@dataclass(frozen=True)
class Reason:
    code: str
    detail: str
    kind: str = "hard"          # "hard" | "soft"

@dataclass(frozen=True)
class Decision:
    value: Literal["auto_approve", "escalate", "blocked"]
    reasons: list[Reason] = field(default_factory=list)
    warnings: list[Reason] = field(default_factory=list)

def decide(facts: Facts, verdict: Verdict | None, policy: dict[str, Any], run_data: dict[str, Any],
           spec_set_hash: str) -> Decision: ...
```

`decide` drops its former `acceptance` parameter. It reads `facts.build_type` and `facts.doc_profile` to select thresholds and required documents.

### Backward Compatibility

- Schema 1 policy files: merged over the legacy defaults and evaluated by the legacy path, with identical reasons and exit codes except that `acceptance_missing_or_stale` is no longer emitted.
- An explicit `escalate_all` policy always yields `policy_escalate_all` and so never auto-approves, as today.
- Policy files holding `acceptance` or `acceptance_thresholds` load without error; the keys are ignored.
- New JSON keys in `status` and `verify` are additive.
- Existing eval scenarios keep their expected outcomes under the schema 1 reference policy; new scenarios target schema 2.

---

## Implementation Patterns & Conventions

### Naming Conventions

| Construct | Convention | Example |
|-----------|-----------|---------|
| Functions | snake_case | `soft_signal_levels()` |
| Classes | PascalCase | `Reason` |
| Constants | UPPER_SNAKE | `HARD_REASONS` |
| Reason codes | snake_case, existing codes preserved | `unread_document` |

### Error Handling Pattern

```python
raise HeadlessError("policy_key_unknown", f"unknown policy key {key!r}", "run `headless policy show --json` to see valid keys")
```

**Rules:**
- Raise `HeadlessError` with a hint for every operator-facing failure; the CLI layer prints it and exits 1.
- Never swallow a parse error in the decision path; unreadable inputs escalate.

### Testing Pattern

```python
class TestDefaultPolicy(CicadasTest):
    def test_no_policy_file_auto_approves_clean_run(self) -> None:
        folder = self.make_clean_drafts("demo")
        decision = decide(collect_facts(folder, "initiative", [], {}, load_policy(), "demo"), verdict, load_policy(), {}, spec_hash)
        self.assertEqual(decision.value, "auto_approve")
```

**Coverage expectations:** every reason code in the ADR-2 table has a direct test (including both `stale_verdict` and `missing_verdict`); each soft signal has a warn-only test and an extreme-breach test; the same assumption count escalates for `tweak` but not `initiative`; `policy show --build-type` is tested; a schema 1 file keeps legacy defaults; a policy with stale `acceptance` keys loads and behaves identically to one without.
**Mocking strategy:** none for filesystem or git; real temporary directories only.

---

## Security & Performance

### Security

| Concern | Mitigation |
|---------|-----------|
| Auto-approval of a risky run | Hard triggers are unconditional; `escalate_all` stays available; the evals (advisory) track wrong auto-approvals, which should be zero; sampling escalates a share of runs to a human |
| Forged `files_read` | It is a guardrail, not authentication (HEADLESS.md Limits); a missing field escalates and the reviewer instructions require listing only files actually opened |
| User loosens their own policy | The user's choice, documented; eval results describe the shipped defaults only; thresholds never relax hard triggers |
| No protected paths by default | `policy show` notice and HEADLESS.md instruct users to set `protected_paths` |
| Verdict or approval reused after the specs changed | Spec-set hash unchanged; `stale_verdict` is a hard trigger |
| Untrusted input | Content of requirements stays data; suspected directives remain a hard trigger |

### Performance

| Concern | Target | Approach |
|---------|--------|---------|
| `policy show` latency | under 1 second | Reads one or two small JSON files; no hashing |
| `decide` | unchanged or faster | Same single pass over facts; acceptance hashing removed |

### Observability

- **Logs:** `decide` records every reason and warning with `kind` to the run record; the CLI logs through the existing `LOG_FORMAT` setup.
- **Metrics:** none.
- **Traces:** none; `verify --json` is the audit surface.

---

## Implementation Sequence

1. **Foundation** *(blocking)* — `Reason.kind`, `Decision.warnings`, `Facts` additions, `files_read` and dependency-class parsing, schema-selected layered loader, removal of acceptance and hash functions.
2. **Core logic** *(depends on 1)* — hard/soft split and per-build-type thresholds in `decide`; `unread_document`; `sampled` as an escalation; legacy path preserved.
3. **CLI layer** *(depends on 1)* — `headless_policy.py` with `show`, `init`, `set`; remove `acceptance-hashes`; `status`/`verify` output of warnings and reasons.
4. **Packaged default** *(depends on 2)* — write `default-policy.json` with provisional thresholds.
5. **Testing** *(parallel with 2-3)* — unit tests per reason code, signal, CLI command; legacy equivalence tests.
6. **Advisory evals** *(depends on 2-4)* — `advise.py` and its test, scenarios, re-run Eval 1 and Eval 2, record reports and the `release-notes.md` summary.
7. **Docs** *(depends on 3)* — HEADLESS.md, README, agents.md, CLAUDE.md, spec-review and decisions templates.

**Parallel work opportunities:** CLI module and tests can proceed alongside the decide changes once the data models in step 1 land; docs can start once command syntax is fixed.

**Known implementation risks:**
- Threshold values chosen without enough data: derive from existing eval runs first, then confirm in the re-run against the zero bar.
- Late behavior-bearing changes after the final eval run: treat any such change as requiring a re-run before release; this is a maintainer process rule, not a runtime check.

## Implementation Notes (partition feat/policy-engine)

- `load_policy` is schema-selected (`packaged_default()`, `is_current_schema()`); `acceptance` and `acceptance_thresholds` keys are popped on load.
- `decide` has a schema 2 soft-signal path (`_decide_soft`, `_thresholds`) and the legacy hard-threshold path for schema 1. `unread_document` is produced by `_unread`; a schema 1 verdict with no `files_read` is still accepted.
- Dependency classes come from `classify_dependency`; `collect_facts` takes `doc_profile`.
- `run_state.decision_reasons` and `decision_warnings` read the persisted decision; absent `kind` reads as hard and absent `warnings` as empty. `escalation.md` gains a Warnings section.
- The `acceptance-hashes` subcommand was removed here, not in the CLI partition, because its functions were deleted. The eval tooling (`eval_policy`) now writes a schema 1 policy and ignores `acceptance`; the `defect-acceptance-stale` synthetic case was dropped. The evals partition finishes the rest.
- The default `soft_signals` numbers are the provisional values in `default-policy.json` (tweak and bug lower than initiative); task 32 finalizes them.

## Implementation Notes (partition feat/policy-cli)

- `headless_policy.py` holds `show`, `init` and `set`; `headless.py` dispatches `policy` with a nested subparser. Writes are atomic (temp file then `os.replace`) and `set` validates the whole result before writing.
- `set` also accepts `protected_paths` (comma-separated globs, empty clears it), because the default ships with none and the `show` notice points there. It refuses a schema 1 file (`policy_schema_1`) and checks that `warn` and `extreme` stay ordered (`invalid_value`).
- `init --profile escalate_all` writes the full default document with `mode: escalate_all`, so it stays a schema 2 file that `set` can edit.
- `verify --json` now includes `reasons` (with `kind`) and `warnings` in every outcome. There is no `status --json`; the `cicadas status` Headless line appends `, N warnings` instead.
- Tests are in `tests/test_headless_policy_cli.py` (separate from the engine tests in `tests/test_headless_policy.py`).

## Implementation Notes (partition feat/evals-docs)

- `evals/headless/advise.py` (was `release_bar.py`) reads a report JSON (`reports/<label>.json`, written by `run_evals.py`) and prints advisory notes; it never fails. `--write-acceptance` and the acceptance record are gone from `run_evals.py`.
- Eval 2 grew from 35 to 66 cases: the schema 1 regression cases (minus the removed acceptance case) plus 32 schema 2 cases (`v2-*`) covering every hard code, warn-only soft signals and extreme breaches. Eval 1 runs under the schema 2 default policy. The threshold values in `default-policy.json` were kept as provisional; `reports/thresholds.md` records the evidence.
- Results (`reports/full8.md`, Claude): Eval 2 passes; Eval 1 F1 0.84 with one outcome mismatch (`19-auto-overdue-count`, blocked, also blocked on the pre-change code because the fixture had no caller). The fixture now has a `tt overdue` command and the scenario names it; that run has not been repeated. `reports/glm53flash.md` (GLM 5.3 flash through OpenRouter): Eval 1 F1 0.96, no outcome mismatches, Eval 2 clean.

