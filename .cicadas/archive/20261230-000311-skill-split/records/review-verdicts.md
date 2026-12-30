# Reviews of partition 3 (feat/skill-split-core)

Scope given to both reviewers: block only for a lost or weakened rule, a broken install, validation or packaging, or a real security problem in shipped code. Everything else is a note. Reviewed range: `a5bcb4b..` up to the teardown commit (the tip of `feat/skill-split-core` when this file was written; this file is the only change after the review). Each reviewer was a separate agent with no conversation context.

## Code review: PASS WITH NOTES (no blocks)

Checked: all ten guardrails are byte-identical to the original (`3c21348`); every original line is verbatim in a shipped file or listed in `reworded-rules.md`; each section body sits with its heading; every `{cicadas-dir}` pointer resolves; the routing table names all six operations files and `reference/cli.md`; the wheel and `install.sh` copy the whole tree; the Cursor bundle has the core and every part. Single modules run: `test_skill_contract`, `test_install_script`, `test_templates` (32 OK), `test_install_skill` (106 OK). `validate-skill src/cicadas` OK.

Notes (not fixed; each needs an owner decision or is a follow-up):
1. `{cicadas-dir}` is used in the core but no longer defined there (its definition was in the removed R1 block). A one-line definition in the core would fix it. This is an addition to approved text, so it is left to the owner.
2. C2 (`operations/tweak-fix.md`): the new line sits between step 8 and its continuation paragraph, so it renders as part of step 8. Intended, but worth a look.
3. `reworded-rules.md` names `tools/skill_split/build_split.py`, which is removed in the teardown commit. The builders are in `ec97d4d` (see `records/README.md`).
4. Each new operations and reference file carries `summary` and `read_when` front matter that the reworded list does not record. It is structural.
5. Changed test assertions: word cap replaced by the 12,000-character cap; PR steps 5 to 4 (C4 merged one step into Guardrail 7).
6. Release notes: "still works with the old rules" holds for a whole old install. A new SKILL.md without `operations/` would have dead pointers; the note could say so.
7. Not linted: `tools/tuner/collect.py`, changed line about 135 characters, under the 150 limit.

## Security review: PASS WITH NOTES (no blocks)

No security problem in the shipped code. Guardrails 3, 5, 6, 7 and 8 are unchanged. The Cursor branch quotes its paths, does not eval the glob, and guards the empty glob. `tests/test_skill_contract.py` writes only to a `mkdtemp` directory and overrides `HOME`. No secrets in shipped files.

Notes:
1. **Owner decision (C2).** The approved C2 text lets the reviews be "recorded as skipped with a reason" in `tweak-fix.md`. Guardrail 5 has no skip path. The agent can therefore skip the security review on a tweak or fix with a recorded reason. The owner approved the wording (C2), but this is the one loosening of a security-relevant gate in the split. Suggested wording: "...or been skipped with the Builder's approval, recorded with `record skip`."
2. The C2 sentence breaks the numbered list in `tweak-fix.md` (see code note 2). Moving it below step 8's block fixes the layout.
3. `install.sh`: the awk front-matter strip drops the first two `---` lines anywhere in each part, not only at the top. All seven current parts start with front matter, so the output is correct today. A future part without front matter would lose body `---` rules. Anchor the strip to line 1 when there is time.
4. Synthesis "requires Builder review" was dropped from the Agent Operations table (R3). The Autonomy table still requires Builder approval for canon commit and archive, so no gate is lost.
5. `install_skill.py` `is_cicadas_rule`: any non-Cicadas `.cursor/rules/cicadas.mdc` whose front matter says `name: cicadas` is removed on uninstall. This predates the change.

## Follow-up

None of the notes is a block. Items 1 and 2 of the security notes need the owner's decision on C2 before the partition merges.
