---
summary: "Three partitions, then the final check, canon, archive and one PR."
phase: "tasks"
when_to_load:
  - "When selecting the next task or reviewing completion."
depends_on:
  - "technical-brief.md"
  - "operator-experience.md"
  - "tech-design.md"
  - "approach.md"
modules:
  - "src/cicadas/scripts"
  - "src/cicadas/SKILL.md"
  - "src/cicadas/emergence"
  - "src/cicadas/companions/cicadas-pr-prep"
  - "tests"
index:
  amend_command: "## Partition: feat/amend-command"
  final_check: "## Partition: feat/final-check"
  one_way_specs: "## Partition: feat/one-way-specs"
  initiative_boundary: "## Initiative Boundary"
next_section: "## Partition: feat/amend-command"
---

# Tasks: spec-amendments

## Partition: feat/amend-command

- [ ] Write `amendments.py` parsing and comparison with tests. Done when each FR-3 case has a passing test, including example tags in fenced and indented code. (FR-3) <!-- id: 1 -->
- [ ] Add the history checks: saved copies and append-only entries. Done when real-git tests cover an edit, delete and re-add, archive-edit-unarchive, a missing folder, a reused build name, a kickoff committed on the default branch then pruned and kicked off again, and a renumbered merge. (FR-3) <!-- id: 7 -->
- [ ] Add entries and tags with tests. Done when every block type, `--new`, `--replaces` and each refusal in FR-2 has a passing test. (FR-2) <!-- id: 2 -->
- [ ] Write the `amend` command and register it. Done when `cicadas.py amend --help` exits 0 and the command round-trips through `--check`. (FR-2, FR-3) <!-- id: 3 -->
- [ ] Save `original/` at kickoff and remove it in `prune` and `abort`. Done when tests cover an initiative, a tweak, a copy failure that leaves drafts untouched, and kickoff after prune. (FR-1) <!-- id: 4 -->
- [ ] Run tests and lint for the changed files. Done when the suite passes and changed files are clean. (FR-1) <!-- id: 5 -->
- [ ] Run Code Review on the branch. Done when no blocking finding is open. (FR-2) <!-- id: 6 -->

## Partition: feat/final-check

- [ ] Add `--changes` and `--builder-model` to `record review`. Done when valid, malformed and contradictory files have tests and the old form still passes. (FR-4) <!-- id: 10 -->
- [ ] Write `report_changes.py`. Done when tests cover order, counts, each independence line, an omitted amendment, a judgment naming no real amendment, a disputed effect, which record counts, and each "not checked" state. (FR-5) <!-- id: 11 -->
- [ ] Add the section and to-do lines to the page, and `report --changes`. Done when tests cover escaping, no section for tweaks, and all archives still render. (FR-5, FR-6) <!-- id: 12 -->
- [ ] Add the refusals and warnings to `open-pr`. Done when tests cover active and archived builds, both refusals and each warning. (FR-6) <!-- id: 13 -->
- [ ] Run tests and lint for the changed files. Done when the suite passes and changed files are clean. (FR-5) <!-- id: 14 -->
- [ ] Run Code Review on the branch. Done when no blocking finding is open. (FR-5) <!-- id: 15 -->

## Partition: feat/one-way-specs

- [ ] Rewrite the Reflect rules in `SKILL.md`, `implementation.md`, `code-review.md` and the other files that mention it. Done when the scan test in `tests/test_templates.py` passes. (FR-7) <!-- id: 20 -->
- [ ] Write `emergence/final-check.md` and add it to the completion steps and `HEADLESS.md`, with committing `original/` at kickoff and putting `report --changes` in the pull request description. Done when `validate-skill` passes and a test finds each instruction. (FR-8, FR-6) <!-- id: 21 -->
- [ ] Update the canon instructions. Done when they say the code wins and the latest amendment applies. (FR-9) <!-- id: 22 -->
- [ ] Update the PR prep skill and script. Done when tests cover the unmet requirement, the self-check note and the reworded `reflect` item, and the description step includes the output of `report --changes`. (FR-6, FR-7) <!-- id: 23 -->
- [ ] Update documentation and release notes. Done when each names the new rule and command. (FR-7) <!-- id: 24 -->
- [ ] Run tests and lint for the changed files. Done when the suite passes and changed files are clean. (FR-7) <!-- id: 25 -->
- [ ] Run Code Review on the branch. Done when no blocking finding is open. (FR-7) <!-- id: 26 -->

## Initiative Boundary

- [ ] Security review of the whole change. Done when it is recorded. (FR-3) <!-- id: 90 -->
- [ ] Verify requirement alignment with the new final check. Done when it is recorded and `report --changes` shows it. (FR-4, FR-8) <!-- id: 91 -->
- [ ] QA testing: a scripted run from kickoff through amend, silent edit, check, report and `open-pr`. Done when it is recorded. (FR-1, FR-6) <!-- id: 92 -->
- [ ] Update canon and archive on the initiative branch before opening the PR. (FR-9) <!-- id: 99 -->
- [ ] Open PR: initiative/spec-amendments → master and await merge approval before continuing. (FR-6) <!-- id: 100 -->
