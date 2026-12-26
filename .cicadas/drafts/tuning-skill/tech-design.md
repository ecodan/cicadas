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
  adrs: "## Architecture Decisions (ADRs)

### ADR-1: A trial arm is a copy of the repo slice
`src/cicadas/` and `evals/headless/{tools,scenarios,fixture-repo}` are copied to `current/` and `lean/` at `prepare`. The runner resolves paths from its own location, so neither needs code changes. Rejected: a path override in the eval runner, which would change the thing being measured.

### ADR-2: Both arms are judged with current rules
Rubric checks and required items come from the checkout, so a leaner rubric cannot pass itself. Rejected: trusting each arm's own check results.

### ADR-3: Privacy is refused, not rewritten
`submit` lists offending text and writes nothing. Rejected: redaction, which hides what leaked.

### ADR-4: Consent is the run count
`trial run` needs `--confirm-runs N` equal to drafting runs plus judge calls, so consent is to a known size. Rejected: a `--yes` flag.

### ADR-5: Only drafting instructions can be trialled
The files a scenario reads come from the headless driver's own tables: `HEADLESS.md`, and per required document its emergence module, template and rubric, plus intake and consistency files. Anything else (`SKILL.md`, implementation and review modules) has no trial; findings about them are review-only.

## Data Models

- **facts.json:** `level`, `projects`, `transcripts`, `builds`, `documents`, `repeated`, `uncited`, `instructions`, `checks` (name, runs, changed, enough), `gates_skipped`, `overstated`, `overrides`, `history`, `tokens` (null when not found), `not_read`. Private; written only outside git work trees.
- **findings.json:** `queries` and `findings` (ranked, first is highest), each `title`, `problem`, `evidence`, `change`, `saving`, `kind` (`tokens`, `checks`, `technique`), `source` for technique.
- **Inbox file:** `YYYYMMDD-HHMMSS-cicadas-tuner.md` (UTC): level, project count, report, findings.
- **Judge reply:** `{"covered": [bool per required item], "contradictions": [string]}`.

## API & Interface Design

```
tune.py collect PROJECT... [--level 1|2|3] [--transcripts DIR] --out DIR
tune.py check-query --facts FILE "QUERY"
tune.py trial prepare --work DIR
tune.py trial plan --work DIR --scenarios ID,ID [--runs 3]
tune.py trial run  --work DIR --scenarios ID,ID [--runs 3] --confirm-runs N
tune.py submit --facts FILE --findings FILE --report FILE
```
Exit 0 ok, 1 refused or failed. The Cicadas checkout is the one holding `tune.py`; its main checkout comes from git's common directory, and the punch list is `.cicadas/punchlist.md` there. Transcripts are JSON lines; any object with a `usage` object holding input and output (or prompt and completion) token counts is counted.

## Implementation Patterns & Conventions"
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
"Cicadas's own text" means git-tracked files under `src/cicadas/`. Project folder, git identity and remote names are never exempt, unless the project is the Cicadas checkout. Single-word build names and eight-word runs that appear in Cicadas's own text are exempt. Identifiers (snake, camel, dotted) must exist in that text. Git identity and remotes are read only to refuse them. Authors in history are refused at level 2 and up. Other names of people or companies cannot be detected; the runbook says so, and the maintainer reads before promoting. Search tools are outside the script's control, so query checking depends on the runbook.

Arms run with the eval harness's settings, which exclude user-level skills for the default agent; the runbook says to do the same with an override command.

The inbox folder writes its own `.gitignore` of `*`.

### Performance
Records are read once; transcripts are streamed line by line.

## Implementation Sequence

`collect`, `inbox`, `trial`, then the runbook.
