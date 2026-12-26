# Buglet: report-merged-wording

## Problem Description
After a build is merged, its report says "merged" but still asks the reader to "decide whether to merge without these" checks.

## Reproduction Steps
1. Merge a build that has checks which were not run.
2. Generate its report.
3. The to-do list asks for a merge decision that has already been made.

## Proposed Fix
After a merge, list what was merged without or with, under "Still open after the merge".

## Tasks
- [x] Reproduce bug with a test case <!-- id: 0 -->
- [x] Implement fix <!-- id: 1 -->
- [x] Run the full suite <!-- id: 2 -->
- [x] Run lint <!-- id: 3 -->
- [x] Run Code Review <!-- id: 5 -->
- [ ] Significance Check: canon update? — skipped: wording only, no behavior or design change
