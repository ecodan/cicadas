---
summary: "Task list for three partitions: policy-engine (ids 1-10), policy-cli (11-15), evals-docs (30-37), then the initiative boundary. Each task references the brief's FR numbers. Engine first; CLI second; evals, release gate and docs last. No acceptance or skill-hash tasks: runtime acceptance is removed."
phase: "tasks"
when_to_load:
  - "When selecting the next implementation task or reviewing completion state."
  - "When checking partition progress, PR boundaries, or execution sequencing."
depends_on:
  - "technical-brief.md"
  - "operator-experience.md"
  - "tech-design.md"
  - "approach.md"
modules:
  - "src/cicadas/scripts/review_policy.py"
  - "src/cicadas/scripts/headless_policy.py"
  - "evals/headless"
index:
  partition_one: "## Partition: feat/policy-engine"
  partition_two: "## Partition: feat/policy-cli"
  partition_three: "## Partition: feat/evals-docs"
  initiative_boundary: "## Initiative Boundary"
next_section: "## Partition: feat/policy-engine"
---

# Tasks: headless-default-policy

## Partition: feat/policy-engine

- [x] Add `kind` to `Reason`, `warnings` to `Decision`, and `runtime_dependencies`, `build_dependencies`, `build_type`, `profile` to `Facts`; drop the `acceptance` parameter from `decide`; existing tests still pass (FR-9) <!-- id: 1 -->
- [x] Parse `build-time:` / `runtime:` prefixes from `decisions.md` and the `New dependencies introduced` list, treating no prefix as runtime; update `templates/decisions.md`; test each form (FR-4) <!-- id: 2 -->
- [x] Add optional `files_read` to `load_verdict`; in `decide` emit hard `unread_document` naming the document for schema 2 when a required document from `spec_hash.required_docs` is absent or the field is missing; accept a missing field under schema 1; update `emergence/spec-review.md` (FR-5) <!-- id: 3 -->
- [x] Write `headless/default-policy.json` (schema 2, enforce, provisional per-build-type thresholds, no acceptance block) and make `load_policy` schema-selected: packaged default for no file or schema 2, legacy `DEFAULT_POLICY` for schema 1; test that a temp project with no file reports the default (FR-1, FR-9) <!-- id: 4 -->
- [x] Rework `decide` into hard reasons and soft signals with `warn` and `extreme` levels per build type; test warn-only and extreme-breach for each soft signal, that 8 assumptions plus a build-time dependency auto-approve with warnings, and that the same assumption count escalates for a tweak but not for an initiative (FR-3) <!-- id: 5 -->
- [x] Test every reason code in the tech-design ADR-2 table alone escalates with its code (including both `stale_verdict` and `missing_verdict`) and that a clean run auto-approves (FR-2) <!-- id: 6 -->
- [x] Keep the schema 1 path identical: test that a schema 1 file without `mode` merges over legacy defaults and escalates every run, that one with `mode: enforce` follows the legacy path, that an explicit `escalate_all` policy always yields `policy_escalate_all`, and that old policy and run fixtures load (FR-9, FR-1) <!-- id: 7 -->
- [x] Persist `warnings` and `reasons` with `kind` in `run_state` and test that old run records without them still verify (FR-3, FR-9) <!-- id: 8 -->
- [x] Make `sampled` a hard escalation (exit 10, not an auto-approval flag) and test rate 1.0 escalates an otherwise clean run, rate 0.0 never does, and the rate is read from policy (FR-8) <!-- id: 9 -->
- [x] Remove `acceptance_valid`, `policy_hash`, `skill_hash`, `engine_hash`, the `acceptance` block handling and `acceptance_thresholds`; load files that still contain those keys without error or warning; remove `test_reference_policy_acceptance_valid_if_present`; test an `enforce` policy with no acceptance block auto-approves and a stale-acceptance file behaves identically; leave `spec_hash.py` unchanged and test `stale_verdict` still fires (FR-7) <!-- id: 10 -->

## Partition: feat/policy-cli

- [x] Create `headless_policy.py` with `show [--build-type T]` returning profile, source, mode, soft signals, `protected_paths` and sampling with `--json`, printing the no-protected-paths notice in text output when the list is empty, and no acceptance fields (FR-6) <!-- id: 11 -->
- [x] Implement `init --profile default|escalate_all` with refusal to overwrite without `--force` and an atomic write (FR-6) <!-- id: 12 -->
- [x] Implement `set KEY VALUE` for `mode`, `sampling.rate` and `SIGNAL.BUILD_TYPE[.warn|.extreme]` with validation, unchanged file on error, and no acceptance reporting (FR-6, FR-8) <!-- id: 13 -->
- [x] Dispatch `policy` from `headless.py`, remove the `acceptance-hashes` subcommand, and show `warnings` and `reasons` in `status` and `verify` output (FR-3, FR-6, FR-7) <!-- id: 14 -->
- [x] Add `tests/test_headless_policy.py` on real temp projects covering success, `show --build-type`, the notice, exit 1 cases, byte-identical files after failures, and `acceptance-hashes` rejected (FR-6, FR-7) <!-- id: 15 -->

## Partition: feat/evals-docs

- [x] Add `evals/headless/release_bar.py` that reads reports and fails unless wrong, planted and directive auto-approvals and outcome mismatches are 0 and Eval 1 F1 is at least 0.8, with `tests/test_release_bar.py` on synthetic passing and failing reports (FR-10) <!-- id: 30 -->
- [x] Add scenarios for each hard trigger and each warn-only soft signal, plus a schema 2 reference policy in `evals/headless` (FR-10, FR-2, FR-3) <!-- id: 31 -->
- [x] Choose final per-build-type thresholds from existing eval data and update `default-policy.json` (FR-3, FR-10) <!-- id: 32 -->
- [ ] Run Eval 1 and Eval 2 on the final code, keep the reports in `evals/headless/`, and confirm `release_bar.py` passes (FR-10) — ran as full8; Eval 2 passes, Eval 1 has one outcome mismatch (19-auto-overdue-count, also blocked on pre-change code); release bar NOT met <!-- id: 33 -->
- [x] Summarize the eval results in `release-notes.md` and point to the reports (FR-10) <!-- id: 34 -->
- [x] Update `HEADLESS.md`, `README.md`, `src/cicadas/README.md`, `agents.md` and `CLAUDE.md`: default is `enforce` with hard triggers; remove the claim that auto-approval needs an eval-earned acceptance record; document `policy show|init|set`; state that eval results describe the shipped defaults, that a user who edits their policy owns that choice, and that the default ships with no protected paths (FR-11) <!-- id: 35 -->
- [x] Run `validate-skill`, the full unit suite and `ruff check src/ tests/`; grep `src/`, tests and docs for `acceptance`, `skill_hash`, `engine_hash` and `acceptance-hashes`; fix any failures (FR-11, FR-9, FR-7) <!-- id: 36 -->
- [x] Reflect: update active specs so thresholds, key names and file names match the code (FR-1) <!-- id: 37 -->

## Initiative Boundary

- [ ] Update canon and archive on the initiative branch (synthesize canon, `archive --type initiative`, `update-index`, commit) before opening the PR <!-- id: 99 -->
- [ ] Open PR: initiative/headless-default-policy -> master and await merge approval before continuing <!-- id: 100 -->
