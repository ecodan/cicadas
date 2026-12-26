---
summary: "Companion skills live in src/cicadas/companions/{name}/ and are listed in one tuple, COMPANION_SKILLS, in install_skill.py. Each installs as a stamped sibling of the main skill; main copies leave the companions folder out. The PR prep companion is a compact SKILL.md plus one self-contained stdlib script that stores evidence bound to a commit in .pr-prep/ and derives the verdict from it."
phase: "tech"
when_to_load:
  - "When implementing or reviewing the companion mechanism, pr_prep.py, evidence format or verdict rules."
depends_on:
  - "technical-brief.md"
  - "operator-experience.md"
modules:
  - "src/cicadas/scripts/install_skill.py"
  - "src/cicadas/companions/cicadas-pr-prep/scripts/pr_prep.py"
  - "install.sh"
index:
  overview: "## Overview & Context"
  stack: "## Tech Stack & Dependencies"
  structure: "## Project / Module Structure"
  adrs: "## Architecture Decisions (ADRs)"
  data_models: "## Data Models"
  interfaces: "## API & Interface Design"
  conventions: "## Implementation Patterns & Conventions"
  security_performance: "## Security & Performance"
  implementation_sequence: "## Implementation Sequence"
next_section: "Overview & Context"
---

# Tech Design: PR Prep Skill

## Progress

- [x] Overview & Context
- [x] Tech Stack & Dependencies
- [x] Project / Module Structure
- [x] Architecture Decisions (ADRs)
- [x] Data Models
- [x] API & Interface Design
- [x] Implementation Patterns & Conventions
- [x] Security & Performance
- [x] Implementation Sequence

---

## Overview & Context

**Summary:** Two parts. The installer learns that Cicadas ships a set of skills instead of one. The new skill splits work by kind: the script does what can be observed (git state, commands, coverage, Cicadas files) and computes the verdict; the agent does what needs judgment (choosing gates, criteria, risks, prose) and records it with evidence.

### Cross-Cutting Concerns

1. **Evidence is bound to a commit.** A result counts only if it was recorded at the current HEAD with a clean tree.
2. **Absent is never good.** Every expected item has a state, and the default is NOT RUN or NOT VERIFIED.
3. **Self-contained companion.** It is copied to its own folder, so it cannot import from the main skill.

### Brownfield Notes

- `install_skill.py` hard-codes `SKILL_FOLDER` in `resolve_targets`, `shadow_findings` and `legacy_paths`, and `SOURCE_DIR` in `points_at_source`, `install_dir` and `tree_hash` calls. These take the skill as input instead. Legacy locations get the same treatment, because `install.sh` links both skills into `${CODEX_HOME:-~/.codex}/skills`, which the installer treats as legacy.
- `pyproject.toml` packages all of `src/cicadas`, so the wheel includes companions without a change. `install.sh` copies the same tree.
- `scan_repo.py` skips any directory holding a `SKILL.md`, which covers project-level companion installs.
- `validate_skill.py` checks a companion as it is: the folder name must equal `name`, and headless checks apply only when gate markers or `headless/` exist. The companion therefore uses no gate markers.
- `skill_publish.py` serves skills authored in `.cicadas/active/skill-*` and is unrelated.

---

## Tech Stack & Dependencies

| Category | Selection | Rationale |
|----------|-----------|-----------|
| **Language/Runtime** | Python 3.11+, standard library | Existing minimum; the source requires it |
| **External tools** | `git` | Already required. `git merge-tree --write-tree` needs 2.38; on older versions the conflict check is NOT RUN, which is a note |
| **Testing** | `unittest` on real repositories | Project convention |

**New dependencies introduced:**
- none

**Dependencies explicitly rejected:**
- Diff-coverage and Markdown packages — the parts needed are small, and the skill must run in any checkout.

---

## Project / Module Structure

```
src/cicadas/
├── companions/
│   └── cicadas-pr-prep/
│       ├── SKILL.md              # when, steps, judgment rules, description shape
│       └── scripts/pr_prep.py    # check, gate, coverage, record, verdict, page
├── scripts/install_skill.py      # [MODIFIED] set of skills
├── SKILL.md, implementation.md   # [MODIFIED] pointers
install.sh                        # [MODIFIED] link companions
tests/
├── test_pr_prep.py               # new
└── test_install_skill.py, test_install_script.py, test_packaging.py  # [MODIFIED]
```

