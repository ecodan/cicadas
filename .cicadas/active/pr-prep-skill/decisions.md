# Decisions

- kind: assumption — The skill is named `cicadas-pr-prep`. The source gives no name; the prefix avoids clashing with a user's own skill folder.
- kind: assumption — `headless(...)` commits of this branch's own initiative are a note with a squash proposal, not a blocker. Commits that touch another initiative's `.cicadas` folder are blockers. The source lists both as foreign without ranking them.
- kind: assumption — Commits that other work also contains, when nothing else marks them foreign, are a note for the agent to judge, because a branch forked from this one looks the same in git.
- kind: assumption — A missing, stale or BLOCK code review blocks `feat/` and `initiative/` branches. On `fix/`, `tweak/` and non-Cicadas branches a missing review is a note. A missing QA result is always a note until the QA phase is defined.
- kind: assumption — `review.md` is overwritten by each partition's review, so on an initiative branch it may cover only the last one. This is reported as a note; fixing the review step is left to other work.
- kind: assumption — A gate recorded as NOT RUN with a reason gives READY WITH NOTES. If no gate at all was observed, the verdict is NOT READY.
- kind: assumption — Changed-line coverage reads LCOV and Cobertura XML, the two formats most coverage tools can write. No minimum percentage is enforced; uncovered lines are listed as a note.
- kind: assumption — "Trivial" for the reviewer page means fewer than 20 changed lines outside `.cicadas/`.
- kind: assumption — Acceptance criteria are read from the partition criteria in `approach.md`. Branches whose specs have none (`fix/`, `tweak/`) get one criterion: the stated intent is met.
- kind: assumption — Some harnesses search skills folders recursively, so a companion nested inside an installed main skill could be listed twice. This was not verified per harness; copies leave it out to be safe.
- kind: assumption — `open-pr --title` exists when this work starts, delivered by the separate `open-pr-failures` change that merges first.
- kind: scope — `install.sh` is included although the source names only `install-skill`, because its users would otherwise get the companion on disk but never see it in their agent.
- kind: scope — Main skill only, on request, is not offered. Install and uninstall always treat the main skill and its companions as one set.
- kind: other — No new dependency and no data migration. Existing installs gain the companion on the next `install-skill` run.
- kind: assumption — On git older than 2.38 the conflict check cannot run. It is then a note, so the verdict is at best READY WITH NOTES. When the base has not moved since the branch started no conflict is possible, and no check is needed.
- kind: assumption — A gate that times out blocks, because the hang may come from this branch. `--not-run` cannot replace a result that was observed on the same commit.
- kind: assumption — The age of a review counts only commits that are not in the base, plus merges changed by hand. After a history rewrite the review must be run again, because git cannot show that code was squashed into the review's commit.
