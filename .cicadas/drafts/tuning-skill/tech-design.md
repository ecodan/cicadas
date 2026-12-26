---
summary: "Four stdlib modules in tools/tuner/ behind one CLI: collect (facts JSON), trial (copies of the eval slice, blind judge), inbox (privacy checks and filing). Judgement and web search stay with the agent following TUNER.md."
phase: "tech"
when_to_load:
  - "When implementing or changing tuner scripts or their interfaces."
depends_on:
  - "technical-brief.md"
  - "operator-experience.md"
modules:
  - "tools/tuner"
index:
  overview: "## Overview & Context"
  stack: "## Tech Stack & Dependencies"
  structure: "## Project / Module Structure"
  adrs: "## Architecture Decisions (ADRs)"
  data: "## Data Models"
  interfaces: "## API & Interface Design"
  patterns: "## Implementation Patterns & Conventions"
  security: "## Security & Performance"
  sequence: "## Implementation Sequence"
next_section: "Overview & Context"
---

# Tech Design: tuning-skill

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

## Overview & Context

Scripts do what can be counted or enforced; the agent does the judging. Nothing under `src/` changes, so installs are unaffected.

## Tech Stack & Dependencies

Python standard library and `git`. `gh` is used at level 2 if present. Trials reuse `evals/headless/tools/common.py` for agent and judge commands, including the `CICADAS_EVAL_AGENT_CMD` and `CICADAS_EVAL_JUDGE_CMD` overrides. No new dependencies.

## Project / Module Structure

- `tools/tuner/TUNER.md`: runbook.
- `tools/tuner/tune.py`: command line only.
- `tools/tuner/collect.py`: measurements.
- `tools/tuner/trial.py`: prepare, plan, run, compare.
- `tools/tuner/inbox.py`: privacy checks, duplicates, filing.

## Architecture Decisions (ADRs)

### ADR-1: A trial arm is a copy of the repo slice
`src/cicadas/` and `evals/headless/{tools,scenarios,fixture-repo}` are copied to a temporary folder. The eval runner resolves paths from its own location, so each arm runs unchanged code against its own instructions.

### ADR-2: Both arms are judged with current rules
Deterministic checks and required items come from the Cicadas checkout, so a leaner rubric cannot pass itself.

### ADR-3: Privacy is refused, not rewritten
`submit` lists offending text and writes nothing. Silent redaction would hide what leaked.

### ADR-4: Consent is the run count
`trial run` needs `--confirm-runs N` equal to the plan's number.

## Data Models

- **facts.json:** `level`, `projects` (paths), `transcripts`, `builds`, `documents`, `repeated`, `uncited`, `instructions`, `checks` (name, runs, changed, enough), `gates_skipped`, `overstated`, `overrides`, `history`, `tokens`, `not_read`. It holds private names, so it is written only to the folder the caller gives, outside the project.
- **findings.json:** `queries` (strings) and `findings`, each `title`, `problem`, `evidence`, `change`, `saving`, optional `source` URL, `kind` (`tokens`, `checks`, `technique`).

## API & Interface Design

```
tune.py collect PROJECT... [--level 1|2|3] [--transcripts DIR] --out DIR
tune.py trial prepare --lean DIR
tune.py trial plan --lean DIR --scenarios ID,ID [--runs 3]
tune.py trial run  --lean DIR --scenarios ID,ID [--runs 3] --confirm-runs N --out DIR
tune.py submit --facts FILE --findings FILE --report FILE
```
Exit 0 ok, 1 refused or failed.

## Implementation Patterns & Conventions

Type hints, imports at the top, `[OK]`/`[ERR]` lines, `unittest` on real temporary folders. Trial tests use the eval fake agent and judge.

## Security & Performance

### Security
Refused in findings and report: the home folder or any absolute path, email addresses, code fences, project folder, build and branch names, git identity and remote names, relative file paths that do not exist in Cicadas, and any eight consecutive words from the projects' records or transcripts. Words and phrases that appear in Cicadas's own text are exempt. Names of people or companies not found in those places cannot be detected; the runbook says so and the maintainer reads before promoting.

The inbox folder writes its own `.gitignore` of `*`, so it stays ignored on branches that predate the root rule.

### Performance
Records are read once; transcripts are streamed line by line.

## Implementation Sequence

`collect`, `inbox`, `trial`, then the runbook.
