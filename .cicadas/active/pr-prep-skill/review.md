## Code Review: feat/pr-prep-companion

**Scope:** Full — Feature Branch
**Spec files read:** tasks.md, tech-design.md, approach.md, operator-experience.md, decisions.md
**Diff:** 12 files changed; new code is `pr_prep.py`, the companion `SKILL.md` and `tests/test_pr_prep.py`

---

### ✅ Verified

- Tasks 1 to 11 each have matching code and tests
- Every row of the hygiene, attribution and verdict tables in tech-design.md has a test on a real repository
- ADR-5: the script imports only the standard library and starts under `python3 -I`; its verdict pattern agrees with `review.parse_verdict` in a test
- ADR-6: `git status --porcelain` is the same before and after `check`, `gate` and `verdict`
- ADR-7: tests cover archiving, a merge of the base, a hand-resolved merge, an inherited review and a changed review
- Spec review findings F1, F2, F3, F7, F8, F9, F11 and F12 are settled in the specs and tested; F8's squash limit is an instruction, since git cannot show it
- The script contains no command that commits, pushes, fetches or rewrites history
- The base worktree is removed in a `finally` block; tests check it after a base run that passed, failed or timed out, and after a failed setup
- Process groups are stopped on a timeout, and files are opened with `with`

### 🔶 Advisory

- **[Test Coverage]** `src/cicadas/companions/cicadas-pr-prep/scripts/pr_prep.py` (`review_age`) — The fallback for git older than 2.35 is not tested. It can only report more merges as changes, so an error makes a review stale, never current.
- **[Quality]** `src/cicadas/companions/cicadas-pr-prep/scripts/pr_prep.py` (`save_evidence`) — Two gates run at the same time could lose one result. `SKILL.md` says to run commands one at a time, and a lost gate leaves a missing result, not a false one.

### 🔒 Security

- **[Advisory]** `src/cicadas/companions/cicadas-pr-prep/scripts/pr_prep.py` (`run_command`) — Runs a shell command given by the agent. This is the purpose of the command and is accepted in tech-design.md; `SKILL.md` excludes deploy, publish and credentialed steps.

---

**Verdict: PASS WITH NOTES**
*Blocking findings: 0. Advisory findings: 3. Review advisories before merging. This verdict is advisory — Builder retains merge authority.*
