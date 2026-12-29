---
summary: "Three partitions: equivalence check first (red only on the core size limit, expected), then the verbatim move and core shrink, then dependents and full verification. Each gate has its own task line; the last PR step waits for the Builder."
phase: "tasks"
when_to_load:
  - "When picking the next task, or checking which gate is still open."
  - "When checking partition progress or the PR boundary."
depends_on:
  - "prd.md"
  - "tech-design.md"
  - "approach.md"
modules:
  - "tests/test_skill_split.py"
  - "src/cicadas/SKILL.md, src/cicadas/operations/, src/cicadas/reference/"
  - "dependents listed in tech-design.md"
index:
  partition_1: "## Partition: feat/skill-split-equivalence"
  partition_2: "## Partition: feat/skill-split-move"
  partition_3: "## Partition: feat/skill-split-dependents"
  initiative_boundary: "## Initiative Boundary"
---

# Tasks: split SKILL.md

Do not start any task until the Builder approves the decisions in tech-design.md ("Decisions for the owner") and PRs A and B are merged. Record each gate with `cicadas.py record` when it runs.

## Partition: feat/skill-split-equivalence

- [ ] Generate `tests/fixtures/skill-split-rules.json` from origin/master SKILL.md: one entry per rule with origin heading, exact anchor, destination, hard_stop flag
- [ ] Write `tests/test_skill_split.py`: anchor-in-destination, hard stops in core, anchor count, pointer resolution, `[Builder gate]` two-way mapping, core size limit
- [ ] Run the new test module on today's SKILL.md: anchors and pointers green; the core size test is red by design (record it as expected)
- [ ] Run the full suite: `python3 -m unittest discover -s tests/` green except the expected red test
- [ ] Code review — separate agent, `cicadas.py review code`
- [ ] Security review — skipped: test-only change, no runtime path touched
- [ ] Open PR: `feat/skill-split-equivalence` into `initiative/skill-split`. Pause here and wait for the Builder to confirm the merge.

## Partition: feat/skill-split-move

- [ ] Commit (a): copy each section from the section map verbatim into `operations/start.md`, `feature.md`, `completion.md`, `tweak-fix.md`, `handoff.md`, `events.md`, and `reference/cli.md`; core unchanged; suite green
- [ ] Confirm commit (a) is additions only: `git diff -M --stat` shows no deletions in SKILL.md
- [ ] Commit (b): replace moved sections in SKILL.md with the core outline and the routing table; keep all ten Guardrails word for word
- [ ] Commit (c): apply the merges C3 and C4, and changes C1 and C2, only as approved (D7)
- [ ] Commit (d): remove R1, R2, R3 only as approved (D2, D3); leave R4 in reference (D4)
- [ ] Manifest test green; core size test green (12,000 characters or less)
- [ ] Reflect — the rule anchors and the destinations in tech-design.md match what was written; amend the manifest only in the same commit as the wording it changes
- [ ] Code review — separate agent, `cicadas.py review code`
- [ ] Security review — separate agent, `cicadas.py review security` (the change touches the skill read by agents)
- [ ] Open PR: `feat/skill-split-move` into `initiative/skill-split`. Pause here and wait for the Builder to confirm the merge.

## Partition: feat/skill-split-dependents

- [ ] Validator scans `operations/` and `reference/` for gate markers; `validate-skill` reports no errors on the shipped skill
- [ ] Tuner instruction list includes operations and reference; `tests/test_tuner.py` expected values updated
- [ ] Installer and Cursor: `install.sh` and `install_skill.py` produce the bundle for Cursor (D5); test checks every rule anchor is in the bundle
- [ ] Packaging test lists the new wheel entries; wheel built and inspected
- [ ] Tests that read SKILL.md updated per the table in tech-design.md; `test_templates.py` word cap replaced by the core size cap
- [ ] Docs update: README, CLAUDE.md, `src/cicadas/README.md`, user manual, method doc, `implementation.md` pointer, `HEADLESS.md` line 66, release-notes entry with the reinstall note
- [ ] Run the per-path token report script and paste its output into tech-design.md, replacing the estimates with measured counts where they differ by more than 15%
- [ ] Full suite green on the final tree: `python3 -m unittest discover -s tests/`; lint: `source .venv/bin/activate && ruff check src/ tests/`
- [ ] Manual verification — install into a scratch project for two harnesses (Claude Code symlink and Cursor bundle), open the core, and confirm the routing table points to files that exist
- [ ] Code review — separate agent, `cicadas.py review code`
- [ ] Security review — separate agent, `cicadas.py review security`
- [ ] Open PR: `feat/skill-split-dependents` into `initiative/skill-split`. Pause here and wait for the Builder to confirm the merge.

## Initiative Boundary

- [ ] Final check — compare the finished skill with prd.md and tech-design.md; list every rule anchor status; record with `record review --kind requirements --changes`
- [ ] Settle the differences from the request with the Builder (for example, any change to C1 or C2 that was not approved)
- [ ] Canon: none for this initiative beyond the usual summary; confirm with the Builder before writing
- [ ] Archive and report, then open the PR to master for the Builder to merge
- [ ] Open PR: `initiative/skill-split` into `master`. Pause here and wait for the Builder to confirm the merge.
