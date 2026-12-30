---
summary: "Tweaks and fixes: the procedure, moved verbatim from SKILL.md."
read_when: "Read when a change is a bug fix or a tweak (the lightweight path), or when it grows into an initiative."
---

### Lightweight Paths (Bug Fixes & Tweaks)

For trivial changes, Cicadas supports a "fast path" that reduces documentation overhead and simplifies the branch hierarchy.

**Thresholds**:
- **Fix**: An isolated defect with no architectural impact.
- **Tweak**: A small enhancement (e.g., UI polish, new utility function) requiring < 100 lines of code and no new dependencies.

**The Workflow**:
1. **Emergence**: First run the standard start flow, `{cicadas-dir}/emergence/start-flow.md` (MUST). Then draft a single `buglet.md` or `tweaklet.md` in `.cicadas/drafts/{name}/`.
2. **Kickoff**: `python {cicadas-dir}/scripts/cicadas.py kickoff {name}`. Promotes the single spec to `active/`.
3. **Branch**: `python {cicadas-dir}/scripts/cicadas.py branch {fix|tweak}/{name} --initiative {name}`. Forks directly from `main` in the current workspace by default; pass `--worktree` or enable lightweight worktrees in config to opt into a linked worktree.
4. **Implement**: Work directly on the fix/tweak branch.
5. **Tick the tasks** in `active/{name}/tweaklet.md` (or `buglet.md`). Do not rewrite the rest to match the code; tell the Builder what turned out differently before opening the PR.
6. **Significance Check**: Evaluate if the change warrants a Canon update. If yes, synthesize and commit canon before proceeding.
7. **Archive** *(on the fix/tweak branch — before opening the PR)*:
   ```
   python {cicadas-dir}/scripts/cicadas.py archive {name} --type initiative
   python {cicadas-dir}/scripts/cicadas.py update-index --branch {fix|tweak}/{name} --summary "..."
   python {cicadas-dir}/scripts/cicadas.py report {name}
   git add .cicadas/ && git commit -m "chore(cicadas): archive {name}"
   ```
8. **Open PR** (first see **Before Opening a PR** in `{cicadas-dir}/operations/feature.md`): `python {cicadas-dir}/scripts/cicadas.py open-pr --base main` — the PR now contains both the implementation *and* the archive in one changeset (1-PR flow).
   Before the PR, both the code review and the security review must pass (Guardrail 5). Procedure: `{cicadas-dir}/operations/feature.md` (Code Review) and `{cicadas-dir}/emergence/code-review.md`.
   Reply with the PR link, the path to `report.html` and any open items, in a few lines, instead of a long summary. A failed `report` never blocks completion.
9. **Builder merges the PR**. Then generate the page again to see the final state: `python {cicadas-dir}/scripts/cicadas.py report {name} --output {path-outside-the-repo}/report.html`.
10. **Branch cleanup**: Offer to delete the fix/tweak branch locally and on remote:
   ```
   git branch -d {fix|tweak}/{name}
   git push origin --delete {fix|tweak}/{name}
   ```

**Escalation Criteria**:
If a lightweight path discovers new complexity (e.g., "this fix requires a database migration"), the Agent MUST:
1. Halt execution.
2. Upgrade to a full initiative (`{cicadas-dir}/operations/start.md`): Draft `tech-design.md`, `approach.md`, and `tasks.md`.
3. Move the work to an `initiative/` and `feat/` branch hierarchy.
