---
summary: "Task list for four partitions: policy-engine (ids 1-9), policy-cli (10-14), skill-hash (20-24), evals-docs (30-36), then the initiative boundary. Each task references the brief's FR numbers. Engine first; CLI and hash in parallel after it; evals and docs last."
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
  partition_three: "## Partition: feat/skill-hash"
  partition_four: "## Partition: feat/evals-docs"
  initiative_boundary: "## Initiative Boundary"
next_section: "## Partition: feat/policy-engine"
---

# Tasks: headless-default-policy

## Partition: feat/policy-engine

- [ ] Add `kind` to `Reason`, `warnings` to `Decision`, and `runtime_dependencies`, `build_dependencies`, `build_type`, `profile` to `Facts`; existing tests still pass (FR-9) <!-- id: 1 -->
- [ ] Parse `build-time:` / `runtime:` prefixes from `decisions.md` and the `New dependencies introduced` list, treating no prefix as runtime; update `templates/decisions.md`; test each form (FR-4) <!-- id: 2 -->
- [ ] Add optional `files_read` to `load_verdict`; in `decide` emit hard `unread_document` for schema 2 when a required document from `spec_hash.required_docs` is absent or the field is missing; accept missing field under schema 1; update `emergence/spec-review.md` (FR-5) <!-- id: 3 -->
- [ ] Write `headless/default-policy.json` (schema 2, enforce, provisional per-build-type thresholds) and layer it under the project file in `load_policy`; test that a temp project with no file reports the default (FR-1) <!-- id: 4 -->
- [ ] Rework `decide` into hard reasons and soft signals with `warn` and `extreme` levels per build type; test that 8 assumptions plus a build-time dependency auto-approve with warnings and that an extreme breach escalates (FR-3) <!-- id: 5 -->
- [ ] Test each of the nine hard triggers alone escalates with its code and that a clean run auto-approves (FR-2) <!-- id: 6 -->
- [ ] Keep the schema 1 path identical and add tests that an explicit `escalate_all` policy always yields `policy_escalate_all` and that old policy and run fixtures load (FR-9, FR-1) <!-- id: 7 -->
- [ ] Persist `warnings` and `reasons` with `kind` in `run_state` and test that old run records without them still verify (FR-3, FR-9) <!-- id: 8 -->
- [ ] Test that sampling rate 1.0 flags every auto-approved run and 0.0 flags none, and that the rate is read from policy (FR-8) <!-- id: 9 -->

## Partition: feat/policy-cli

- [ ] Create `headless_policy.py` with `show` returning profile, source, mode, soft signals, sampling, accepted and reason, with `--json` (FR-6) <!-- id: 10 -->
- [ ] Implement `init --profile default|escalate_all` with refusal to overwrite without `--force` and an atomic write (FR-6) <!-- id: 11 -->
- [ ] Implement `set KEY VALUE` for `mode`, `sampling.rate` and `SIGNAL.BUILD_TYPE[.warn|.extreme]` with validation, unchanged file on error, and acceptance recomputed after the change (FR-6, FR-8) <!-- id: 12 -->
- [ ] Dispatch `policy` from `headless.py` and show `warnings` and `reasons` in `status` and `verify` output (FR-3, FR-6) <!-- id: 13 -->
- [ ] Add `tests/test_headless_policy.py` on real temp projects covering success, exit 1 cases and byte-identical files after failures (FR-6) <!-- id: 14 -->

## Partition: feat/skill-hash

- [ ] Replace `skill_hash()` with the include-list hash: all files under `emergence/`, `rubrics/`, `templates/`, gate table rows of `HEADLESS.md`, and `[Builder gate:` lines of `SKILL.md`; exclude `default-policy.json` (FR-7) <!-- id: 20 -->
- [ ] Implement schema 2 `policy_hash` over soft signals, acceptance thresholds and sampling rate with `hash_version`, keeping the old function for schema 1 (FR-7, FR-9) <!-- id: 21 -->
- [ ] Add `headless_policy.py` to `ENGINE_FILES` and document the hash definition in `HEADLESS.md` (FR-7, FR-11) <!-- id: 22 -->
- [ ] Add `tests/test_skill_hash.py` on a temp copy of the skill directory: prose edits leave the hash unchanged; rubric, template, emergence, gate row, `SKILL.md` gate line, engine file and new-file edits change it (FR-7) <!-- id: 23 -->
- [ ] Test that changing `protected_paths` or `approvers` keeps schema 2 `policy_hash` and changing a soft signal level changes it (FR-6, FR-7) <!-- id: 24 -->

## Partition: feat/evals-docs

- [ ] Add scenarios for each hard trigger and each warn-only soft signal, plus a schema 2 reference policy in `evals/headless` (FR-10, FR-2, FR-3) <!-- id: 30 -->
- [ ] Choose final per-build-type thresholds from existing eval data and update `default-policy.json` (FR-3, FR-10) <!-- id: 31 -->
- [ ] Freeze engine and skill content, run Eval 1 and Eval 2, and confirm wrong, planted and directive auto-approvals are 0 (FR-10) <!-- id: 32 -->
- [ ] Write the acceptance record into `default-policy.json` and verify `policy show --json` reports accepted in a fresh temp project (FR-1, FR-10) <!-- id: 33 -->
- [ ] Update `HEADLESS.md`, `README.md`, `src/cicadas/README.md`, `agents.md` and `CLAUDE.md` so none states the default is `escalate_all`, and document `policy show|init|set` and the hard-trigger and warning model (FR-11) <!-- id: 34 -->
- [ ] Run `validate-skill`, the full unit suite and `ruff check src/ tests/`; fix any failures (FR-11, FR-9) <!-- id: 35 -->
- [ ] Reflect: update active specs so thresholds, key names and file names match the code (FR-1) <!-- id: 36 -->

## Initiative Boundary

- [ ] Update canon and archive on the initiative branch (synthesize canon, `archive --type initiative`, `update-index`, commit) before opening the PR <!-- id: 99 -->
- [ ] Open PR: initiative/headless-default-policy -> master and await merge approval before continuing <!-- id: 100 -->
