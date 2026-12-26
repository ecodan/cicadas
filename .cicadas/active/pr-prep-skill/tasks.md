---
summary: "Partition 1 builds and tests pr_prep.py and the companion SKILL.md. Partition 2 adds companion support to both installers, the pointers and docs, and ends with a dry run. One PR at the initiative boundary."
phase: "tasks"
when_to_load:
  - "When selecting the next implementation task or reviewing completion state."
depends_on:
  - "technical-brief.md"
  - "operator-experience.md"
  - "tech-design.md"
  - "approach.md"
modules:
  - "src/cicadas/companions/cicadas-pr-prep"
  - "src/cicadas/scripts/install_skill.py"
index:
  partition_one: "## Partition: feat/pr-prep-companion"
  partition_two: "## Partition: feat/companion-install"
  initiative_boundary: "## Initiative Boundary"
next_section: "## Partition: feat/pr-prep-companion"
---

# Tasks: PR Prep Skill

Each task includes its tests in the named test file, on real git repositories.

## Partition: feat/pr-prep-companion

- [x] Add `pr_prep.py` with argument parsing, `--json`, exit codes, and branch, base, merge-base and initiative detection for all branch types, including archived specs (FR-8) <!-- id: 1 -->
- [x] Add the hygiene findings to `check`: every row of the design's findings table, with the working tree unchanged (FR-2) <!-- id: 2 -->
- [x] Add the Cicadas findings to `check`: tasks in scope, criteria ids, review verdict and history-based staleness; test the verdict pattern against `review.parse_verdict` (FR-5) <!-- id: 3 -->
- [x] Add the `.pr-prep/` evidence store: self-ignoring folder, commit and dirty marks, atomic write (FR-3, FR-6) <!-- id: 4 -->
- [x] Add `gate`: run, full log, timeout, `--not-run`, and the temporary base worktree with `--setup` and attribution (FR-3) <!-- id: 5 -->
- [x] Add `coverage` for LCOV and Cobertura, with path matching, files not measured and stale reports (FR-4) <!-- id: 6 -->
- [x] Add `record` with complete validation before writing (FR-5, FR-6) <!-- id: 7 -->
- [x] Add `verdict`: repeat `check`, apply the verdict table, write `evidence.md`, print the `open-pr` command (FR-6) <!-- id: 8 -->
- [x] Add `page` with escaping, no external references and the three refusals (FR-7) <!-- id: 9 -->
- [x] Write the companion `SKILL.md` under 150 lines per the design; test that it passes `validate-skill`, requires approval and a backup branch before a rewrite, and gives the repository's PR template precedence (FR-2, FR-3, FR-6) <!-- id: 10 -->
- [x] Run the full test suite and lint; fix what this partition caused <!-- id: 11 -->

## Partition: feat/companion-install

- [x] In `install_skill.py`, add `Skill`, `COMPANION_SKILLS` and `shipped_skills()`; expand each folder target into one per skill; pass source and hash per skill; add `skill` to the output (FR-1) <!-- id: 20 -->
- [x] Leave `companions/` out of main copies and the main hash; print a note when companion sources are absent (FR-1) <!-- id: 21 -->
- [x] Extend `--doctor` with `missing` and per-skill shadow checks (FR-1) <!-- id: 22 -->
- [x] Add installer tests: both skills, main-only upgrade, foreign folder, `--link`, `--dest`, `--project`, an invented second companion, uninstall from an installed copy, tuple equals folders (FR-1) <!-- id: 23 -->
- [x] In `install.sh`, link companions on install and `--update`, leaving folders and links it did not create alone, with tests (FR-1) <!-- id: 24 -->
- [x] Extend the wheel test with the companion files (FR-1) <!-- id: 25 -->
- [x] Add the pointer to `SKILL.md` before each `open-pr` step and to `implementation.md`, with a test (FR-9) <!-- id: 26 -->
- [x] Update `README.md`, `src/cicadas/README.md`, `CLAUDE.md`, `agents.md`, both files in `docs/` and `release-notes.md`, including the extra JSON rows and `missing` state (FR-1, FR-9) <!-- id: 27 -->
- [x] Run the full test suite and lint; fix what this partition caused <!-- id: 28 -->
- [x] Dry run the skill on this branch; give the Builder the verdict and description, and fix defects found in the skill (FR-6) <!-- id: 29 -->

## Initiative Boundary

- [x] Update canon and archive on the initiative branch (synthesize canon, `archive --type initiative`, `update-index`, commit) before opening the PR <!-- id: 99 -->
- [ ] Open PR: initiative/pr-prep-skill -> master and await merge approval before continuing <!-- id: 100 -->
