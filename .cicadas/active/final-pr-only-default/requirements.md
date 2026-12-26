# Default to one final PR, not a PR per partition

Source: punchlist item 5 (multi-harness-support, 2026-12-25).

## Problem
Feature-boundary PRs are on by default. `create_lifecycle.py` and `templates/lifecycle-default.json` set `pr_boundaries.features` to true, and the Tasks module then adds an "Open PR" task after every partition. A solo builder ends up approving their own stacked PRs, with rebases and force-pushes between them.

## Goal
By default an initiative opens one PR, when it merges to the default branch. Teams can still choose a PR per feature.

## Requirements
1. `pr_boundaries.features` defaults to false in `create_lifecycle.py` (function default, command-line default, built-in fallback, docstring and help text), in `templates/lifecycle-default.json` and in `templates/lifecycle-schema.md`.
2. `--pr-features` turns feature PRs on. `--no-pr-features` is still accepted.
3. Every documented command that means "PR at every feature" passes `--pr-features` explicitly. Today the `[F]` choice in `emergence/clarify.md` and option 3 in `emergence/approach.md` rely on the old default and would otherwise silently stop working.
4. Where the Builder is asked about PRs, "one final PR" is presented as the default. The question is still asked in interactive mode.
5. Existing `lifecycle.json` files keep their stored values and need no conversion. The specs, initiatives and tasks boundaries keep their defaults.

## Done when
`create-lifecycle NAME` writes `features: false` and no `opens_pr` on the `complete_feature` step; `create-lifecycle NAME --pr-features` writes true and sets it; tests cover both; no doc still calls feature PRs the default. The full test suite passes.

## Out of scope
Other changes to the lifecycle format or the wording of "Open PR" tasks.
