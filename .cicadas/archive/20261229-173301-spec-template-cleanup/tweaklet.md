# Tweaklet: spec-template-cleanup

## Intent
Remove two parts of the spec templates that repeat what is said elsewhere, and ask for plain writing without ever trading away a requirement. This comes from the spec-length evals. It sets no length target and no word budgets.

## Proposed Change
- **Progress checklists:** remove `## Progress` from the five templates that have it (`prd`, `ux`, `tech-design`, `technical-brief`, `operator-experience`). Drafting follows the order of the template's sections, and `next_section` in the front matter says where to resume, and is `"done"` after the last section.
- **Review check:** remove the `*.progress-complete` criterion from the five rubrics and `progress_complete` from `scripts/rubric.py`. Missing, empty or unfinished required sections are still caught by `sections_nonempty` and `no_placeholders`. Drafts that still have a Progress section stay valid.
- **Project Classification:** remove the section and its front matter key from `prd.md`, and its guidance from `emergence/clarify.md`.
- **Plain writing:** the five drafting instructions (`clarify`, `ux`, `tech-design`, `approach`, `tasks`) say to write plainly and directly, and never to drop, merge or blur a requirement, acceptance criterion or "must not" to save words.
- Tests cover each point. The synthetic eval cases are generated from the shared test document, so they are regenerated without the section; nothing else in them changes.
- Unchanged: every other section, `approach.md` and `tasks.md` as separate documents, task checkboxes.

## Tasks
- [x] Update the tests and see them fail <!-- id: 10 -->
- [x] Change the templates, rubrics, check and drafting instructions <!-- id: 11 -->
- [x] Run the full suite <!-- id: 12 -->
- [x] Run lint <!-- id: 13 -->
- [x] Run Code Review <!-- id: 14 -->
- [x] Significance Check: Does this warrant a Canon update? No: canon does not mention the removed parts. <!-- id: 15 -->
- [x] Run Security review <!-- id: 16 -->
- [x] Update release notes (release-notes.md entry for the template cleanup) <!-- id: 17 -->
- [ ] Reflect — skipped: a tweak has no partitions to pass changes on to <!-- id: 18 -->
- [ ] QA testing — skipped: no functional tests beyond the unit suite <!-- id: 19 -->
- [ ] Manual verification — skipped: no live drafting run, which costs money and is out of scope <!-- id: 20 -->
- [ ] Requirement alignment — skipped: a tweak has no requirements file; the reviews read this tweaklet and the diff
