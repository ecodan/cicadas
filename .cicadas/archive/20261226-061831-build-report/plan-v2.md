# Plan: build report, version 2

Spec: requirements-v2.md

1. `build_record.py`: the `record` command (tests, qa, review, pr), JUnit / Cobertura / LCOV readers,
   new-code coverage from the diff, and a worktree log in the shared git directory (never dirties a checkout).
2. Worktree create and remove write to that log.
3. `report_view.py`: verdict, to-do list, description, user flow, build map and check rows from the records.
   A ticked task alone is "not recorded", never passed.
4. `report.py`: the version 3 layout, inline SVG map, no scripts.
5. Instructions (SKILL.md, UX templates), docs, release note. Tests on real folders and git repositories.

Review focus: stale result files from an earlier run; coverage paths that do not match the repo;
results from an older commit; a worktree deleted by hand; hostile text in any recorded value.
