---
summary: "Operator-facing surfaces for global install: the `cicadas` console command, `cicadas --version`, `cicadas install-skill` (agents, --link, --update, --force, --dest, --project, --dry-run, --json, --uninstall) with per-agent status output and exit codes, PATH notes in SKILL.md and HEADLESS.md, and a README quick start. Existing commands and `install.sh` are unchanged."
phase: "ux"
when_to_load:
  - "When implementing or reviewing install-skill output, flags, exit codes, or the docs and agent-instruction changes for global install."
  - "When implementation questions depend on operator-facing behavior."
depends_on:
  - "technical-brief.md"
modules:
  - "src/cicadas/scripts/install_skill.py"
  - "src/cicadas/scripts/cicadas.py"
  - "README.md"
  - "src/cicadas/SKILL.md"
  - "src/cicadas/headless/HEADLESS.md"
index:
  operator_goals: "## Operator Goals and Constraints"
  surfaces: "## Affected Surfaces"
  flows: "## Operator Flows"
  states: "## States and Feedback"
  copy: "## Copy and Message Guidelines"
  accessibility: "## Accessibility and Readability"
next_section: "Accessibility and Readability"
---

# Operator Experience: packaging-global-install

## Progress

- [x] Operator Goals and Constraints
- [x] Affected Surfaces
- [x] Operator Flows
- [x] States and Feedback
- [x] Copy and Message Guidelines
- [x] Accessibility and Readability

## Operator Goals and Constraints

**Primary goal:** A person with nothing installed runs two commands once per machine and then `cicadas init` once per project, and every supported coding agent can use Cicadas, with a `cicadas` command on PATH.

**Constraints:**
- Existing subcommands keep their behavior, flags and exit codes; running scripts directly from a checkout still works.
- `install-skill` never overwrites anything it did not create unless `--force` is given.
- Output is stable enough for scripts: `--json` gives one JSON object; exit 0 on success, 1 on any failure or invalid use.
- Docs note the shorter command without rewriting existing instructions.

## Affected Surfaces

| Surface | Change | Compatibility Notes |
|---------|--------|---------------------|
| `cicadas` console command | New entry point on PATH after pipx, uv tool or pip install | Same subcommands as `python src/cicadas/scripts/cicadas.py` |
| `cicadas --version` | Prints the package version, for example `cicadas 1.3.0`; source checkouts fall back to the pyproject version or `unknown`, exit 0 | New flag only |
| `cicadas install-skill --agent LIST` | Installs to claude-code, codex, antigravity, rovodev; cursor needs `--project`. Inputs: agent list or `all`, flags `--link --update --force --dest DIR --project --dry-run --json --uninstall`. Outputs: one status line per agent. Failure: exit 1 with the cause | New subcommand; `HOME` and `CODEX_HOME` honored |
| `.cicadas-install.json` | Stamp in each installed skill folder with version and source; marks ownership | Never written into the user's source checkout when `--link` is used |
| `src/cicadas/SKILL.md`, `headless/HEADLESS.md` | Short note near the top: when `cicadas` is on PATH, run `cicadas <subcommand>` in place of `python <cicadas-dir>/scripts/cicadas.py <subcommand>` | Existing instructions untouched |
| `README.md` | First-project quick start before the Installation section; `install.sh` described as the per-project alternative; version 1.3.0 | `install.sh` unchanged |
| `release-notes.md` | 1.3.0 entry | Additive |

## Operator Flows

### Flow 1: First-time machine setup

1. Operator runs `pipx install git+https://github.com/ecodan/cicadas` (or `uv tool install` with the same URL).
2. Operator runs `cicadas install-skill --agent all`.
3. Each of claude-code, codex, antigravity and rovodev gets a stamped skill folder; the output lists one line per agent, and notes that cursor was skipped because it needs `--project`.
4. In a project, the operator runs `cicadas init`, then starts an initiative; headless users follow the pointer to HEADLESS.md.

**Alternate path:** If a target already holds a different unstamped install or a foreign symlink, that agent is reported as skipped with the reason and the hint to use `--force`; other agents continue; the overall exit is 0 for skips and 1 only for invalid use or write failure.

### Flow 2: Re-run and update

1. Operator re-runs the same command: each agent reports `unchanged` and nothing is modified.
2. After upgrading the package, operator runs with `--update`: older stamped copies are replaced and reported `updated`. Without `--update`, an older stamped copy is reported `outdated` and left alone.

### Flow 3: Maintainer link mode

1. Maintainer runs `cicadas install-skill --agent claude-code --link` from an installed package or checkout.
2. The agent folder becomes a symlink to the bundled skill; reported `linked`.

### Flow 4: Preview and uninstall

1. `--dry-run` prints what would happen per agent (`would install`, `would update`, and so on) and changes nothing.
2. `--uninstall` removes stamped installs, reports `removed`, and leaves unstamped folders, reporting `skipped (not installed by cicadas)`.

### Flow 5: Cursor

1. Operator runs `cicadas install-skill --agent cursor --project` in a project.
2. The file `.cursor/rules/cicadas.mdc` is written as a copy of `SKILL.md`. Without `--project`, the command exits 1 saying cursor needs `--project`.

**Alternate path:** `--agent bogus` exits 1 and prints `Unknown agent 'bogus'. Supported: claude-code, codex, antigravity, rovodev, cursor`.

## States and Feedback

| State | Trigger | Operator Sees |
|-------|---------|---------------|
| **Start** | `cicadas install-skill --agent all` | No prompt; work begins immediately (no interaction) |
| **Progress** | Multiple agents | One line per agent: `claude-code: installed -> /home/u/.claude/skills/cicadas` |
| **Success** | All requested agents handled | Per-agent lines using `installed`, `updated`, `linked`, `unchanged`, `removed`; exit 0 |
| **Warning** | Existing foreign target, outdated stamped copy without `--update`, cursor skipped under `all` | `skipped` or `outdated` line with the reason and the flag to use; exit 0 |
| **Error** | Unknown agent, cursor without `--project`, unwritable destination | One-line message on stderr naming the cause; exit 1 |
| **Dry run** | `--dry-run` | Lines prefixed `would`; nothing written |
| **JSON** | `--json` | One object with a result entry per agent: agent, action, path, reason |

## Copy and Message Guidelines

- Messages are one line per agent, starting with the agent name, then the action word, then the path or reason.
- Skip and outdated messages always name the flag that resolves them (`--force` or `--update`).
- Action vocabulary is fixed (`installed`, `updated`, `linked`, `unchanged`, `outdated`, `skipped`, `removed`) so scripts and tests can match it.
- Avoid ambiguous words such as "failed" for skips; reserve error wording for exit 1 cases.

## Accessibility and Readability

- **Terminal readability:** Plain text, no color dependence, lines short enough for 80 columns apart from paths.
- **Screen reader / editor readability:** README quick start uses numbered steps and fenced command blocks under clear headings.
- **Machine readability:** `--json` emits a single stable object; exit codes are 0 or 1 only.
