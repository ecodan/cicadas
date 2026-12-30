# Records: skill split

Evidence kept with the initiative. Commits are on `feat/skill-split-core` unless noted.

| File | What it is |
|---|---|
| `checker-final.txt` | Output of the line-by-line equivalence checker (39 self-tests, all OK) on the core state at `ec97d4d`, run before teardown. |
| `measurements.txt` | Per-path token measurement (chars / 4) and comparison with the tech-design estimates. |
| `reworded-rules.md` | Every changed, merged or removed baseline line with its full old and new text; C2 and the routing and flow text added to the core. |
| `pilot-plan.md` | Runbook for the behaviour pilot (merge gate). Not run. Needs the owner's go-ahead; $30 total cap. |

## Where the removed artifacts are

The teardown commit removes the checker, the line ledger, the baseline copy and the builders. They stay in history:

- `b452313`: the baseline copy and the verbatim move (`tests/fixtures/skill-split-origin-SKILL.md`, `tests/fixtures/skill-split-ledger.json` at the shrink state, `tests/test_skill_split.py`, `tools/skill_split/`).
- `ec97d4d`: the final ledger, the core-stage builder (`tools/skill_split/build_split.py`, `make_ledger.py`, `measure.py`) and the checker at the core state. Last commit where the builders exist.
- The teardown commit is the tip of `feat/skill-split-core` at that point; `git log -1 -- tools/skill_split` on it shows the removal.

The permanent check that replaces the line-by-line checker is `tests/test_skill_contract.py`.
