---
summary: "One partition, feat/remove-code-graph, covering every deletion and edit; splitting would leave a broken intermediate state. Single initiative PR to master. Canon refresh, scan-repo regeneration, archive and stale-branch cleanup happen on master after merge."
phase: "approach"
when_to_load:
  - "When starting the feature branch or reviewing partition scope, sequencing, and acceptance criteria."
depends_on:
  - "technical-brief.md"
  - "operator-experience.md"
  - "tech-design.md"
modules:
  - "src/cicadas/scripts"
  - "src/cicadas/emergence"
  - "src/cicadas/templates"
  - "src/cicadas/SKILL.md"
  - "docs"
  - "tests"
  - "pyproject.toml"
index:
  strategy: "## Strategy"
  partitions: "## Partitions (Feature Branches)"
  sequencing: "## Sequencing"
  migrations_compat: "## Migrations & Compat"
  risks: "## Risks & Mitigations"
  alternatives: "## Alternatives Considered"
next_section: "Alternatives Considered"
---

# Approach: remove-code-graph

## Strategy

Deletion-heavy and tightly coupled across code, tests and prompts (tests assert on prompt text; ruff on imports), so a single partition. PR preference: initiative PR only (`lifecycle.json`: `initiatives: true`, `features: false`). No effort estimates.

## Partitions (Feature Branches)

### Partition 1: Remove code graph → `feat/remove-code-graph`
**Modules**: `src/cicadas/scripts`, `src/cicadas/emergence`, `src/cicadas/templates`, `src/cicadas/SKILL.md`, `docs`, `tests`, `pyproject.toml`
**Scope**: Everything in `technical-brief.md` FR-1..FR-5 and `tech-design.md` Implementation Sequence steps 1-6.
**Dependencies**: None

#### Artifact Type
cli

#### How to Run
- test: `PYTHONPATH=src/cicadas/scripts:tests python3 -m unittest discover -s tests/`
- lint: `source .venv/bin/activate && ruff check src/ tests/`
- smoke: `python src/cicadas/scripts/cicadas.py --help` and `python src/cicadas/scripts/cicadas.py scan-repo`

#### Acceptance Criteria
- [x] `ls src/cicadas/scripts | grep '^graph'` prints nothing
- [x] `git ls-files .cicadas/graph .cicadas/active/graph-quality-treesitter tests/test_graph.py tests/test_graph_eval.py tests/fixtures/java_calculator` prints nothing
- [x] `python src/cicadas/scripts/cicadas.py --help` exits 0 and its output does not contain `graph`
- [x] `python src/cicadas/scripts/cicadas.py graph build` exits non-zero with an unknown-command error
- [x] `python src/cicadas/scripts/cicadas.py scan-repo` exits 0
- [ ] `ruff check src/ tests/` exits 0 <!-- NEEDS MANUAL REVIEW: ~80 pre-existing ruff errors on master; this change adds none (removed the now-unused os import) -->
- [x] Full unittest discover run exits 0
- [x] `grep -rniE "tree.?sitter|codegraph|area-plan" src tests docs pyproject.toml uv.lock CLAUDE.md agents.md README.md` prints nothing (archive and historical release-note entries excluded)
- [x] `grep -rniw graph` over `src tests docs *.md` prints only mermaid `graph TD/LR` lines and release-note history
- [x] `release-notes.md` has a v1.1.0 entry that mentions the graph removal and manual deletion of `scripts/graph*` and `scripts/graph_extract/`
- [x] `cicadas init` and `cicadas status` succeed in a fresh temp git repo <!-- NEEDS MANUAL REVIEW: also requires judging that docs read naturally after section removal -->

#### Implementation Steps
1. `git rm` graph scripts, extractors, Java tool, graph tests and fixtures; `git rm -r` tracked `.cicadas/graph/` and orphan `.cicadas/active/graph-quality-treesitter/`.
2. Trim `utils.py`, `command_registry.py`, `scan_repo.py`; remove the `graph-treesitter` extra and update `uv.lock`.
3. Update `test_cli.py` and `test_templates.py`.
4. Edit SKILL.md, emergence prompts, templates, docs, README, CLAUDE.md, agents.md.
5. Add v1.1.0 release note and bump version where declared.
6. Run verification; Reflect (refresh active specs to match code); open initiative PR.

## Sequencing

Single partition; no parallelism.

```yaml partitions
- name: feat/remove-code-graph
  modules: [src/cicadas/scripts, src/cicadas/emergence, src/cicadas/templates, src/cicadas/SKILL.md, docs, tests, pyproject.toml]
  depends_on: []
```

Post-merge, on master (not on a branch): refresh canon (`summary.md`, `tech-overview.md`, `product-overview.md` if they mention graph), run `scan-repo` to regenerate `repo.json`/`repo-tree.jsonl`, archive the initiative, push, then delete stale branches — local `remove-evals`, `initiative/remove-evals-and-cross-initiative` (local + remote), remote `experiment/graph-quality-treesitter`. Re-confirm the branch list with the Builder before remote deletes.

## Migrations & Compat

No data migration. Breaking removal of `cicadas graph`; release notes tell vendored-install users to delete `scripts/graph*` and `scripts/graph_extract/` manually since `install.sh --update` never deletes files. Old code recoverable via tag `pre-graph-removal`.

## Risks & Mitigations

| Risk | Mitigation |
|------|------------|
| Missed reference breaks a test or import | Grep sweep + ruff + full test run before PR |
| Shared helper deleted by mistake | Keep `classify_source_path`, `scale_exclusion_reason`; `test_scan_repo.py` must stay green unchanged |
| `uv.lock` drift (mirror 401) | Hand-edit the tree-sitter entries or Builder runs `uv lock` |
| Dirty working tree (`README.md` modified; untracked `cleanup_worktree.py`; unrelated `headless-cicadas` draft) | Do not stage unrelated files; confirm with Builder before commits |

## Alternatives Considered

- **Deprecate first, remove next release:** adds code and a release for no users.
- **Keep the graph behind the extra:** keeps ~6.5k lines of maintenance for an unused feature.
- **Remove scan/slices too:** they are independent, used by large/mega repos, and out of scope.
- **Multiple partitions (code / prompts+docs / release):** leaves tests failing between merges; rejected.
