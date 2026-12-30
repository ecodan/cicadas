---
summary: "Three partitions, each green when merged into the initiative branch: equivalence checker (partition 1), additive copy (partition 2), core shrink with dependents, pilot gate and independent meaning review (partition 3). Each gate has its own task line; each PR step waits for the Builder."
phase: "tasks"
when_to_load:
  - "When picking the next task, or checking which gate is still open."
  - "When checking partition progress or the PR boundary."
depends_on:
  - "prd.md"
  - "tech-design.md"
  - "approach.md"
modules:
  - "tests/test_skill_split.py and tests/fixtures/"
  - "src/cicadas/operations/, src/cicadas/reference/, src/cicadas/SKILL.md"
  - "dependents listed in tech-design.md"
index:
  partition_1: "## Partition: feat/skill-split-equivalence"
  partition_2: "## Partition: feat/skill-split-copy"
  partition_3: "## Partition: feat/skill-split-core"
  initiative_boundary: "## Initiative Boundary"
---

# Tasks: split SKILL.md

The owner approved the specs and the decisions on 2026-12-29 ("yes to all"). PRs #42 and #43 are merged to origin/master. Record each gate with `cicadas.py record` when it runs. Every partition must be green before its PR is opened.

## Partition: feat/skill-split-equivalence

- [ ] Commit the frozen baseline `tests/fixtures/skill-split-origin-SKILL.md` as a byte copy of origin/master `src/cicadas/SKILL.md`
- [ ] Generate `tests/fixtures/skill-split-ledger.json`: one entry for every non-blank baseline line, each `keep` pointing at SKILL.md
- [ ] Write `tests/test_skill_split.py`: ledger coverage (no gap, duplicate or extra line), `keep` text present verbatim, `change` and `remove` need approval, pointer resolution, gate two-way mapping
- [ ] Self-test: the checker fails on a fixture with one line deleted from the ledger, and on a ledger with one edited `keep` text
- [ ] Run the full suite: `python3 -m unittest discover -s tests/` green
- [ ] Code review — separate agent, `cicadas.py review code`
- [ ] Security review — skipped: test and fixture only, no runtime path touched
- [ ] Open PR: `feat/skill-split-equivalence` into `initiative/skill-split`. Pause here and wait for the Builder to confirm the merge.

## Partition: feat/skill-split-copy

- [ ] Copy each section of the baseline verbatim into `operations/start.md`, `feature.md`, `completion.md`, `tweak-fix.md`, `handoff.md`, `events.md`, and `reference/cli.md`, adding front matter with `read_when`
- [ ] Leave `SKILL.md` unchanged; confirm `git diff -M --stat` shows additions only
- [ ] Ledger `keep` check passes against the copies (at least once each)
- [ ] Run the full suite: green, including the wheel test (new files do not break it)
- [ ] Code review — separate agent, `cicadas.py review code`
- [ ] Security review — skipped: documentation copy only, no code path changed
- [ ] Open PR: `feat/skill-split-copy` into `initiative/skill-split`. Pause here and wait for the Builder to confirm the merge.

## Partition: feat/skill-split-core

Commit order inside the partition, each commit green on its own:

- [ ] Commit (a): dependents against the full core. Validator scans `operations/` and `reference/` for gate markers; tuner instruction list includes them; `tests/test_tuner.py` expected values updated; packaging test lists new wheel entries; install test checks the operations folder is copied; `implementation.md` and `HEADLESS.md` pointers updated
- [ ] Commit (b): Cursor bundle (if D5 approved): `install.sh` and `install_skill.py` build core plus operations into `.cursor/rules/cicadas.mdc`; test checks every rule anchor is in the bundle
- [ ] Commit (c): shrink `SKILL.md` to the core outline, replacing moved sections with the routing table; keep all ten Guardrails word for word; add the core size test (12,000 characters or less) and the `strict` ledger mode
- [ ] Commit (d): tests that read SKILL.md moved to their new files, per the table in tech-design.md; `test_templates.py` word cap replaced by the core size cap
- [ ] Commit (e): approved changes C1 to C4 only (D7), each as a ledger `change` entry with its `to` text
- [ ] Commit (f): approved removals R1, R2, R3, R5 only (D2, D3); R4 stays in reference (D4)
- [ ] Docs update: README, CLAUDE.md, `src/cicadas/README.md`, user manual, method doc, release-notes entry with the reinstall note
- [ ] Independent meaning review — a reviewer who did not do the move reads every `change`, `merge` and `remove` entry and writes `review-meaning.md`; any `weaker` blocks; record with `cicadas.py record review --kind requirements --by separate --findings review-meaning.md`
- [ ] Behaviour pilot gate — approved as a gate, capped at $30 TOTAL including controls. Run by a different worker, not this one. See tech-design.md layer 5.
- [ ] Run the per-path token report and paste its output into tech-design.md where estimates differ by more than 15%
- [ ] Full suite green on the final tree: `python3 -m unittest discover -s tests/`; lint: `source .venv/bin/activate && ruff check src/ tests/`
- [ ] Manual verification — install into a scratch project for two harnesses (Claude Code symlink and Cursor bundle); confirm the routing table points to files that exist
- [ ] Code review — separate agent, `cicadas.py review code`
- [ ] Security review — separate agent, `cicadas.py review security`
- [ ] Teardown (last commit of feat/skill-split-core): checker, ledger, baseline copy and `tools/skill_split/` removed from the tree; `tests/test_skill_contract.py` added; records saved in `records/`
- [ ] Open PR: `feat/skill-split-core` into `initiative/skill-split`. Pause here and wait for the Builder to confirm the merge.

## Initiative Boundary

- [ ] Final check — compare the finished skill with prd.md and tech-design.md; list every ledger entry's status; record with `record review --kind requirements --changes`
- [ ] Settle the differences from the request with the Builder (for example, any change C1 to C4 that was not approved)
- [ ] Canon: none for this initiative beyond the usual summary; confirm with the Builder before writing
- [ ] Archive and report, then open the PR to master for the Builder to merge
- [ ] Open PR: `initiative/skill-split` into `master`. Pause here and wait for the Builder to confirm the merge.
