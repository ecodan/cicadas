---
summary: "Partition 1 builds and tests the report command; Partition 2 updates the instructions and docs. Then canon, archive and one PR."
phase: "tasks"
when_to_load:
  - "When selecting the next implementation task or reviewing completion state."
depends_on:
  - "technical-brief.md"
  - "operator-experience.md"
  - "tech-design.md"
  - "approach.md"
modules:
  - "src/cicadas/scripts"
  - "src/cicadas/SKILL.md"
  - "src/cicadas/templates"
  - "tests"
index:
  report_command: "## Partition: feat/report-command"
  report_docs: "## Partition: feat/report-docs"
  initiative_boundary: "## Initiative Boundary"
next_section: "## Partition: feat/report-command"
---

# Tasks: build-report

## Partition: feat/report-command

- [ ] Add the optional `folder` argument to `get_events` and stop it crashing on non-object lines, non-string timestamps and invalid UTF-8. Done when each has a test, an archived log is read, and existing tests pass unchanged. (FR-6) <!-- id: 1 -->
- [ ] Create `report_evidence.py` with the data classes and folder lookup. Done when tests cover active, draft, archive, both timestamp forms, a reused name, a leftover `active/` folder and an unknown name. (FR-1) <!-- id: 2 -->
- [ ] Implement `load`: kind, final branch, partitions, tasks, events, lifecycle, index, metadata, and the record list. Done when tweak and bug tasks load, and missing, invalid, wrong-shape and partly unreadable files are each listed and never raise. (FR-6, FR-10) <!-- id: 3 -->
- [ ] Add the read-only git helper: merge commits, archive commit, folder on the default branch, `origin` address without credentials. Done when tests on a real repository pass and a non-git folder returns no evidence. (FR-2, FR-6, FR-10) <!-- id: 4 -->
- [ ] Add the `GATES` table and the `task` resolver, with the leading-instruction rule and the skip marker. Done when every gate has a matching line, `test_mentioned_gates_are_not_evidence` covers every ADR-3 line, a skip after `Done when` is read, and a skip without a reason stays open. (FR-4, FR-5, FR-7) <!-- id: 5 -->
- [ ] Add the `verdict`, `canon_commit` and `final_pr` resolvers. Done when `test_reused_name_ignores_earlier_pr` passes (live build, older build and no kickoff date), and tests cover every final PR row, `BLOCK`, no readable verdict, the four review heading forms, two archives in one commit, a canon commit with only generated files, and `pending` set for an uncommitted archive but never for a live build. (FR-4, FR-5) <!-- id: 6 -->
- [ ] Implement `combine` in the ADR-4 order. Done when a table-driven test covers each rule, and `test_one_partition_run_is_not_full_coverage` shows tests open for copies of `partition-acceptance` and `skill-builder` and for an unmapped section. (FR-4) <!-- id: 7 -->
- [ ] Implement `evaluate_stages` per ADR-5. Done when `test_partly_built_later_stages_not_reached` shows Review, Canon and Final PR not reached with their tasks listed unchecked; `test_finished_tweak_shows_done` shows gates and stages done for a tweak and a bug whose PR merged after archiving; tests cover finished, draft and archived-with-gaps builds; zero tasks and zero partitions give `no record`; and merges of the same names from another initiative or an earlier build are ignored. (FR-3, FR-5) <!-- id: 8 -->
- [ ] Create `report.py` with `render` and `main`: header with the generated line and what was not known yet, needs attention, flow, gates, documents, records. Done when the page is written by default and with `--output`, and both error cases exit 1. (FR-1, FR-2, FR-8) <!-- id: 9 -->
- [ ] Register `report` in `command_registry.py`. Done when `cicadas.py --help` lists it and `cicadas.py report --help` exits 0. (FR-1) <!-- id: 10 -->
- [ ] Test the page: links resolve before and after a real `archive` and with `--output` through a symlinked folder, no script or external resource, state words present, `<script>` in a task title escaped, and an extra gate row appears. (FR-2, FR-7, FR-8) <!-- id: 11 -->
- [ ] Write the pages for every folder in `.cicadas/archive/` to a temporary folder. Done when all exit 0, all links resolve, and each done gate has been checked by eye against its quoted evidence. (FR-1, FR-5) <!-- id: 12 -->
- [ ] Manual verification: open the `multi-harness-support` page in light and dark mode with scripts disabled. Done when the maintainer confirms it is readable. (FR-8) <!-- id: 13 -->
- [ ] Run the full test suite and `ruff check src/ tests/`. Done when the suite passes and lint shows no new errors. (FR-1) <!-- id: 14 -->
- [ ] Reflect: update active specs to match the code. Done when names and rules agree. (FR-5) <!-- id: 15 -->
- [ ] Run Code Review on the branch. Done when `review.md` has no blocking finding. (FR-5) <!-- id: 16 -->

## Partition: feat/report-docs

- [ ] Add the report step to both completion sections of `SKILL.md`, after `archive` and `update-index` and before the commit, with the instruction to link to the page, keep the message short, and generate it again after the merge. Done when both sections contain it. (FR-9) <!-- id: 20 -->
- [ ] Document `skipped: reason` in the Reflect section, and add the `report` command rows, in `SKILL.md`. Done when both are present. (FR-9) <!-- id: 21 -->
- [ ] Add "give each gate its own task line, starting with the action" to `templates/tasks.md`, `tweaklet.md` and `buglet.md`. Done when a check in `tests/test_templates.py` and `validate-skill src/cicadas` pass. (FR-9) <!-- id: 22 -->
- [ ] Update documentation: `README.md`, `src/cicadas/README.md`, `CLAUDE.md` and `release-notes.md`. Done when each names the command. (FR-9) <!-- id: 23 -->
- [ ] Run the full test suite and `ruff check src/ tests/`. Done when the suite passes and lint shows no new errors. (FR-9) <!-- id: 24 -->
- [ ] Reflect: update active specs to match the docs. Done when they agree. (FR-9) <!-- id: 25 -->
- [ ] Run Code Review on the branch. Done when `review.md` has no blocking finding. (FR-9) <!-- id: 26 -->

## Initiative Boundary

- [ ] Update canon and archive on the initiative branch (synthesize canon, `archive --type initiative`, `update-index`, `report build-report`, commit) before opening the PR <!-- id: 99 -->
- [ ] Open PR: initiative/build-report → master and await merge approval before continuing <!-- id: 100 -->
