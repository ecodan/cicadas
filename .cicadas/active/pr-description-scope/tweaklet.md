# Tweaklet: pr-description-scope

## Intent
A PR description answers "what is here, and is it good". Differences from the original request answer "what should be here", so the builder reviews and settles them before the PR is opened.

## Proposed Change
- `SKILL.md`, completion Step 4: move the `report {name} --changes` instruction ahead of opening the PR. The agent shows the builder the result in plain words. For each difference the builder accepts it, or has it fixed (then the final check runs again). The PR description does not include it.
- Headless or no builder present: nobody is asked and nothing waits. The PR is opened without the section, and the differences go in the hand-off reply and stay in `report.html`.
- `cicadas-pr-prep/SKILL.md`: remove the instruction to add the `--changes` output to the description; point to reviewing it beforehand.
- Wording only: the `--changes` help in `report.py`, `README.md` and `CLAUDE.md` no longer says it is for the PR; `HEADLESS.md` says warnings are shown by `open-pr`, not placed in the pull request.
- `tests/test_templates.py`: the two assertions check the new order and that neither skill puts the output in the description.
- Unchanged: `open-pr` still refuses silently edited specs and unmet requirements; the build report still has its "What changed" section; `pr_prep.py` findings stay.

## Tasks
- [ ] Update the two template tests and see them fail <!-- id: 10 -->
- [ ] Change the skill, PR prep and wording files <!-- id: 11 -->
- [ ] Run the full suite <!-- id: 12 -->
- [ ] Run lint <!-- id: 13 -->
- [ ] Significance Check: Does this warrant a Canon update? <!-- id: 14 -->
