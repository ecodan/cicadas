---
summary: "Three partitions, each merged into initiative/skill-split only when the full suite is green: (1) the equivalence checker, run against today's SKILL.md; (2) an additive copy of the procedure into operations/ and reference/, core unchanged; (3) the core shrink together with every dependent it breaks, plus the behaviour pilot as a merge gate. No partition leaves a red test on its branch. Start only after PR A (requirement ids) and PR B (spec-template cleanup) are merged to origin/master and the branch is rebased."
phase: "approach"
when_to_load:
  - "When starting a feature branch for this initiative, or reviewing its partition scope and sequence."
  - "When deciding whether a partition can merge (it must leave the suite green)."
depends_on:
  - "prd.md"
  - "tech-design.md"
modules:
  - "tests/test_skill_split.py and tests/fixtures/ (partition 1)"
  - "src/cicadas/operations/ and src/cicadas/reference/ (partition 2)"
  - "src/cicadas/SKILL.md, validator, installer, tuner, packaging, tests, docs (partition 3)"
index:
  strategy: "## Strategy"
  partitions: "## Partitions (Feature Branches)"
  sequencing: "## Sequencing"
  risks: "## Risks & Mitigations"
  alternatives: "## Alternatives Considered"
---

# Approach: split SKILL.md

## Strategy

Measure before moving. The equivalence checker is written first and must pass against today's `SKILL.md`, so a green run shows the checker is sound before any text changes. The procedure is then copied, not moved, so nothing is lost while the old file still stands. The core shrink is the only step that changes what agents see, and it lands in one merge together with every test, validator, installer and doc that depends on the old layout.

The rule for every partition: when its branch is merged into `initiative/skill-split`, the full suite passes. No partition adds a test that is red on purpose.

## Partitions (Feature Branches)

Partitions run in order. Each one is a `feat/` branch under `initiative/skill-split`, with its module scope declared at `branch`.

### Partition 1: `feat/skill-split-equivalence`
- **Modules**: `tests/test_skill_split.py`, `tests/fixtures/skill-split-origin-SKILL.md` (byte copy of origin/master SKILL.md), `tests/fixtures/skill-split-ledger.json`.
- **Outcome**: the line ledger covers every non-blank baseline line, with each `keep` pointing at SKILL.md itself because nothing has moved yet. The pointer and gate checks run and pass on today's tree. Coverage test: an extra, missing or mismatched ledger line fails.
- **Green**: yes. Nothing shipped changes. No size test in this partition (the size limit is introduced in partition 3, when the core is actually small).
- **Acceptance**: `python3 -m unittest discover -s tests/` green; the checker fails on a deliberately broken copy of the fixture (a self-test that proves the coverage rule bites).

### Partition 2: `feat/skill-split-copy`
- **Modules**: `src/cicadas/operations/*.md` (new), `src/cicadas/reference/cli.md` (new), the ledger `dest` fields for copied lines.
- **Outcome**: each section of origin/master SKILL.md is copied verbatim into its destination file (the six operations files and `reference/cli.md`), with front matter and a `read_when` line added to each new file. `SKILL.md` is unchanged, so every existing test and the validator still see exactly what they saw before.
- **Green**: yes. The copies carry gate markers, but the validator reads only `SKILL.md` and `emergence/`, so it neither sees nor needs them yet. The wheel test still finds every entry it requires (adding files does not break it).
- **Acceptance**: `git diff -M --stat` on the branch shows additions only; the ledger's `keep` check passes against the copies (at least once; duplicates are allowed in this partition).

### Partition 3: `feat/skill-split-core`
- **Modules**: `src/cicadas/SKILL.md`, `scripts/validate_skill.py`, `tools/tuner/collect.py`, `scripts/install_skill.py`, `install.sh`, `headless/HEADLESS.md`, `implementation.md`, README, CLAUDE.md, the user manual and method doc, `release-notes.md`, and the tests listed in the tech design.
- **Outcome**: the core is shrunk to the outline (at most 12,000 characters), the merges and changes C1 to C4 are applied only as the owner approves them, and every dependent reads the new layout. The ledger switches to `strict` (each `keep` line in exactly one shipped file). The size test is added with the shrink.
- **Commits inside the partition**, each green on its own: (a) the dependents first, against the still-full core, so tests pass before the shrink; (b) the core shrink with the size test; (c) approved changes and merges; (d) approved removals R1, R2, R3, R5 (R4 stays in reference).
  - **As built**: the verbatim move with its dependents and the shrink landed as one commit, `b452313`; the approved changes, merges and removals landed as `ec97d4d`. Same content, fewer commits. The builders and ledger are in `ec97d4d` and the baseline copy in `b452313`.
- **Teardown (last commit of the partition)**: remove `tests/test_skill_split.py`, `tests/fixtures/skill-split-ledger.json`, `tests/fixtures/skill-split-origin-SKILL.md` and `tools/skill_split/`. Add `tests/test_skill_contract.py` (about 100 lines, permanent). The final checker output, the measurements, the reworded-rules list and the pilot plan are kept in `.cicadas/active/skill-split/records/`.
- **Behaviour pilot gate**: before this partition merges into the initiative branch, the pilot in tech-design layer 5 runs and must meet pass criteria P1 to P4. Owner decides whether to run it. Not run by this design.
- **Independent meaning review**: a reviewer who did not do the move reads every `change`, `merge` and `remove` entry and writes `review-meaning.md`. Any `weaker` blocks.
- **Acceptance**: full suite green; wheel contains `operations/` and `reference/`; `validate-skill` reports no errors on the shipped skill; the Cursor bundle contains every rule anchor (if D5 is approved); pilot gate met; meaning review has no `weaker`.

## Sequencing

1. Done: PR #42 and PR #43 are merged to origin/master (fc3dbcb, 10fa04d).
2. Rebase `initiative/skill-split` on origin/master. Run the full suite on the tree. This is the baseline for partition 1.
3. Partition 1, then partition 2, then partition 3. Each merges into the initiative branch only when green. Partitions are sequential because each one's fixture or copy is the input of the next.
4. Pilot gate (owner's decision), then the independent meaning review, both before partition 3 merges.
5. Final check, archive, report, then the PR to master.

## Risks & Mitigations

- **An agent does not open the operations file it needs.** The core carries every hard stop and the routing table. The pilot gate (S1 to S5, criteria P1 to P4) must pass before partition 3 merges, so this risk is measured before the change ships rather than after.
- **A rule is reworded in the move.** Partition 2 is a verbatim copy. Partition 3 edits are ledger entries, each reviewed by a reviewer who did not do the move.
- **Overlap with PR B (now merged) in `tests/test_templates.py` and `release-notes.md`.** Resolved by rebasing onto origin/master (10fa04d).
- **The Cursor bundle is missing from the installer.** Partition 3's install test checks it.

## Alternatives Considered

- **Trim in place (option A).** Keeps about 9,000 tokens always loaded and still loses the end of the file in a cut. Rejected because the reliability gain depends on the core being short.
- **A `cicadas next` command that prints the step (option C).** Puts a new state machine in front of the flow, which the Builder has put on hold. It can follow later, using these operations files as its content, if an eval shows agents losing their place.
- **Wait for the Long Sessions fresh-context work.** Rejected: that work is parked, and the split is useful without it.