---

## Architecture Decisions (ADRs)

### ADR-1: Companions live inside the package and install as siblings

**Decision:** The source is `src/cicadas/companions/{name}/`. Each installs to `{skills folder}/{name}`, next to `cicadas/`.

**Rationale:** The wheel and `install.sh` already ship this tree, and harnesses find a skill as a direct child of the skills folder. A separate top-level package was rejected: it needs packaging changes and `install.sh` would miss it. Leaving companions only nested in the main skill was rejected: harnesses that look one level down would never list them.

**Affects:** `install_skill.py`, `install.sh`, wheel test.

### ADR-2: One tuple names the companions

**Decision:** `COMPANION_SKILLS: tuple[str, ...] = ("cicadas-pr-prep",)`. A test asserts it equals the folders on disk.

**Rationale:** Uninstall and doctor must know the names even when run from an installed copy, which has no `companions/`. Discovering folders at run time was rejected because it would leave orphans in that case. A manifest or per-skill flags were rejected as more than two skills need.

**Affects:** `install_skill.py`.

### ADR-3: Main and companions are one set

**Decision:** Every install, update and uninstall covers the whole set. The existing ownership rules apply to each folder separately. An absent companion is installed even without `--update`.

`--force` is the exception. Without a value it replaces a foreign folder of the main skill only. A companion's foreign folder is replaced only when named: `--force cicadas-pr-prep`, or a comma-separated list. Links and stamped copies that Cicadas made are not foreign, so plain `--force` still refreshes them for the whole set.

**Rationale:** People with only the main skill get the companion with the command they already use. A `--skill` selector was rejected; nobody has asked for it. A `--force` for the whole set was rejected because someone who forces the main skill could lose an unrelated folder of their own.

**Affects:** `run`, `run_doctor`.

### ADR-4: Installed main copies leave `companions/` out

