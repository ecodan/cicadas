---
summary: "Extend the existing headless policy engine (review_policy.py) rather than replace it: a packaged default-policy.json (schema 2, enforce mode, acceptance record) is the base layer under any project policy file; decide() splits reasons into hard triggers (always escalate) and soft warnings (escalate only past per-build-type extreme thresholds); verdicts gain files_read checked against spec_hash.required_docs; dependencies carry a build-time/runtime class; a new headless_policy.py implements `policy show|init|set`; skill_hash() is narrowed to an explicit behavior-bearing file set. Legacy (schema 1) policy files evaluate exactly as before."
phase: "tech"
when_to_load:
  - "When implementing or reviewing the policy engine, default policy file, hard/soft trigger split, files_read check, policy CLI, or skill hash scope."
  - "When checking whether changes still conform to the agreed technical approach."
depends_on:
  - "technical-brief.md"
  - "operator-experience.md"
modules:
  - "src/cicadas/scripts/review_policy.py"
  - "src/cicadas/scripts/headless_policy.py"
  - "src/cicadas/scripts/spec_hash.py"
  - "src/cicadas/headless/default-policy.json"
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

**Summary:** The current engine in `review_policy.py` already has the right shape: `load_policy()` merges a project file over `DEFAULT_POLICY`, `collect_facts()` extracts facts from the drafts, and a pure `decide()` collects reasons ordered by `REASON_ORDER`. Acceptance is checked by `acceptance_valid()` against `policy_hash`, `skill_hash` and `engine_hash`. This design keeps that shape and changes three things: (1) the base layer becomes a packaged `default-policy.json` in enforce mode with its own acceptance record; (2) `decide()` classifies each reason as a hard trigger or a soft signal, where soft signals become warnings unless they pass an extreme threshold chosen per build type; (3) hashing is narrowed so that acceptance is stable across prose edits. A new `headless_policy.py` exposes `policy show|init|set`.

### Cross-Cutting Concerns

1. **Fail closed** — an unknown, unreadable or unclassifiable input (missing `files_read`, unclassified dependency, unknown file type under a hashed directory, malformed policy) escalates or invalidates acceptance; it never auto-approves.
2. **Legacy equivalence** — a policy file with `schema_version` 1 evaluates exactly as today (R9). New behavior is selected by `schema_version` 2, which the packaged default and `policy init` write.
3. **Pure decision function** — `decide()` stays pure and fully unit-testable on real fixture folders; all I/O stays in `collect_facts()` and the CLI layer.
4. **Reasons are data** — each reason carries a `code`, `detail` and a `kind` of `hard` or `soft`, so `status`, `verify`, `escalation.md` and evals read one structure.

### Brownfield Notes

- Touches: `review_policy.py` (DEFAULT_POLICY, load_policy, policy_hash, skill_hash, acceptance_valid, load_verdict, collect_facts, decide), `spec_hash.py` (read-only reuse of `required_docs`), `headless.py` (dispatch), `command_registry.py`, `rubric.py`/decisions parsing, the spec-review instructions, templates, and `evals/headless`.
- Must not change: exit codes, the approver allowlist and `--by` handling, existing reason codes and their meaning, the `escalate_all` code path, spec-set hash computation.
- Existing patterns to follow: `HeadlessError(code, message, hint)` for failures, `--json` output through `headless_common`, stdlib-only code, type hints on all signatures.

---

## Tech Stack & Dependencies

| Category | Selection | Rationale |
|----------|-----------|-----------|
| **Language/Runtime** | Python 3.10+ stdlib only | Project constraint; matches existing scripts |
| **Framework** | None | CLI scripts dispatched by `cicadas.py` and `headless.py` |
| **Database** | None | State is JSON and Markdown files |
| **Testing** | `unittest` style, run with pytest, real temp dirs and git | Project test conventions |
| **Key Libraries** | `json`, `hashlib`, `fnmatch`, `re`, `secrets`, `argparse` | All stdlib |

**New dependencies introduced:**
- none

**Dependencies explicitly rejected:**
- `jsonschema` — would add a runtime dependency; verdict and policy validation stay hand-written like `load_verdict`.

---

## Project / Module Structure

