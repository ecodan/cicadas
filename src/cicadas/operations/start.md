---
summary: "Start an initiative: the procedure, moved verbatim from SKILL.md."
read_when: "Read when starting an initiative (emergence and kickoff), bootstrapping a legacy repo, or rolling back with prune."
---

### Bootstrap (Legacy Migration)

Use the **Bootstrap instruction module** (`{cicadas-dir}/emergence/bootstrap.md`) to bring an existing codebase into Cicadas.

1.  **Discovery**: Scan the repository to understand product goals and architecture.
2.  **Canonization**: Synthesize a full suite of authoritative docs (PRD, UX, Tech, Modules) using templates.
3.  **Validation**: Verify the documentation correctly reflects the code.
4.  **Genesis**: Record the baseline in the index.

### Emergence (Drafting Specs)
Progressive spec authoring in `.cicadas/drafts/{initiative-name}/`, using instruction modules in `emergence/` or manual drafting. See `{cicadas-dir}/emergence/EMERGENCE.md` for the full workflow.

> **Inline instruction modules**: Each emergence file is an inline role — the orchestrator reads the file and follows it in the current context window. No separate agent process is spawned; `allowed-tools` does not need to include `Agent` for emergence. Code review and security review are the exception (`operations/review.md`).

**Standard start flow**: When the Builder says "start an initiative", the agent MUST run the standard start flow first: see `{cicadas-dir}/emergence/start-flow.md` (`{cicadas-dir}/emergence/clarify.md` embeds it); do not skip it or reorder steps. For "start a tweak" or "start a bug", follow `{cicadas-dir}/operations/tweak-fix.md`.

| Step | Artifact | Focus |
|------|----------|-------|
| 1. Clarify | `prd.md` | **What & Why**. Problem, users, success criteria. |
| 2. UX | `ux.md` | **Experience**. Interaction flow, UI states, copy. |
| 3. Tech | `tech-design.md` | **Architecture**. Components, data flow, schemas. |
| 4. Approach | `approach.md` | **Strategy & Partitioning**. Sequencing, dependencies, and logical partitions that become feature branches. |
| 5. Tasks | `tasks.md` | **Execution**. Ordered, testable checklist grouped by partition. |
| 5b. Lifecycle (PRs) | `lifecycle.json` | **Boundary transitions**. Ask "Use PRs?" and at which boundaries (specs, initiatives, features, tasks). Created via the common CLI `create-lifecycle` command; promoted at kickoff. |
| 5c. Consistency Check | _(inline)_ | **Cross-phase review**. After Builder approves `tasks.md` — check all five docs for internal contradictions before kickoff. Surfaces questions for Builder; no autonomous resolution. |

Instruction module for each step: `{cicadas-dir}/emergence/clarify.md` (1), `ux.md` (2), `tech-design.md` (3), `approach.md` (4), `tasks.md` (5). Each lives under `{cicadas-dir}/emergence/`.

**Critical**: `approach.md` MUST define logical partitions with declared module scopes. These become feature branches.

**Spec front matter contract**: Core initiative specs (`prd.md`, `ux.md`, `tech-design.md`, `approach.md`, `tasks.md`) should carry machine-readable front matter that makes compact reload possible at later workflow boundaries. The front matter is part of the spec, not a separate coordination file. Keep it short and refresh it whenever the document meaning changes. Use this contract:

```yaml
summary: "Short approved summary for cheap reload"
phase: "clarify|ux|tech|approach|tasks"
when_to_load:
  - "When this spec should be opened"
depends_on:
  - "Other specs this one assumes"
modules:
  - "Primary files or subsystems affected"
index:
  logical_key: "## Heading Title"
next_section: "Heading to continue drafting from"
```

Rules:
- `summary` must stay compact enough to be useful as a low-token reload artifact.
- `index` must point to stable semantic headings or section ids, not line numbers.
- `emergence-config.json` remains operational state only; do not move semantic spec indexes there.
- `canon/summary.md` remains the shared compact cross-doc artifact for branch start; do not create a second always-on context manifest for the same role.

Human review is required after each step. The Agent MUST NOT proceed without Builder approval. [Builder gate: no-proceed-without-approval]

### Kickoff (Initiative Start)
**Trigger**: Drafts reviewed and approved.
```
python {cicadas-dir}/scripts/cicadas.py kickoff {initiative-name} --intent "description"
```
**Effect**:
1. Promotes docs from `.cicadas/drafts/{name}/` to `.cicadas/active/{name}/`.
2. Registers the initiative in `registry.json` under `initiatives`.
3. Creates the initiative branch without switching the current workspace.
4. Pushes the initiative branch to remote: `git push -u origin initiative/{name}` (done by script).
5. Creates a linked worktree only when initiative worktrees are enabled in `.cicadas/config.json` or when kickoff is run with `--worktree`.

Commit what it wrote, including `.cicadas/.gitignore` and `.cicadas/.gitattributes`.

### Prune / Rollback
```
python {cicadas-dir}/scripts/cicadas.py prune {name} --type {branch|initiative}
```
Deletes the git branch, removes from registry, and restores specs to `drafts/`.

### Bootstrap (Agent Operation)
**Trigger**: Migrating a legacy project or initializing with existing code.
**Action**:
1.  Initialize `.cicadas/` structure.
2.  Perform comprehensive code discovery.
3.  Synthesize authoritative Canon (PRD, UX, Tech, Modules) using templates.
4.  Validate documentation against code.
5.  Set Genesis point in index.

---
