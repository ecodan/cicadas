---
summary: "Three partitions, in order: first the equivalence check, run against today's SKILL.md so it passes before anything moves; second the move (verbatim copy first, then the core shrink, then the listed merges and changes); third the dependents (validator, tuner, installer bundle for Cursor, packaging, tests, docs) and the full verification. Start only after PR A (requirement ids) and PR B (spec-template cleanup) are merged to origin/master and the branch is rebased."
phase: "approach"
when_to_load:
  - "When starting a feature branch for this initiative, or reviewing its partition scope and sequence."
  - "When deciding what can run in parallel (nothing in partitions 1 and 2 overlaps in files; partition 3 waits for 2)."
depends_on:
  - "prd.md"
  - "tech-design.md"
modules:
  - "tests/test_skill_split.py and tests/fixtures/ (partition 1)"
  - "src/cicadas/SKILL.md, src/cicadas/operations/, src/cicadas/reference/ (partition 2)"
  - "src/cicadas/scripts/validate_skill.py, install_skill.py, tools/tuner/collect.py, install.sh, docs, remaining tests (partition 3)"
index:
  strategy: "## Strategy"
  partitions: "## Partitions (Feature Branches)"
  sequencing: "## Sequencing"
  risks: "## Risks & Mitigations"
  alternatives: "## Alternatives Considered"
---

# Approach: split SKILL.md

## Strategy

Measure before moving. The equivalence check is written first and run against today's `SKILL.md`, so a green run means the check is sound before any text changes. Then the text moves verbatim, so every later edit shows as a small diff against a copy that is already reviewed. Dependents change last, in the same PR as the shrink, because the suite cannot pass with half of them updated.

Each partition is a `feat/` branch under `initiative/skill-split`, with its own module scope declared at `branch`. Partitions 1 and 2 touch different files and could run in parallel; partition 3 needs 2.

## Partitions (Feature Branches)

### Partition 1: `feat/skill-split-equivalence`
- **Modules**: `tests/test_skill_split.py`, `tests/fixtures/skill-split-rules.json`, a small pointer and gate check reusing `validate_skill.py` helpers.
- **Outcome**: a rule manifest generated from origin/master `SKILL.md`, checked by a test that passes today, plus the pointer, gate and size tests. The size test is set to the current file's limits, so it fails on purpose until partition 2 shrinks the core (this is the one red test that is expected; the task list says so).
- **Why first**: the manifest is the proof for everything after it. Built before the move, it cannot be bent to fit the result.

### Partition 2: `feat/skill-split-move`
- **Modules**: `src/cicadas/SKILL.md`, `src/cicadas/operations/*.md` (new), `src/cicadas/reference/cli.md` (new).
- **Outcome**: the six operations files and reference/cli.md, then a core of about 9,300 characters, with the merges C3 and C4 and the listed changes C1 and C2 (only once approved; D7).
- **Order inside the partition**, as separate commits: (a) verbatim copies of each section into its file, core unchanged, suite green; (b) shrink the core to pointers and the core outline; (c) the merges and changes; (d) remove R1, R2, R3 only if approved (D2, D3).
- **Acceptance**: the manifest test is green; the size test is green; `git diff -M` on commit (a) shows only additions.

### Partition 3: `feat/skill-split-dependents`
- **Modules**: `scripts/validate_skill.py`, `tools/tuner/collect.py`, `scripts/install_skill.py` and `install.sh` (Cursor bundle, D5), `headless/HEADLESS.md` line 66, `implementation.md` line 29, `src/cicadas/README.md`, `CLAUDE.md`, `README.md`, `docs/cicadas-user-manual.md`, `docs/cicadas-method-general.md`, `release-notes.md`, and the tests listed in the tech design.
- **Outcome**: every dependent reads the new locations; the full suite passes; a deterministic token report (a script under `tools/` or `tests/`, not shipped) prints the per-path estimates in the tech design.
- **Acceptance**: `python3 -m unittest discover -s tests/` passes; the wheel contains `operations/` and `reference/`; `cicadas validate-skill` on the shipped skill reports no errors; the install test shows operations copied for each target and the Cursor bundle containing every rule anchor.

## Sequencing

1. Owner: merge PR A (`fix/prd-fr-format`), then PR B (`tweak/spec-template-cleanup`) to origin/master.
2. Rebase `initiative/skill-split` on origin/master. Run the full suite on the tree.
3. Partition 1 (`feat/skill-split-equivalence`) and partition 2 (`feat/skill-split-move`) can start together.
4. Partition 3 after partition 2 is merged into the initiative branch.
5. Final check, canon (the skill has no canon of its own; canon is not written for this initiative beyond the usual summary), archive, report, then PR to master. The PR is opened only after the Builder approves the differences from the request.

## Risks & Mitigations

- **An agent does not open the operations file it needs.** The core carries every hard stop and the routing table; the tech design lists the residual risk and the optional eval (no run).
- **A rule is reworded in the move.** Verbatim copy first, edits second; the manifest anchors fail on any change not made in the manifest.
- **Overlap with PR B in `tests/test_templates.py` and `release-notes.md`.** Predicted textual conflicts; resolved by the rebase in step 2, not by this initiative's code.
- **The Cursor bundle is missing from the installer.** Partition 3's install test checks it.

## Alternatives Considered

- **Trim in place (option A).** Keeps about 9,000 tokens always loaded and still loses the end of the file in a cut. Rejected because the reliability gain depends on the core being short.
- **A `cicadas next` command that prints the step (option C).** Puts a new state machine in front of the flow, which the Builder has put on hold. It can follow later, using these operations files as its content, if an eval shows agents losing their place.
- **Wait for the Long Sessions fresh-context work.** Rejected: that work is parked, and the split is useful without it.