```
src/cicadas/
├── headless/
│   ├── HEADLESS.md                  # [MODIFIED] default and trigger model documented; gate table unchanged in shape
│   └── default-policy.json          # [NEW] packaged schema 2 default, enforce mode, acceptance record
├── scripts/
│   ├── review_policy.py             # [MODIFIED] layered load, hard/soft split, files_read, narrowed hashes
│   ├── headless_policy.py           # [NEW] policy show / init / set
│   ├── headless.py                  # [MODIFIED] dispatch `policy`
│   ├── command_registry.py          # [MODIFIED] nothing new at top level; headless already forwards
│   └── run_state.py                 # [MODIFIED] persist warnings and reasons for status/verify
├── emergence/spec-review.md         # [MODIFIED] files_read in the verdict schema
└── templates/decisions.md           # [MODIFIED] build-time / runtime dependency form
evals/headless/
├── reference-policy.json            # [MODIFIED] mirrors the default profile for the fixture
├── scenarios/                       # [MODIFIED] one case per hard trigger and warn-only signal
└── reports/                         # [MODIFIED] refreshed Eval 1 and Eval 2 reports
tests/
├── test_review_policy.py            # [MODIFIED]
├── test_headless_policy.py          # [NEW]
└── test_skill_hash.py               # [NEW]
```

**Key structural decisions:**
- Policy CLI logic lives in its own module so `review_policy.py` stays the pure engine.
- The packaged default is data, not code, so `policy show` and `policy init` read the same file the engine uses.

---

## Architecture Decisions (ADRs)

### ADR-1: Layered policy with a packaged default

**Decision:** `load_policy()` builds the effective policy in layers: packaged `default-policy.json`, then the project policy file (deep-merged for dict keys, replaced for others). With no project file the packaged default is the effective policy, in `enforce` mode.

**Rationale:** The default must work with no setup (goal 1) and the existing merge-over-defaults mechanism already exists. Rejected: generating a project file during `start` (surprising writes, drift from package) and keeping the default in Python code (cannot ship an acceptance record next to it).

**Affects:** `load_policy`, `policy show`, `policy init`, evals reference policy.

### ADR-2: Hard and soft reasons, escalation only on hard or extreme

**Decision:** Each reason has a `kind`. Hard: `protected_path`, `migration`, `new_dependency` (runtime only), `suspected_directive`, `module_overlap`, `reviewer_block`, `unresolved_findings`, `missing_verdict`, `stale_verdict`, `unread_document`, plus existing safety reasons (`intake_incomplete`, `source_changed`, `previously_escalated`, `acceptance_missing_or_stale`, `policy_escalate_all`, `sampled`). Soft: `low_confidence`, `too_many_assumptions`, `too_large`, build-time dependencies. A soft signal becomes a hard reason only when it passes the extreme threshold for the run's build type; below that it is a warning.

**Rationale:** Matches R2 and R3 and the first run's evidence that assumption counts and build-time dependencies are poor risk proxies. Existing reason codes are kept so evals and docs remain valid; a breached extreme threshold reuses the legacy code with an `extreme` note in the detail. `too_large` is treated as soft because partitions and task counts say little about risk below an extreme size.

**Affects:** `decide`, `REASON_ORDER`, `Decision`, `run_state`, `escalation.md`.

### ADR-3: Per-build-type extreme thresholds in schema 2

**Decision:** Schema 2 policies hold `soft_signals` with a `warn` value and an `extreme` value for each of `confidence`, `assumptions`, `partitions`, `tasks` and `build_dependencies`, keyed by build type (`tweak`, `bug`, `initiative`). Confidence uses a floor (escalate below `extreme`); the others use a ceiling (escalate above `extreme`). Concrete numbers are chosen in Approach from the existing eval data and the first run's findings, then fixed in `default-policy.json`.

**Rationale:** A tweak with 8 assumptions is a different signal from an initiative with 8. Keeping `warn` separate from `extreme` makes warnings visible without gating. Rejected: one global threshold set (the failure mode in the first run).

**Affects:** `default-policy.json`, `decide`, `policy set`.

### ADR-4: Acceptance hash covers only safety-relevant policy fields

**Decision:** For schema 2, `policy_hash` covers `soft_signals`, `acceptance_thresholds` and the sampling rate, and excludes `protected_paths`, `approvers`, the sampling salt, `mode` and `acceptance`. Schema 1 policies keep the existing hash function. The record stores `hash_version`.

