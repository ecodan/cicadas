# Requirements: Remove the code graph / tree-sitter subsystem

Source: approved plan (`~/.claude/plans/cozy-roaming-cray.md`) plus Builder decisions. Initiative name: `remove-code-graph`. Profile: technical.

## Problem
The optional code graph (`graph*.py`, tree-sitter extractors, SQLite store, Java semantic harness) is ~6.5k lines including tests. It has never been adopted: this repo's `.cicadas/graph/usage.jsonl` holds 6 events (3 build, 2 status, 1 doctor — no queries), and no other project (`cicadas-chorus`, `oracull`, `gavel-ai`, `tictactoe`) has ever built `.cicadas/graph/`. It adds noise to SKILL.md, emergence prompts, templates and docs, plus maintenance cost (Java semantic batching, tree-sitter fallbacks, eval harness). Canon-first routing already works without it ("When the graph is absent, Cicadas falls back to canon-first routing with no workflow penalty").

## Decisions (Builder-confirmed)
- Remove the graph subsystem entirely. Keep `scan_repo.py` and adaptive canon slices (large/mega repo support) — they are independent of the graph.
- Release as **v1.1.0**.
- **Condensed spec set** (deletion-heavy), pace `all`, one partition, **initiative PR only**.
- Safety tag `pre-graph-removal` created and pushed (commit `c2cc453`).
- Delete stale branches at the end: local `remove-evals`, `initiative/remove-evals-and-cross-initiative` (local + remote), remote `experiment/graph-quality-treesitter`. Re-confirm the list before remote deletes.

## Research findings (graph is a leaf)
- Only `graph_build.py` imports `scan_repo` (graph -> scan, never the reverse). `scan_repo.py`, `synthesize.py`, `branch.py`, `init.py`, `cicadas.py` do not import graph modules.
- `area-plan.json` is produced only by `graph_build.py` and read only by `graph_observe.py`; it is unrelated to canon slices (`scan_repo._plan_candidate_slices`).
- Shared helpers `utils.classify_source_path` and `scale_exclusion_reason` are used by scan — keep.

## Delete outright
- `src/cicadas/scripts/`: `graph.py`, `graph_build.py`, `graph_doctor.py`, `graph_eval.py`, `graph_ir.py`, `graph_observe.py`, `graph_query.py`, `graph_store.py`, `graph_usage.py`, `graph_extract/` (common, java, javascript, python, rust, tree_sitter_adapter), `graph_tools/` (Java semantic extractor)
- `tests/test_graph.py`, `tests/test_graph_eval.py`, `tests/fixtures/java_calculator/`
- Tracked state: `.cicadas/graph/` (6.6 MB sqlite + 3 files); orphan unregistered `.cicadas/active/graph-quality-treesitter/` (8 files)
- `pyproject.toml` `graph-treesitter` extra; tree-sitter entries in `uv.lock` (uv cannot reach the package mirror — 401 — so hand-edit or Builder runs `uv lock`)
- Leave `.cicadas/archive/*code-graph*` as history.

## Edit — pure graph lines
- `command_registry.py`: drop `CommandSpec("graph", ...)`; keep `scan-repo`.
- `tests/test_cli.py`: drop `"graph"` assertions (help output; command loop).
- `tests/test_templates.py`: delete `test_graph_guidance_remains_conditional_across_workflows`.
- Emergence prompts: delete graph bullets (two each) in `bug-fix.md`, `clarify.md`, `tweak.md`.
- Templates: `routing-guide.md` ("Optional Graph Shortcuts"), `area-map.md`.
- `docs/cicadas-method-general.md`: graph mentions and the "Optional Graph Augmentation" section.
- Do NOT touch false positives: mermaid `graph TD/LR` (`docs/sdd-comparison.md`, `EMERGENCE.md`, `templates/approach.md`, `templates/ux.md`), "paragraph" substrings.

## Edit — mixed content (careful)
- `SKILL.md`: header mention, the routing step (keep canon-first wording), the graph section, and graph table rows; edit together with `test_templates.py` assertions.
- `utils.py`: remove `import sqlite3`, `GRAPH_*` constants, graph path/metadata/availability/status helpers; reword `classify_source_path` docstring.
- `scan_repo.py`: remove `graph_follow_on` stub from scan output (verify no test asserts it).
- `src/cicadas/README.md`, root `CLAUDE.md`, `agents.md` (verify).
- `release-notes.md`: keep historical entries; add v1.1.0 Removals entry, including: vendored installs should manually delete `scripts/graph*` and `scripts/graph_extract/` because `install.sh --update` never deletes files.

## Out of scope
- Making `install.sh --update` prune removed files (note only).
- Editing canon on the branch (master only, after merge).

## Canon (master, after merge)
Refresh canon docs if they mention graph (currently none), regenerate `repo.json` / `repo-tree.jsonl` via `cicadas scan-repo` (drops `graph_follow_on` and deleted paths).

## Verification
- Grep sweep (`graph|tree.?sitter|codegraph|area-plan|sqlite`) over `src tests docs *.md pyproject.toml` shows only the documented false positives, archive history and release-note history.
- `PYTHONPATH=src/cicadas/scripts:tests python3 -m unittest discover -s tests/` passes (system python3, not `uv run`).
- `source .venv/bin/activate && ruff check src/ tests/` clean.
- `cicadas.py --help` no longer lists `graph`; `scan-repo` still works (covered by `tests/test_scan_repo.py`).
- Smoke: `cicadas init` and `status` in a temp git repo.
- `git status` shows no `.cicadas/graph/`; repo size drops ~6.6 MB.