**Decision:** Add `companions` to `IGNORED` and to the names `tree_hash` skips. Installing from a copy without companion sources installs the main skill and prints a note. There, doctor compares an installed companion by version only (the version in the copy's own stamp), and the fix for a `missing` or `outdated` companion says to run the command from the package or a checkout.

**Rationale:** Avoids the same skill being listed twice by harnesses that search recursively, and a companion edit does not mark the main skill outdated. Copying it was rejected for that reason. `--link` still exposes the nested source; that mode is for work on Cicadas itself.

**Affects:** `install_dir`, `tree_hash`.

### ADR-5: The script is bundled, not a `cicadas` subcommand

**Decision:** `pr_prep.py` ships inside the companion and imports nothing from Cicadas. It repeats the small `review.md` verdict pattern; a test checks it agrees with `review.parse_verdict`.

**Rationale:** The skill works with no `cicadas` command on PATH and in repositories without Cicadas. A subcommand was rejected because the companion would then need to find the main skill.

**Affects:** `pr_prep.py`.

### ADR-6: Evidence lives in `.pr-prep/{branch-slug}/`

**Decision:** A folder at the repository root whose own `.gitignore` contains `*`.

**Rationale:** It never appears in `git status`, needs no change to the repository's ignore file, and `open-pr --body-file` can use a relative path. Committing evidence was rejected because the commit would outdate it. The git folder was rejected because some agents may not write there.

**Affects:** all script commands.

### ADR-7: Review age is judged by history, not clocks

**Decision:** Find the first branch commit `R` that introduced the current `review.md` content (`git log --find-object`). Look at the commits reachable from HEAD but not from `R` or from the base. The review is stale if one of them touches a path outside `.cicadas/`. A merge commit counts only when its result differs from the automatic merge (`git show --remerge-diff`, or files changed against every parent on git older than 2.35). If no branch commit introduced it, the review belongs to earlier work and is stale. An uncommitted review is already a hygiene blocker and is treated as current. When the review's heading names a different branch or none, `check` adds a note that it may cover only part of this work. When git ignores `review.md`, its age cannot be known and that is a note.

So merging the base after the review does not age it, code changed while resolving a conflict does, and a partition merged after the review does.

**Rationale:** Moving the file to `archive/` keeps its content, so archiving does not make an old review look new. Timestamps were rejected because rebases and checkouts change them.

**Limit:** Squashing can put later code into the review's own commit, and then an old review looks current. Git keeps no trace of this, so `SKILL.md` requires a new code review after any rewrite.

**Affects:** `check`.

---

## Data Models

### New Models

`.pr-prep/{branch-slug}/evidence.json`, written only by the script:

```json
{
  "schema": 1,
  "branch": "feat/x", "base": "origin/initiative/y", "merge_base": "<sha>", "explicit_base": null,
  "title": "...", "risks": [{"where": "path:line", "why": "...", "breaks": "..."}],
  "items": {
    "gate:tests": {"status": "fail", "source": "CLAUDE.md", "command": "...", "exit": 1, "log": "gate-tests.log",
                   "attribution": "fails-at-base", "accepted": "why it is the same failure"},
    "gate:slow": {"status": "not-run", "timed_out": true, "exit": null, "reason": "timed out after 1800 seconds"},
    "gate:e2e": {"status": "not-run", "source": "package.json", "reason": "needs a device"},
    "gates": {"status": "n/a", "text": "...", "evidence": "the project has no checks"},
    "coverage": {"status": "pass", "report": "lcov.info", "covered": 41, "total": 45,
                 "uncovered": {"src/a.py": [12, 13]}, "not_measured": ["src/b.py"]},
    "ac-1": {"status": "pass", "text": "...", "evidence": "..."}
  },
  "verdict": {"result": "NOT READY", "head": "<sha>", "merge_base": "<sha>", "blockers": [], "notes": []}
}
```

**Key field decisions:**
- `status` is `pass`, `fail`, `not-run` or `n/a`. `n/a` and `not-run` need a reason.
- Every item also has `head`, `merge_base` and `dirty`, left out above. If `head` or `merge_base` is not the current one or `dirty` is true, the item no longer counts and `verdict` lists it as needing a new run. For a gate, `dirty` covers the time before and after the run.
- A coverage item that is `not-run` has a `reason` and no numbers.
- `title` and `risks` are not tied to a commit; they are text, not evidence.
- Storing anything removes `verdict`, so a verdict always describes the evidence beside it.

### Modified Models

| Model | Change | Migration Required? |
|-------|--------|-------------------|
| `Target`, `Result`, `Finding` | Add `skill`, default `cicadas` | No, additive |
| Install stamp | None; each companion gets its own | No |

### Schema / Migration Notes

None. Old installs are recognised by their existing stamp.

---

## API & Interface Design

### New Endpoints / Commands

Syntax, output and exit codes are in `operator-experience.md`. Behavior:

**`check`** (read-only)
- **Base:** `--base`; else `initiative/{name}` for a `feat/` branch in `registry.json`; else the default branch. For the last two, the `origin/` version is used when it exists, because that is what the PR targets. An explicit `--base` is used exactly as given and remembered in `evidence.json`; that is the only thing `check` ever writes. Every command accepts it.
- **Target:** the base as a branch name without `origin/`. `verdict` prints it as `open-pr --base`. A base that is not a branch has no target: the command then has no `--base`, and a note says so. If the target is the current branch, the script exits 2.
- **Commits** are `merge_base..HEAD` without merges.
- **Archive names** are `YYYYMMDD-HHMMSS-name` or `YYYYMMDDHHMMSS-name`; both occur and both are read.

| Finding | How | Level |
|---------|-----|-------|
| Another initiative's folder | Path under `.cicadas/{drafts,active,archive}/` whose name, without the archive timestamp, is not this initiative | block; note when the branch has no initiative |
| `headless(name)` commit | Subject; another initiative's name blocks | note |
| Already in base | `git cherry` marks it `-` | note |
| Also on another initiative's branch | Contained in a registered branch of a different initiative | note |
| Conflict with base | `git merge-tree --write-tree` | block |
| Conflict check could not run | git older than 2.38, and the base has moved since the branch started | note |
| Local base ahead of `origin/` | `git rev-list --count`; its commits would count as this branch's | note |
| Base is not a branch | No local or `origin/` branch of that name | note |
| No commits | HEAD is the merge base | block |
| Uncommitted files | `git status --porcelain`, without untracked `.DS_Store` and the root `context.md` that `branch.py` writes (recognised by its first line) | block |
| Conflict markers | Added lines starting `<<<<<<< ` or `>>>>>>> ` | block |

- **Cicadas:** the initiative comes from the registry, else from the branch name when `active/{name}` or `archive/*-{name}` exists. A folder without a spec file is used only if there is no other, because events can recreate `active/{name}` after archiving. Specs that cannot be found block; specs without a task list are a note. On `feat/`, only that partition's tasks and criteria count (all tasks, with a note, when no heading names the branch); on `initiative/`, all of them. Task lines starting `Open PR` are ignored. Specs are `tasks.md`, or `tweaklet.md` / `buglet.md`. Criteria come from `#### Acceptance Criteria` in `approach.md`; if there are none, the single criterion is that the stated intent is met.
- **Required ids:** `ac-N`, `reflect`, `docs`, `qa`. Without an initiative: `docs` and `qa`.

**`gate`** runs the command through the shell at the repository root and saves the full log. On failure it adds a detached temporary worktree at the merge base, runs `--setup` if given, runs the command there, and removes the worktree in a `finally` block.

| Base run | Attribution |
|----------|-------------|
| Passes | `introduced` |
| Fails | `fails-at-base` |
| Setup fails, times out, or exit 126/127 | `unknown` |

`--source` must be an existing file. A timeout in the branch run is `not-run` with `timed_out`, and it blocks: a hang may come from this branch. `--not-run` is refused when the same gate already failed or timed out on this commit, unless the command was not found (exit 126/127). For `fails-at-base`, `record` may add `gate:NAME` with status `n/a` and evidence that the failure is the same; it is refused for the other two.

**`coverage`** intersects the report with added lines from `git diff --unified=0 merge_base HEAD`. Report paths are matched through Cobertura `<source>`, then as repository-relative, then by a unique path suffix. The source comes first because a file of the same name may exist at the root. A report older than the HEAD commit, or one that matches no changed file, is `not-run`. Changed files missing from the report are listed as not measured, except documentation and data files (by suffix), which no coverage tool measures.

**`record --from FILE`** takes `{"title", "risks", "items": {id: {"status", "evidence"}}}`. The file is checked completely before anything is stored. `gates` accepts only `n/a`. `reflect` accepts no `n/a`, since it always applies when there are specs.

**`verdict`** repeats `check`, then applies:

| Blocks | Notes |
|--------|-------|
| Any `check` blocker | Any `check` note |
| Unfinished task in scope; a gate result from another commit, another base or a dirty tree | Gate `not-run` with a reason, or accepted as pre-existing |
| Gate timed out | `gates` recorded `n/a` |
| Gate `introduced`, `unknown`, or `fails-at-base` without a record | Coverage absent, uncovered lines, files not measured |
| No gate observed, unless `gates` is recorded `n/a` | QA missing, failed or `n/a` |
| `ac-N`, `reflect` or `docs` failed, absent or `not-run` | `docs` or `ac-N` recorded `n/a` |
| Review BLOCK; review missing or stale on `feat/` and `initiative/` | PASS WITH NOTES; review names another branch; review missing or stale on other branches |
| | No Cicadas initiative; no risks or title recorded |

**`page`** renders the verdict, risks, gates, coverage, criteria and `description.md` (as preformatted text) through `html.escape`. It declines when the verdict is absent, for another commit, or older than the last change to the evidence or the files, `description.md` is absent, or fewer than 20 lines changed outside `.cicadas/`.

### Interface Contracts

```python
@dataclass(frozen=True)
class Skill:
    name: str
    source: Path   # SOURCE_DIR for the main skill, SOURCE_DIR / "companions" / name otherwise

    @property
    def available(self) -> bool: ...   # False when this copy has no companions/

def shipped_skills() -> tuple[Skill, ...]: ...   # main first
def expand_skills(targets: list[Target]) -> list[Target]: ...   # one per folder and skill
def force_flag(skill: str) -> str: ...   # what to tell the user for a foreign folder
```

`resolve_targets` still returns one target per folder for the main skill. A small step expands each into one target per skill by replacing the last path part, so agent grouping, `--project` and `--dest` are untouched. `run` computes one source hash per skill.

Doctor adds `missing` to `PROBLEM_STATES`. It applies when a companion is absent and the main skill beside it is `current` or `outdated`; if neither is there, only the main row is shown. The fix is `install-skill --agent X --update`, plus `--project` where relevant. Shadow checks compare the same skill at both scopes.

`install.sh` gets `link_companions`, which links every folder in `companions/` beside a given main link, and `refresh_companion_links` for `--update`. It acts only where the `cicadas` link points at this install folder. It replaces a companion link only when that link already points at the same companion. A real folder, a link to another place and a dangling link are left alone with a message. `setup_agents` calls it for each linked agent; `--update` calls it for each known location. How the main link itself is created is unchanged. The Cursor rule file is unchanged; the pointer's path covers it.

### SKILL.md content

Target under 150 lines: when to use it and when not; the seven steps of Flow 1; where gates come from (CI configuration, then project files, then agent instructions), excluding deploy and publish steps; how to compare `fails-at-base` output; how to rank risk (contracts, data and I/O, concurrency, error paths, security, reach); history cleanup rules; default description shape; and template locations (`.github/`, `.gitlab/`, `docs/`, `CONTRIBUTING.md`, agent instructions). It says to run after canon and archive are committed, directly before `open-pr`, so the evidence covers the exact commit in the PR.

### Pointer text

One short paragraph in the main `SKILL.md`, with one-line references at the other `open-pr` steps: use `cicadas-pr-prep` first; if it is not listed, read `{cicadas-dir}/companions/cicadas-pr-prep/SKILL.md`; if that is absent too, continue and tell the Builder. It is advice, not a gate.

### Backward Compatibility

Existing flags, exit codes and main-skill rows are unchanged; `--force` now accepts an optional value. JSON output gains rows and a `skill` key. Consumers that expect one row per folder must filter on `skill`; release notes say so.

---

## Implementation Patterns & Conventions

### Naming Conventions

| Construct | Convention | Example |
|-----------|-----------|---------|
| Companion folder and `name` | `cicadas-` prefix, identical | `cicadas-pr-prep` |
| Evidence ids | `kind:name` or fixed word | `gate:lint`, `reflect` |

### Error Handling Pattern

**Rules:**
- A failed git call raises one error type that `main` turns into exit 2 and a reason.
- A check that cannot run is stored as `not-run`; it is never skipped in silence.
- `evidence.json` is written to a temporary file and renamed.

### Testing Pattern

`tests/test_pr_prep.py` uses `CicadasTest.init_git()` and runs the script as a subprocess. Old git is tested with a wrapper that rejects `merge-tree` and passes everything else to the real git. Existing single-skill tests in `test_install_skill.py` run with an empty companion tuple; new tests use the shipped tuple and an invented second companion.

**Coverage expectations:** every row of the hygiene, attribution and verdict tables has a test.
**Mocking strategy:** none for git and files.

---

## Security & Performance

### Security

| Concern | Mitigation |
|---------|-----------|
| Gate commands run in a shell | Same trust as running the project's tests; `SKILL.md` excludes deploy, publish and credentialed steps |
| Text from the repository in the page | Escaped, plus a Content-Security-Policy that blocks all loading |
| Secrets in gate output | Logs stay in the ignored folder; `evidence.md` holds commands and results, not output; `SKILL.md` says to check quoted text |
| History loss | No rewriting command in the script; approval and a backup branch required |

### Performance

| Concern | Target | Approach |
|---------|--------|---------|
| Cost of a passing gate | One run | The base run happens only after a failure |

### Observability

- **Logs:** One full log per gate in `.pr-prep/`.
- **Metrics:** none.
- **Traces:** none.

---

## Implementation Sequence

1. **Script** *(blocking)* — base and commit detection, `check`, then `gate`, `coverage`, `record`, `verdict`, `page`.
2. **Companion `SKILL.md`** *(depends on 1)*.
3. **Installer** *(depends on 1 and 2 for a real companion)* — skill set, doctor, `install.sh`, wheel test.
4. **Pointers and docs** *(depends on 3)*, then the dry run.

**Parallel work opportunities:** little; the installer could start early with an invented companion, but the gain is small.

**Known implementation risks:**
- An editable install can make the base worktree import the branch's code. `SKILL.md` tells the agent to use `--setup` or a path override and to compare outputs.