**Rationale:** Protected paths and approvers can only add escalations or restrict who approves, so changing them cannot make auto-approval less safe; including them would make the packaged acceptance unusable in any repository that sets a protected path, defeating goal 1. Loosening any threshold changes the hash and correctly reports "not accepted".

**Affects:** `policy_hash`, `acceptance_valid`, `policy set`.

### ADR-5: Narrow skill hash by explicit include list, fail closed

**Decision:** `skill_hash()` covers: every file under `emergence/`, `rubrics/` and `templates/`; the gate table rows of `headless/HEADLESS.md` (the lines of the table under `## Gate markers`); the lines of `SKILL.md` that contain a `[Builder gate:` marker; and the packaged `default-policy.json` is excluded (it holds the acceptance record, so including it would be circular). Any other file under those three directories counts; there is no per-file exclusion list inside them. Everything else in the package (README files, release notes, other prose in `HEADLESS.md` and `SKILL.md`, `implementation.md`) is excluded. `engine_hash()` keeps its explicit file list and gains `headless_policy.py`.

**Rationale:** R7 asks for a precise definition that docs edits do not trip. Whole-file inclusion for the three behavior directories fails closed for new file types. Rejected: an exclude-list across the whole tree (a new behavior-bearing file would silently be excluded) and hashing only rubrics (step instructions change agent behavior).

**Affects:** `skill_hash`, `tests/test_skill_hash.py`, documentation of the definition in `HEADLESS.md`.

### ADR-6: Reviewer coverage via files_read, unclassified dependencies as runtime

**Decision:** `load_verdict` accepts an optional `files_read` list of paths; `decide` compares basenames against `spec_hash.required_docs(build_type, profile)`. For schema 2 policies a missing field or a missing required document yields hard `unread_document`. For schema 1 policies a verdict without `files_read` is accepted as today; if the field is present it is checked. Dependencies parsed from `decisions.md` and the `New dependencies introduced` list carry a class from a `build-time:` or `runtime:` prefix; no prefix means runtime.

**Rationale:** Makes confidence trustworthy (goal 3) while preserving old verdicts under old policies. Defaulting to runtime keeps the failure mode safe.

**Affects:** `load_verdict`, `Verdict`, `collect_facts`, `Facts`, spec-review instructions, `decisions.md` template.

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
  "approvers": [],
  "acceptance_thresholds": {"eval1_f1": 0.8, "eval2_wrong_auto_approvals_max": 0.05},
  "acceptance": {"hash_version": 2, "policy_hash": "sha256:...", "skill_hash": "sha256:...", "engine_hash": "sha256:...", "run_label": "name"}
}
```

Each signal has the same shape under `tweak` and `bug` with their own numbers. The values shown are starting points, finalized in Approach from eval data.

**Key field decisions:**
- `profile` — names the profile the file was written from (`default` or `escalate_all`), reported by `policy show`.
- `warn` — the level at which a warning is recorded; `extreme` — the level at which the signal becomes a hard reason.
- `acceptance.hash_version` — selects the hash function so schema 1 records stay valid.

Run record additions: `warnings` (list of reason objects with `kind: soft`) and `reasons` (list with `kind`), written by the decide step.

### Modified Models

| Model | Change | Migration Required? |
|-------|--------|-------------------|
| Policy file | New schema 2; schema 1 still loaded unchanged | No |
| Reviewer verdict `spec-review.json` | Optional `files_read` list | No |
| `Facts` | Add `runtime_dependencies`, `build_dependencies`, `build_type`, `profile` | No |
| `Decision` | Add `warnings` list; `Reason` gains `kind` | No |
| `decisions.md` dependency lines | Optional `build-time:` / `runtime:` prefix | No |

### Schema / Migration Notes

No data migration: every change is additive and defaults preserve old behavior (schema 1 equals legacy path, missing prefix equals runtime). Old run directories keep verifying because `verify` recomputes from files and treats absent `warnings` as empty.

---

## API & Interface Design

### New Endpoints / Commands

```
cicadas headless policy show [--build-type T] [--json]
Output:  profile, source (default|project), mode, schema_version, soft_signals, protected_paths, sampling, accepted (bool), acceptance_reason
Errors:  policy_unreadable (exit 1) when the project file is malformed

