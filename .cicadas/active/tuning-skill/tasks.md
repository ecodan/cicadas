---
summary: "Build the tuner test first on feat/tuner, check it, then complete the initiative and open a PR for the maintainer."
phase: "tasks"
when_to_load:
  - "When picking the next task."
depends_on:
  - "technical-brief.md"
  - "tech-design.md"
  - "approach.md"
modules:
  - "tools/tuner"
index:
  partition_one: "## Partition: feat/tuner"
  initiative_boundary: "## Initiative Boundary"
next_section: "## Partition: feat/tuner"
---

# Tasks: tuning-skill

## Partition: feat/tuner

- [x] Write failing tests, then `collect.py` and its command, writing nothing in the project (FR-1, FR-2, FR-3) <!-- id: 1 -->
- [x] Write failing tests, then `inbox.py`, `check-query` and `submit` with every refusal (FR-4, FR-6) <!-- id: 2 -->
- [x] Write failing tests, then `trial.py`: confirm count, read-set refusal, judge, spread and verdict (FR-5) <!-- id: 3 -->
- [x] Write `TUNER.md` (questions, review-only default, asking before a trial, report format), the `.gitignore` rule and docs (FR-1, FR-4, FR-5, FR-6) <!-- id: 4 -->
- [x] Run the full suite <!-- id: 5 -->
- [x] Run lint <!-- id: 6 -->
- [x] Run a level 1 review of this repository as manual verification <!-- id: 7 -->
- [x] Run Code Review <!-- id: 8 -->

## Initiative Boundary

- [x] Run the final check against the original request <!-- id: 98 -->
- [x] Update canon and archive on the initiative branch (synthesize canon, `archive --type initiative`, `update-index`, commit) before opening the PR <!-- id: 99 -->
- [ ] Open PR: initiative/tuning-skill -> master and await merge approval before continuing <!-- id: 100 -->
