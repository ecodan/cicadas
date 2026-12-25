# Round 1 feedback (approver: dan)

Decision on the review: revise. The reviewer's F1 is resolved by a change of direction, not by a migration. This feedback supersedes R7, and amends R1, R6, R9 and R10 of the requirements as stated below.

## 1. Remove runtime acceptance binding (replaces R7 and F1)

Quality of the shipped tooling is the maintainer's job at release time, not a check the user's runtime performs.

- Remove the runtime acceptance check: `enforce` mode no longer requires an `acceptance` block, and `decide` no longer compares `policy_hash`, `skill_hash` or `engine_hash`. No warnings about them either.
- Drop R7 (narrowing the skill hash) entirely. With no runtime comparison there is nothing to narrow and no legacy hash to keep, so F1 disappears.
- R1 becomes: ship a default policy in `enforce` mode; with no project policy file it applies. No shipped acceptance record.
- R6 `policy show|init|set` stay, minus any "acceptance status" output. `policy set` simply writes the change.
- A user who edits their own policy owns that choice. Document in HEADLESS.md that the eval results describe the shipped defaults.
- `acceptance-hashes` subcommand, `acceptance_valid()`, `acceptance_thresholds` in the policy and the `acceptance` block are removed or moved to the maintainer side (see 2). Existing policy files that still contain an `acceptance` block or `acceptance_thresholds` must load without error; those keys are ignored.

## 2. Evals become a maintainer release gate (replaces R10's acceptance refresh)

- The maintainer runs Eval 1 and Eval 2 before a release. Results are recorded in `evals/headless/` (a report per run, as today) and summarized in `release-notes.md`.
- Release bar: wrong auto-approval rate 0, planted-defect auto-approvals 0, directive auto-approvals 0, outcome mismatches 0, Eval 1 F1 at least 0.8. This resolves F5: there is one bar and it is 0, not 0.05.
- Any check that results exist lives in the repo's own tests or tooling under `evals/`, never in the shipped runtime. Replace or remove `test_reference_policy_acceptance_valid_if_present` accordingly.
- Still add eval cases for each new hard trigger and for the warn-only soft signals, and re-run the evals for this initiative.

## 3. Keep the spec-set hash

The spec-set hash that binds a reviewer verdict and an approval to the exact reviewed documents stays unchanged. It is run integrity, not tooling quality. `stale_verdict` / `missing_verdict` stay hard triggers.

## 4. Other review findings

- F2: a schema 1 project policy file keeps its previous behavior exactly: it merges over the legacy defaults (including its own `mode`, default `escalate_all`), not over the new packaged default. Test it.
- F3: state the hard-trigger list and the exact reason codes once in tech-design, with the mapping (stale and missing verdict are one trigger with two codes), and make the tests cover every code.
- F4: a run selected by sampling escalates (exit 10) for human review; it is not auto-approved with a flag. Make operator-experience, FR-8 and tasks agree.
- F6: document in `policy show` output and HEADLESS.md that the default ships with no protected paths, so users should set `protected_paths` for sensitive areas.
- F7: add tests that the same assumption count escalates for a tweak but not for an initiative, and for `policy show --build-type`.

## 5. Docs

Update HEADLESS.md, README, agents.md and CLAUDE.md: the default is `enforce` with hard triggers; remove the sentence that auto-approval needs an eval-earned acceptance record.