cicadas headless policy init --profile NAME [--force] [--json]
Input:   NAME is default or escalate_all
Output:  path written, profile, accepted
Errors:  exit 1 when the file exists and --force is absent; exit 1 for an unknown profile

cicadas headless policy set KEY VALUE [--json]
Input:   KEY is MODE, sampling.rate, or SIGNAL.BUILD_TYPE[.warn|.extreme] (SIGNAL is confidence, assumptions, build_dependencies, partitions, tasks; default level is extreme)
Output:  key, old, new, accepted, acceptance_reason
Errors:  exit 1 for an unknown key, a value of the wrong type or range, or an unreadable file; the file is left unchanged
```

`policy set` creates the project file from the default profile if absent, writes atomically, and recomputes acceptance. The packaged acceptance record is carried into the project file only when the resulting `policy_hash` still matches it; otherwise the file carries no acceptance and `accepted` is false with the reason `policy_hash differs from the accepted one`.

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
           spec_set_hash: str, acceptance: tuple[bool, str] | None = None) -> Decision: ...
```

`decide` keeps its signature. It reads `facts.build_type` and `facts.profile` to select thresholds and required documents.

### Backward Compatibility

- Schema 1 policy files: loaded and evaluated by the legacy path, with identical reasons and exit codes.
- An explicit `escalate_all` policy always yields `policy_escalate_all` and so never auto-approves, as today.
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

**Coverage expectations:** every hard trigger and each soft signal has a direct test; hash-scope tests edit real files in a temp copy of the skill directory.
**Mocking strategy:** none for filesystem or git; real temporary directories only.

---

## Security & Performance

### Security

| Concern | Mitigation |
|---------|-----------|
| Auto-approval of a risky run | Hard triggers are unconditional; `escalate_all` stays available; evals gate wrong auto-approvals at 0 |
| Forged `files_read` | It is a guardrail, not authentication (HEADLESS.md Limits); a missing field escalates and the reviewer instructions require listing only files actually opened |
| Policy loosened silently | Any change to soft signal levels or acceptance thresholds changes `policy_hash`, so acceptance is reported false |
| Skill change that keeps stale acceptance | Include-by-directory hashing fails closed for new files; tests cover each class of file |
| Untrusted input | Content of requirements stays data; suspected directives remain a hard trigger |

### Performance

| Concern | Target | Approach |
|---------|--------|---------|
| `policy show` latency | under 1 second | Hash a few hundred small files, as today |
| `decide` | unchanged | Same single pass over facts |

### Observability

- **Logs:** `decide` records every reason and warning with `kind` to the run record; the CLI logs through the existing `LOG_FORMAT` setup.
- **Metrics:** none.
- **Traces:** none; `verify --json` is the audit surface.

---

## Implementation Sequence

1. **Foundation** *(blocking)* — `Reason.kind`, `Decision.warnings`, `Facts` additions, `files_read` and dependency-class parsing, schema 2 loader with layering, narrowed hashes.
2. **Core logic** *(depends on 1)* — hard/soft split and per-build-type thresholds in `decide`; `unread_document`; legacy path preserved.
3. **CLI layer** *(depends on 1)* — `headless_policy.py` with `show`, `init`, `set`; `status`/`verify` output of warnings and reasons.
4. **Packaged default** *(depends on 2)* — write `default-policy.json` with provisional thresholds; excluded from `skill_hash`.
5. **Testing** *(parallel with 2-3)* — unit tests per trigger, signal, CLI command and hash class; legacy equivalence tests.
6. **Evals and acceptance** *(depends on 2-4)* — add scenarios, re-run Eval 1 and Eval 2, write the acceptance record into `default-policy.json`.
7. **Docs** *(depends on 3)* — HEADLESS.md (including the hash definition), README, agents.md, CLAUDE.md, spec-review and decisions templates.

**Parallel work opportunities:** CLI module and tests can proceed alongside the decide changes once the data models in step 1 land; docs can start once command syntax is fixed.

**Known implementation risks:**
- Threshold values chosen without enough data: derive from existing eval runs first, then confirm in the re-run.
- Acceptance record is produced by an eval run that itself depends on the final hash: freeze engine and skill content before the final run, and treat any later behavior-bearing change as requiring a re-run.
