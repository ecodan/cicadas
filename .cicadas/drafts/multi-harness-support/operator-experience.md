---
summary: "Operator surface of the multi-harness installer: the existing `cicadas install-skill --agent ...` command gains more agent names, `all` and `detected` selectors, project scope for every agent, shared-directory grouping in output, `--detect`, and `--doctor [--strict]`. Text output keeps the existing one-line-per-target format; JSON keeps existing keys and adds agents, scope, status and source. Cursor and Codex move to their documented skill folders with an explicit, never silent, migration."
phase: "ux"
when_to_load:
  - "When implementing or reviewing install-skill flags, output, error messages, doctor and detect behavior, or the README supported-harness table."
  - "When implementation questions depend on what the operator or an agent sees rather than internal registry structure."
depends_on:
  - "technical-brief.md"
modules:
  - "src/cicadas/scripts/install_skill.py (CLI flags and output)"
  - "README.md, src/cicadas/README.md, release-notes.md (supported harness table)"
index:
  operator_goals: "## Operator Goals and Constraints"
  surfaces: "## Affected Surfaces"
  flows: "## Operator Flows"
  states: "## States and Feedback"
  copy: "## Copy and Message Guidelines"
  accessibility: "## Accessibility and Readability"
next_section: "Accessibility and Readability"
---

# Operator Experience: Multi-harness skill installation

## Progress

- [x] Operator Goals and Constraints
- [x] Affected Surfaces
- [x] Operator Flows
- [x] States and Feedback
- [x] Copy and Message Guidelines
- [x] Accessibility and Readability

## Operator Goals and Constraints

**Primary goal:** A developer, or an agent running unattended, can install the Cicadas skill into whichever coding harnesses they use, at user or project scope, with one command, and can tell afterward whether each install is present, current, and actually visible to the harness.

**Constraints:**
- Existing invocations (`--agent claude-code,codex`, `--agent cursor --project`, `--link`, `--update`, `--force`, `--dest`, `--dry-run`, `--uninstall`, `--json`) keep their meaning, exit codes (0 ok, 1 usage error or failed write) and text format.
- JSON output is additive only: existing keys (`ok`, `version`, `notes`, `results[].agent`, `path`, `action`, `reason`) stay; new keys are added.
- No install, update or removal of a previously existing install happens without the operator naming the target (`--agent`) and, for a path change, passing `--update`. Detection and doctor are read-only.
- Output stays short with up to a dozen harnesses: one line per physical directory, not per agent.

## Affected Surfaces

| Surface | Change | Compatibility Notes |
|---------|--------|---------------------|
| `cicadas install-skill --agent NAMES` | NAMES accepts any registry agent, `agents-shared`, `all`, or `detected`; works with `--project` for every agent that has a project path | Old names `claude-code`, `codex`, `antigravity`, `rovodev`, `cursor` still accepted; `codex`, `antigravity` and `cursor` install to corrected paths (see release notes) |
| Text result line | Shows every agent served by a shared directory: `[OK]  codex,gemini-cli,agents-shared: installed ~/.agents/skills/cicadas` | Same `[OK]` / `[ERR]` / `[INFO]` prefixes as today |
| `--json` result entries | Adds `agents` (list), `scope` (`user` or `project`), `status` (`supported` or `experimental`); `agent` stays as the first agent for older consumers | Additive |
| `cicadas install-skill --detect` | New read-only mode listing harnesses that appear present and why (config dir or executable) | Mutually exclusive with `--agent`; exit 0 always |
| `cicadas install-skill --doctor [--project] [--strict]` | New read-only mode reporting present, current, outdated, shadowed or legacy per target | Exit 0 unless `--strict` and a problem exists, then exit 2 |
| Experimental harnesses | Accepted when named explicitly, skipped by `all` and `detected` with an `[INFO]` note | New behavior |
| Cursor rule install | Replaced by a native skill directory install; a Cicadas-created `.cursor/rules/cicadas.mdc` is reported as legacy | Behavior change, documented |
| README and release notes | Supported-harness table (agent, user path, project path, status, verified date) and migration notes | Docs |

## Operator Flows

### Flow 1: Install for the harnesses I actually use

1. Operator runs `cicadas install-skill --detect`.
2. Output lists detected harnesses, for example `claude-code (found ~/.claude)` and `gemini-cli (found executable gemini)`.
3. Operator runs `cicadas install-skill --agent detected`.
4. One result line per physical directory; exit 0.

**Alternate path:** Nothing detected: `[INFO] no supported harness detected; name one with --agent` and exit 0, nothing written.

