---
summary: "Operator-facing changes for the headless default policy: new `cicadas headless policy show|init|set` commands (all with --json, no acceptance output), warnings and escalation reasons in `status`/`verify`, a `files_read` field in reviewer verdicts, a build-time/runtime classification in decisions.md, and updated docs. A fresh project auto-approves clean runs with no setup; a sampled run escalates for human review; explicit escalate_all is unchanged."
phase: "ux"
when_to_load:
  - "When implementing or reviewing the headless policy CLI, status/verify output, decisions.md format, or reviewer verdict format."
  - "When implementation questions depend on operator-facing behavior of the default policy."
depends_on:
  - "technical-brief.md"
modules:
  - "src/cicadas/scripts/cicadas.py headless policy"
  - "src/cicadas/headless/HEADLESS.md"
index:
  operator_goals: "## Operator Goals and Constraints"
  surfaces: "## Affected Surfaces"
  flows: "## Operator Flows"
  states: "## States and Feedback"
  copy: "## Copy and Message Guidelines"
  accessibility: "## Accessibility and Readability"
next_section: "Accessibility and Readability"
---

# Operator Experience: headless-default-policy

## Progress

- [x] Operator Goals and Constraints
- [x] Affected Surfaces
- [x] Operator Flows
- [x] States and Feedback
- [x] Copy and Message Guidelines
- [x] Accessibility and Readability

## Operator Goals and Constraints

**Primary goal:** An operator or orchestrator can install Cicadas, run headless, and see clean runs auto-approved with no setup; and can always see which policy is in effect, why a run escalated, and which warnings were raised.

**Constraints:**
- Existing commands, flags, exit codes (0, 1, 3, 10, 20) and JSON keys keep their meaning; new JSON keys are additive.
- An explicit `escalate_all` policy file behaves exactly as before.
- Warnings never change an exit code; only hard triggers, extreme-threshold breaches and sampling escalate (exit 10).
- There is no acceptance concept at runtime: no command reports, requires or warns about acceptance or hashes of policy, skill or engine.
- All new commands support `--json` and are stdlib-only.

## Affected Surfaces

| Surface | Change | Compatibility Notes |
|---------|--------|---------------------|
| `headless policy show [--build-type T] [--json]` | New. Input: none (optional `--build-type` limits thresholds to one build type). Output: effective profile, source (default or project file), mode, per-build-type thresholds, `protected_paths`, sample rate. When `protected_paths` is empty the text output says: "No protected paths are set; set protected_paths for sensitive areas." Failure: exit 1 if the policy file is invalid. | Read-only |
| `headless policy init --profile NAME [--force] [--json]` | New. Input: a profile name (`default`, `escalate_all`). Output: path written and profile. Failure: exit 1 if the file exists without `--force` or the profile is unknown. | Never overwrites silently |
| `headless policy set KEY VALUE [--json]` | New. Input: a threshold, mode or sample-rate key and value. Output: old and new value. Failure: exit 1 for an unknown key or invalid value, leaving the file unchanged. | Writes the project policy file, creating it from the default profile if absent; the user owns the result |
| `headless acceptance-hashes` | Removed. | Maintainer-side tooling only, if needed |
| `headless status` / `verify` (`--json`) | Add `warnings` list and `reasons` list (each with `code`, `detail`, `kind`) naming each hard trigger or breached threshold | Additive keys |
| `headless decide` | Applies the default policy when no file exists; checks `files_read`; names the missing document on escalation; no acceptance check or hash comparison | Exit codes unchanged |
| Reviewer verdict file `spec-review.json` | New `files_read` list of paths | Missing field escalates rather than errors |
| `decisions.md` | Dependency entries state `build-time` or `runtime` (for example `- kind: dependency — runtime: name, reason`); unclassified counts as runtime | Existing lines still parse |
| `HEADLESS.md`, README, agents.md, CLAUDE.md | Document the default, hard triggers, warnings, policy commands; state that eval results describe the shipped defaults, that editing your policy is your choice, and that the default has no protected paths | Docs only |

## Operator Flows

### Flow 1: First unattended run on a new project

1. The orchestrator installs Cicadas and runs `headless start` with no policy file.
2. The drafting and reviewer agents complete; `decide` applies the packaged default profile.
3. A run with no hard trigger that is not selected by sampling is auto-approved; `verify --json` shows outcome approved and any warnings.

**Alternate paths:** A hard trigger fires, `decide` exits 10, and `escalation.md` and `verify` name the trigger (for example `runtime dependency: foo`). If the run is selected by sampling, `decide` exits 10 with reason `sampled` ("selected for random human review"); it is not auto-approved with a flag.

### Flow 2: Inspect and tune the policy

1. The operator runs `headless policy show --json` (optionally `--build-type tweak`) and reads the profile, thresholds and `protected_paths`.
2. The operator runs `headless policy set assumptions.initiative 12`.
3. The command reports the old and new value. The change simply takes effect; the operator owns that choice.

**Alternate path:** The operator runs `policy init --profile escalate_all --force` to return to the previous behavior.

### Flow 3: Reviewer reports coverage

1. The reviewer writes `spec-review.json` including `files_read`.
2. `decide` compares it to the required documents for the build type.
3. On a gap, the run escalates with the message naming the unread document.

## States and Feedback

| State | Trigger | Operator Sees |
|-------|---------|---------------|
| **Start** | `headless start` with no policy file | `verify` reports policy source `default` and mode `enforce` |
| **Progress** | Drafting and review in progress | Existing status output plus current warnings |
| **Success** | Auto-approval (run not selected by sampling) | Outcome approved, warnings listed |
| **Warning** | A soft signal below its extreme threshold | `warnings` entry such as `assumptions: 8 (extreme at 20 for initiative)`; exit code unchanged |
| **Error** | Invalid policy file, unknown key, bad value | Message naming the key and allowed values; exit 1 |
| **Escalated** | Hard trigger, extreme threshold or sampling | Exit 10, `escalation.md` listing each reason |

## Copy and Message Guidelines

- Messages are concise, actionable and stable for scripts; JSON keys are the contract, text is for humans.
- Reasons use the pattern `<trigger>: <detail>`, for example `unread required document: tech-design.md`.
- Say "warning" for soft signals and "escalation" for hard triggers; do not mix them.

## Accessibility and Readability

- **Terminal readability:** Plain text output, no color dependence, lines short enough for 80 columns where practical.
- **Screen reader / editor readability:** Docs keep the existing heading structure; the policy docs use tables with labeled columns.
- **Machine readability:** Every new command and the changed `status`/`verify` output offer `--json` with additive, stable keys.
