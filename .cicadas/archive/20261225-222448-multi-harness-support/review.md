## Code Review: feat/install-resolution, feat/detect-doctor, feat/docs-release (partitions 2–4)

**Scope:** Full — Feature Branches (one combined report; the file is overwritten per run, and partition 1 was reviewed earlier with PASS WITH NOTES, 0 blocking)
**Spec files read:** tasks.md, tech-design.md, approach.md, decisions.md
**Diff:** per partition against its parent: P2 3 files +325 −91; P3 2 files +556 −11; P4 7 files +102 −3

---

### ✅ Verified

- **Task completeness:** every task marked done in partitions 2–4 has a matching diff chunk (resolution, grouping, project scope, experimental skipping, native Cursor, Codex and Antigravity paths, single tree hash, help text; detect, doctor, strict, legacy removal; README table, drift test, migration note).
- **Acceptance criteria:** the full suite passes at each partition tip: P2 524, P3 558, P4 563 tests (1 skipped each). ruff format is clean. ruff check reports only the existing UP017 on `datetime.timezone.utc`.
- **Architecture:** `harness_registry.py` is the only source of agent names and paths. `resolve_targets` keeps its signature. Detect and doctor never write (tested as filesystem-unchanged). Legacy removal is limited to a stamp, a symlink to this source, or a rule file with `name: cicadas`.
- **Module scope:** the diffs touch only `install_skill.py`, `command_registry.py`, the registry and their tests (P2, P3), plus README, user manual, `sdd-comparison.md`, `src/cicadas/README.md`, `CLAUDE.md` and release notes (P4). All are within the declared partition scopes.
- **Reflect:** Cursor-experimental, the Antigravity correction and the no-`lifecycle.json` default are in `decisions.md`. `tasks.md` now reflects direct merging.
- **Security:** no shell execution; paths come from the registry and `HOME`, `XDG_CONFIG_HOME` and `CODEX_HOME`. Removal is gated on ownership checks. A dry run and the read-only modes write nothing.
- **Drift guard:** `TestDocsMatchRegistry` fails when the README table and registry disagree (mutation-checked).

### 🔶 Advisory

- **[Correctness] (fixed in 2359af0)** `src/cicadas/scripts/install_skill.py:453` — `uninstall_legacy` calls `remove_path` with no `OSError` guard, unlike the install loop. A permission error mid-run gives a traceback and no JSON after earlier removals succeeded. Catch `OSError`, report a `failed` result and exit 1.
- **[Quality] (fixed in 2359af0)** `src/cicadas/scripts/install_skill.py:521` — `--uninstall --legacy` silently ignores `--project`, `--dest`, `--link`, `--update` and `--force`. Reject them in `check_modes`.
- **[Quality]** `src/cicadas/scripts/install_skill.py:144` and `:493` — `hr.find(n)` is called twice with a `# type: ignore`. Bind it once.
- **[Quality]** `src/cicadas/scripts/install_skill.py:236` — `stage_and_replace` removes the old install before the rename, so a failed rename loses it. Existing behaviour, not introduced here.
- **[Quality]** `README.md` / release notes — the entry is under "Unreleased" with no version bump, as the update-docs rule requires. Pick the version at release time.

### 🔒 Security

- No findings.

### 🐛 Correctness

- See the first Advisory item above.

---

**Verdict: PASS WITH NOTES**
*Blocking findings: 0. Advisory findings: 5. This verdict is advisory — Builder retains merge authority.*
