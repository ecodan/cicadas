# Tweaklet: Default to one final PR

## Intent
A new initiative opens one PR by default, when it merges to the default branch, instead of one after every partition. Teams that want a PR per feature ask for it with `--pr-features`.

## Proposed Change
**Default (code and templates)**
- `src/cicadas/scripts/create_lifecycle.py`: `features` becomes false in the `create_lifecycle()` signature, the built-in fallback data, the `--pr-features` argument default, its help text, the `--no-pr-features` help text and the module docstring. `--no-pr-features` stays accepted.
- `src/cicadas/templates/lifecycle-default.json`: `pr_boundaries.features` becomes false.
- `src/cicadas/templates/lifecycle-schema.md`: the documented `features` default becomes `false`.

**Commands that relied on the old default**
- `src/cicadas/emergence/clarify.md`: `[F]` runs `create-lifecycle {name} --pr-features` and loses its "(default)" label; `[I]` becomes the default and keeps its explicit `--no-pr-features`.
- `src/cicadas/emergence/approach.md`: option 3 runs with `--pr-features`; option 2, "Final merge only", is labeled the default and option 3 loses that label. The question is still asked.
- `src/cicadas/emergence/start-flow.md`: step 6 marks `[I]` Initiative PR only as the default.

**Tutorial**: the mock output in `src/cicadas/scripts/tutorial.py` shows a PR from the initiative branch to main, matching its own text.

The bug-fix and tweak modules already pass `--no-pr-features` and need no change. `kickoff.py` needs none either: the "Open PR" tasks come from the Tasks module, which reads `lifecycle.json`. Existing `lifecycle.json` files store their own values and are not touched.

**Tests** in `tests/test_create_lifecycle.py`: update the defaults test to expect `features` false and no `opens_pr` on `complete_feature`, and add a test that `--pr-features` on the command line sets both. A command-line test in `tests/test_cli.py` also covers running with no flag. `TestInteractiveTextUnchanged` in `tests/test_headless_skill.py` is removed: it protected the first headless initiative by failing on any wording change to the skill text.

## Tasks
- [x] Update the defaults test and add the `--pr-features` command-line test; confirm the defaults test fails <!-- id: 10 -->
- [x] Change the default in `create_lifecycle.py`, `lifecycle-default.json` and `lifecycle-schema.md` <!-- id: 11 -->
- [x] Update `clarify.md`, `approach.md` and `start-flow.md`, then search the skill and docs for any other text that treats feature PRs as the default <!-- id: 12 -->
- [x] Run the full test suite and ruff, and add a release note about the changed default <!-- id: 13 -->
- [ ] Significance Check: Does this warrant a Canon update? <!-- id: 14 -->