### Flow 2: Install for several harnesses that share a folder

1. Operator runs `cicadas install-skill --agent codex,gemini-cli,agents-shared`.
2. All three resolve to `~/.agents/skills/cicadas`; the skill is written once.
3. Output: `[OK]  codex,gemini-cli,agents-shared: installed /home/me/.agents/skills/cicadas`.

**Alternate path:** The directory exists and was not created by Cicadas: `[OK]  ... skipped (not created by Cicadas; use --force to replace it)`, as today.

### Flow 3: Install into a project so teammates get it

1. From the repo root the operator runs `cicadas install-skill --agent claude-code,cursor,agents-shared --project`.
2. Skills land in `.claude/skills/cicadas`, `.cursor/skills/cicadas` and `.agents/skills/cicadas` under the project.
3. Output ends with `[INFO] project installs are committed with the repo; some harnesses require you to trust the project before loading project skills`.

**Alternate path:** An agent with no project path is named explicitly: `[ERR]  rovodev has no project skills folder; omit --project for a user install` and exit 1 before anything is written.

### Flow 4: Check that installs are healthy

1. Operator runs `cicadas install-skill --doctor`.
2. One line per target with a state (`current`, `outdated`, `absent`, `shadowed`, `legacy`) and a fix command when one applies.
3. With `--strict` and any problem the command exits 2, so CI or an agent can gate on it.

**Alternate path:** A project install shadows a user install of a different version: `shadowed: project .agents/skills/cicadas (1.4.0) overrides ~/.agents/skills/cicadas (1.3.2)`.

### Flow 5: Migrate off a corrected location

1. After upgrading, doctor reports `legacy: ~/.codex/skills/cicadas (created by Cicadas 1.3.2; Codex now reads ~/.agents/skills)` and `legacy: .cursor/rules/cicadas.mdc`.
2. The operator runs the printed command, for example `cicadas install-skill --agent codex --update`, then `cicadas install-skill --agent codex,cursor --uninstall --legacy`.
3. Doctor reports `current` for the new paths and nothing legacy.

**Alternate path:** The legacy path holds something Cicadas did not create: it is listed as `foreign` and never modified.

## States and Feedback

| State | Trigger | Operator Sees |
|-------|---------|---------------|
| **Start** | Any install-skill invocation | No banner; results print when done, as today |
| **Progress** | Multi-target install | One result line per physical directory, in registry order |
| **Success** | All writes succeed | `[OK]  AGENTS: installed|updated|unchanged PATH` and exit 0 |
| **Warning** | Experimental skipped, nothing detected, or project-trust reminder | `[INFO] ...` line; exit 0 |
| **Outdated** | Installed stamp differs and neither `--update` nor `--force` was given | `[OK]  AGENTS: outdated PATH (installed 1.3.2 differs; use --update)`, as today |
| **Dry run** | `--dry-run` | `would-be-installed`, `would-be-updated`, `would-be-removed` with the same grouping; nothing written |
| **Error** | Unknown agent, `--project` for an agent without a project path, `--dest` with several directories, write failure | `[ERR]  message` on stderr; exit 1; usage errors occur before any write |
| **Doctor problem** | Any state other than `current` or `absent` | Problem line with a fix command; exit 2 only under `--strict` |

## Copy and Message Guidelines

- Name the agent, the action and the full path in every result line, so a log is self-explanatory.
- Every error says what to do next (the flag or command to run), not only what failed.
- Use stable state words (`installed`, `updated`, `unchanged`, `outdated`, `skipped`, `removed`, `absent`, `failed`, `current`, `shadowed`, `legacy`, `foreign`) because scripts match on them.
- Unknown agent: `[ERR]  unknown agent(s): foo; supported: claude-code, codex, ..., agents-shared, all, detected` (supported names are generated from the registry, so the message never goes stale).
- Avoid vendor claims in messages beyond the path; the verification date and source live in the docs and in `--json` output, not in every line.

## Accessibility and Readability

- **Terminal readability:** Plain text with bracketed prefixes; no color or box drawing, so output reads the same in logs and on screen readers. Lines stay under about 120 characters except for long paths.
- **Screen reader / editor readability:** README harness table has a header row and a plain-text path per cell; no information is carried only by emoji or formatting.
- **Machine readability:** `--json` prints a single object on stdout for every mode including `--detect` and `--doctor`; diagnostics go to stderr; exit codes are stable (0 ok, 1 error, 2 doctor problems under `--strict`).
