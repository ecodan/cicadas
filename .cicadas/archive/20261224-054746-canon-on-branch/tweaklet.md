# Tweaklet: canon-on-branch

## Intent
Today every initiative needs a second commit on `main` after its PR merges (canon synthesis + archive), because the rules say canon may only be written on `main`. That follow-up is pure friction. Move canon synthesis, archive and the index entry onto the initiative branch as the last step before the PR, so the single PR carries code + canon + archive and nothing is left to do after the merge except branch cleanup. Fix/tweak/skill branches already archive on-branch; this makes initiatives consistent with them.

## Proposed Change
Process/docs only, no script changes (`archive.py` has no merge guard; `lifecycle-default.json` already describes "Synthesize canon, archive, open PR, merge").

New invariant (replaces "No Canon on Branches"): canon is written only at completion, once, on the integration branch (initiative / fix / tweak / skill) immediately before the PR, after all feature work is merged and the code is final. Never on `feat/` or `task/` branches during development.

New "Complete an Initiative" order: (1) all features merged into the initiative branch -> (2) reconcile canon on the initiative branch, Builder reviews -> (3) archive + update-index + commit -> (4) open the PR to `main` (one PR) -> (5) Builder merges -> (6) branch cleanup only.

Files:
- `src/cicadas/SKILL.md`: outer-loop step 6, "Complete an Initiative" section, rule 6 "No Canon on Branches", Builder command text, synthesis table row.
- `src/cicadas/implementation.md`: sections 5 and 6.
- `CLAUDE.md`: state-dir comment, lifecycle step 5, invariant bullet.
- `docs/cicadas-method-general.md`: Key note on the initiative branch, Phase 5 (rewrite "merge first, then synthesize" rationale and the two-commit result), rule 7, autonomy table, command text, synthesis table row.
- `docs/cicadas-user-manual.md`, `README.md`, `src/cicadas/README.md`: completion wording.
- `src/cicadas/templates/synthesis-prompt.md` / `emergence/tasks.md` / `templates/tasks.md`: only where they say synthesis happens on `main` or after merge (add an "Update canon and archive" task before the PR task).
- `release-notes.md`: v1.1.1 entry; bump version in `pyproject.toml` and README.

Accepted trade-off: parallel initiatives can conflict on canon files; the conflict surfaces at PR time and is resolved by rebasing and re-synthesizing the canon (canon is replaced, not merged).

## Tasks
- [x] Implement tweak <!-- id: 10 -->
- [x] Verify functionality (grep for stale "on main after merge" wording; run tests) <!-- id: 11 --> — 359 tests pass; stale wording grep clean
- [x] Significance Check: Does this warrant a Canon update? (Yes: summary.md convention line) <!-- id: 12 --> — resolved: canon/summary.md convention line updated on this branch (new flow, dogfooded; no post-merge commit needed)

## Reflect
Implemented as drafted, with two small differences: the canon summary was updated on the tweak branch itself (so this PR needs no post-merge commit), and `tutorial.py` step-7 text and `templates/synthesis-prompt.md` inputs were also reworded.
