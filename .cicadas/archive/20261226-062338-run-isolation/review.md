## Code Review: feat/headless-workspace

**Scope:** Full — Feature Branch
**Spec files read:** tasks.md, tech-design.md, approach.md, operator-experience.md
**Diff:** headless_workspace.py (new), six headless modules, HEADLESS.md, two eval tools, two test files

---

### ✅ Verified

- Tasks 40–48 each have code and a test; a run from a dirty branch leaves its HEAD, index, status and files identical
- Spec-review S2–S7 behaviour is tested (missing branch warns, dirty worktree never skipped, lists joined, approver still needed, only `run_ready: false` is redone, `no_base` fix run as printed)
- The original draft folder is only read; a worktree without `run_ready` is never written to
- `--json` prints one object, checked by subprocess with a relative script path
- No shell strings; git is called with argument lists
- `tests/test_kickoff.py` and `tests/test_branch.py` pass unedited

### 🔶 Advisory

- **[Arch Violation]** `src/cicadas/scripts/headless_common.py` — `caller_root` and `resolve_source` live here, not in `headless_workspace.py`, to avoid an import cycle (recorded in tech-design.md).
- **[Quality]** `src/cicadas/scripts/headless_workspace.py` `_needs_adoption` — an abandoned older run left in a checkout stays adoptable by a writing command, even after its workspace has been cleaned up.
- **[Test Coverage]** `evals/headless/tools/run_scenario.py` — the `commit=false` change is not exercised; the tool needs a model run.

---

**Verdict: PASS WITH NOTES**
*Blocking findings: 0. Advisory findings: 3. Review advisories before merging. This verdict is advisory — Builder retains merge authority.*
