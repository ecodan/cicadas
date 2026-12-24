---
summary: "One partition, feat/remove-code-graph: delete graph code/tests/state, trim shared helpers, update tests, prompts and docs, add the v1.1.0 release note, verify, Reflect, then open the initiative PR. Post-merge canon refresh and branch cleanup happen on master."
phase: "tasks"
when_to_load:
  - "When selecting the next implementation task or checking completion state."
depends_on:
  - "technical-brief.md"
  - "operator-experience.md"
  - "tech-design.md"
  - "approach.md"
modules:
  - "src/cicadas/scripts"
  - "src/cicadas/emergence"
  - "src/cicadas/templates"
  - "src/cicadas/SKILL.md"
  - "docs"
  - "tests"
  - "pyproject.toml"
index:
  partition_one: "## Partition: feat/remove-code-graph"
  initiative_boundary: "## Initiative Boundary"
next_section: "## Partition: feat/remove-code-graph"
---

# Tasks: remove-code-graph

Mode: Feature Mode (single vertical slice, sequential). Done state for each task is stated in the task.

## Partition: feat/remove-code-graph

- [x] `git rm` graph scripts (`scripts/graph*.py`, `graph_extract/`, `graph_tools/`) and graph tests/fixtures (`tests/test_graph.py`, `tests/test_graph_eval.py`, `tests/fixtures/java_calculator/`). Done: `ls src/cicadas/scripts | grep '^graph'` is empty <!-- id: 1 -->
- [x] `git rm -r .cicadas/graph/` and `.cicadas/active/graph-quality-treesitter/` (leave `.cicadas/archive/*code-graph*`). Done: `git ls-files` for both paths is empty <!-- id: 2 -->
- [x] `utils.py`: remove `import sqlite3`, `GRAPH_*` constants, graph path/metadata/availability/status helpers; reword `classify_source_path` docstring; keep `classify_source_path` and `scale_exclusion_reason`. Done: ruff clean, `test_scan_repo.py` green <!-- id: 3 -->
- [x] `command_registry.py`: remove the `graph` CommandSpec (keep `scan-repo`). Done: `--help` omits `graph`, `cicadas.py graph build` errors as unknown command <!-- id: 4 -->
- [x] `scan_repo.py`: remove the `graph_follow_on` stub after confirming no test/consumer asserts it. Done: `scan-repo` runs, tests green <!-- id: 5 -->
- [x] `pyproject.toml`: remove the `graph-treesitter` extra; remove tree-sitter entries from `uv.lock` (hand-edit, or ask Builder to run `uv lock`). Done: `grep -i tree.sitter pyproject.toml uv.lock` is empty <!-- id: 6 -->
- [x] `tests/test_cli.py`: drop `graph` assertions; `tests/test_templates.py`: delete `test_graph_guidance_remains_conditional_across_workflows` and any other SKILL.md/prompt graph-string asserts. Done: suite green with no weakened non-graph assertions <!-- id: 7 -->
- [x] `SKILL.md`: remove graph mentions (header line, routing step reworded to canon-first, the graph section, graph table rows). Done: no graph references remain <!-- id: 8 -->
- [x] Emergence prompts: remove the two graph bullets each in `bug-fix.md`, `clarify.md`, `tweak.md`. Done: no graph bullets remain <!-- id: 9 -->
- [x] Templates: remove graph shortcuts from `routing-guide.md` and the graph line in `area-map.md`. Done: no graph references (mermaid excepted) <!-- id: 10 -->
- [x] Docs: remove graph sections from `docs/cicadas-method-general.md`, `src/cicadas/README.md` (incl. mixed Verification bullet), root `CLAUDE.md` (CLI examples, `.cicadas/graph/` tree entry, test guidance), `agents.md` (verify); leave mermaid `graph TD/LR` and "paragraph" matches. Done: grep sweep shows only documented exceptions <!-- id: 11 -->
- [x] `release-notes.md`: add v1.1.0 Removals entry (graph/tree-sitter removal; canon-first routing, `scan-repo` and slices unchanged; vendored installs delete `scripts/graph*` and `scripts/graph_extract/` manually; tag `pre-graph-removal`); bump version where declared. Done: entry present <!-- id: 12 -->
- [x] Verify: `ruff check src/ tests/`, full unittest run, grep sweep, `cicadas.py --help` and `scan-repo`, `cicadas init` + `status` in a temp git repo. Done: all approach.md acceptance criteria pass <!-- id: 13 -->
- [x] Reflect: update active specs to match code, refreshing front matter <!-- id: 14 -->

## Initiative Boundary

- [ ] Open PR: initiative/remove-code-graph → master and await merge approval before continuing <!-- id: PR-initiative -->
- [ ] After merge, on master: refresh canon (summary/overviews if they mention graph), run `cicadas.py scan-repo`, `archive`, push <!-- id: 15 -->
- [ ] Confirm the branch list with the Builder, then delete stale branches: local `remove-evals`, `initiative/remove-evals-and-cross-initiative` (local + remote), remote `experiment/graph-quality-treesitter` <!-- id: 16 -->
