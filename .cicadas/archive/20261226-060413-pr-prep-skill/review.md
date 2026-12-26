## Code Review: feat/companion-install

**Scope:** Full — Feature Branch
**Spec files read:** tasks.md, tech-design.md, approach.md, operator-experience.md, decisions.md, technical-brief.md
**Diff:** `install_skill.py`, `install.sh`, the pointers, the docs, three test files and the specs. Partition 1 (`feat/pr-prep-companion`) was reviewed separately: PASS WITH NOTES, 0 blocking, 3 advisory

---

### ✅ Verified

- Tasks 20 to 28 each have matching code and tests; task 29 (dry run) led to one fix, the wording of a commit count in `pr_prep.py`
- ADR-2: `COMPANION_SKILLS` is compared with the folders on disk; an invented second companion installs, updates, reports and uninstalls without a change to installer functions
- ADR-3: main and companion are one set; plain `--force` leaves a foreign companion folder alone, also when the main skill needs no force
- ADR-4: main copies and the main hash leave `companions/` out; an edit to the companion does not mark the main skill outdated
- Spec review findings F4, F5, F6 and F10 are settled in the specs and tested
- `install.sh` leaves a real folder, a foreign link and a dangling foreign link alone, on install and on `--update`
- `open_pr.py` has no reference to the skill, and each PR step in `SKILL.md` and `implementation.md` points to it
- Module scope matches approach.md, except for that one-line fix to partition 1's script and its test, which task 29 allows

### 🔶 Advisory

- **[Quality]** `src/cicadas/scripts/install_skill.py` (`points_at_source`) — A link that `install.sh` made to a project's `.cicadas-skill/cicadas` counts as foreign when `install-skill` runs from a global package. This was already so for the main skill and now holds for the companion too. Running it from that same copy removes both.
- **[Quality]** `install.sh` (`setup_agents`) — An absolute `--dir` gives broken relative links for `claude-code`, `antigravity` and `rovodev`. This is older than this change; companions are then not linked either, because the main link does not reach the install folder.

---

**Verdict: PASS WITH NOTES**
*Blocking findings: 0. Advisory findings: 2. Review advisories before merging. This verdict is advisory — Builder retains merge authority.*
