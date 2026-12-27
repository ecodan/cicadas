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

Python standard library and `git`; `gh` at level 2 if present. Trials reuse `evals/headless/tools/common.py`, including the `CICADAS_EVAL_AGENT_CMD` and `CICADAS_EVAL_JUDGE_CMD` overrides. No new dependencies.

## Project / Module Structure

- `tools/tuner/TUNER.md`: runbook.
- `tools/tuner/tune.py`: command line only.
- `tools/tuner/collect.py`: records and measurements.
- `tools/tuner/trial.py`: prepare, plan, run, compare.
- `tools/tuner/inbox.py`: privacy checks, duplicates, filing.

## Architecture Decisions (ADRs)

### ADR-1: A trial arm is a copy of the repo slice
`src/cicadas/` and `evals/headless/{tools,scenarios,fixture-repo}` are copied to `current/` and `lean/` at `prepare`. The runner resolves paths from its own location, so neither needs code changes. Rejected: a path override in the eval runner, which would change the thing being measured.

### ADR-2: Both arms are judged with current rules
Rubric checks and required items come from the checkout, so a leaner rubric cannot pass itself. Rejected: trusting each arm's own check results.

### ADR-3: Privacy is refused, not rewritten
`submit` lists offending text and writes nothing. Rejected: redaction, which hides what leaked.

### ADR-4: Consent is the run count
`trial run` needs `--confirm-runs N` equal to drafting runs plus judge calls, so consent is to a known size. Rejected: a `--yes` flag.

### ADR-5: Only drafting instructions can be trialled
The readable files come from the headless driver's own tables: `HEADLESS.md`, and per required document its emergence module, template and rubric, plus intake and consistency files. The reviewer agent is switched off (`CICADAS_EVAL_REVIEW=0`), so review instructions, `SKILL.md` and implementation modules have no trial. Rejected: a hand-kept list, which would drift.

## Data Models

- **facts.json:** `level`, `projects`, `transcripts`, `builds`, `documents`, `repeated`, `uncited`, `instructions`, `checks` (name, runs, changed, cost, enough), `gates_skipped`, `overstated`, `overrides`, `history`, `tokens` (null when not found), `not_read`. Private; written only outside git work trees.
- **findings.json:** `queries` and `findings` (ranked, first is highest), each `title`, `problem`, `evidence`, `change`, `saving`, `kind` (`tokens`, `checks`, `technique`), `source` for technique.
- **Inbox file:** `YYYYMMDD-HHMMSS-cicadas-tuner.md` (UTC): level, project count, report, findings.
- **Judge reply:** `{"covered": [bool per required item], "contradictions": [string]}`.
- **Trial layout:** `WORK/{current,lean}/`; each repeat has its own run label `r1`, `r2`, so none overwrites another; `WORK/comparison.md` holds the result.

## API & Interface Design

```
tune.py collect PROJECT... [--level 1|2|3] [--transcripts DIR] --out DIR
tune.py check-query --facts FILE "QUERY"
tune.py trial prepare --work DIR
tune.py trial plan --work DIR --scenarios ID,ID [--runs 3]
tune.py trial run  --work DIR --scenarios ID,ID [--runs 3] --confirm-runs N
tune.py submit --facts FILE --findings FILE --report FILE
```
<!-- amended: A1 -->
Exit 0 ok, 1 refused or failed. The Cicadas checkout is the one holding `tune.py`; its main checkout comes from git's common directory, and the punch list is `.cicadas/punchlist.md` there. Transcripts are JSON lines; any object with a `usage` object holding input and output (or prompt and completion) token counts is counted, once per message id.
<!-- /amended: A1 -->
> Amended: see [A1](#a1)

## Implementation Patterns & Conventions

Type hints, imports at the top, `[OK]`/`[ERR]` lines, `unittest` on real temporary folders. Trial tests use the eval fake agent and judge.

## Security & Performance

### Security
<!-- amended: A4 -->
"Cicadas's own text" means git-tracked files under `src/cicadas/`.
<!-- /amended: A4 -->
> Amended: see [A4](#a4)

- **Names:** project folder, git identity, remote, build and branch names are refused. The only exemption is a name that is itself a Cicadas command or document name, and project folder, identity and remote names are exempt only when the project is the Cicadas checkout. History authors are refused at level 2 and up.
- **Identifiers** (snake, camel, dotted) and relative paths must exist in Cicadas's own text or checkout. Absolute paths, emails, inline code and fences are always refused.
<!-- amended: A3 -->
- **Copied text:** eight consecutive words from the corpus for the level (1: records; 2: plus commit messages and pull request comments; 3: plus transcripts), unless also in Cicadas's own text.
<!-- /amended: A3 -->
> Amended: see [A3](#a3)

- **Stale or edited facts:** only the project paths, transcripts folder and level are taken from facts; `submit` re-reads everything else. A missing folder, or a record it cannot read, refuses the file.
<!-- amended: A2 -->
- `check-query` applies the same name, path and email refusals. It cannot control the search tool, so the runbook requires it first. Git identity and remotes are read only to refuse them.
<!-- /amended: A2 -->
> Amended: see [A2](#a2)

- Other names of people or companies cannot be detected; the runbook says so, and the maintainer reads before promoting.

Arms use the eval harness's settings, which exclude user-level skills for the default agent; the runbook says to do the same with an override command. The inbox folder writes its own `.gitignore` of `*`.

### Performance
Records are read once; transcripts are streamed line by line.

## Implementation Sequence

`collect`, `inbox`, `trial`, then the runbook.

<!-- amendments:start -->
## Amendments

<a id="a1"></a>
### A1
- Changes: Count cache tokens
- Date and stage: 2026-12-26, on feat/tuner at 928680d
- Now: Exit 0 ok, 1 refused or failed. The Cicadas checkout is the one holding `tune.py`; its main checkout comes from git's common directory, and the punch list is `.cicadas/punchlist.md` there. Transcripts are JSON lines; any object with a `usage` object holding input and output (or prompt and completion) token counts is counted, once per message id. Cache read and cache creation counts are summed too, and reported separately.
- Why: Without cache counts the level 3 totals would be far too low (review finding T1).
- By: builder agent (claude-sonnet-5-6)
- Approved by: same agent that built it (claude-sonnet-5-6)
- Effect: tightens
- Replaces: none

<a id="a2"></a>
### A2
- Changes: Check identifiers in queries
- Date and stage: 2026-12-26, on feat/tuner at 928680d
- Now: - `check-query` applies the same name, path, email, identifier and inline code refusals. It cannot control the search tool, so the runbook requires it first. Git identity and remotes are read only to refuse them.
- Why: A project identifier could reach a search engine before submit caught it (review finding T2).
- By: builder agent (claude-sonnet-5-6)
- Approved by: same agent that built it (claude-sonnet-5-6)
- Effect: tightens
- Replaces: none

<a id="a3"></a>
### A3
- Changes: Private word rule
- Date and stage: 2026-12-26, on initiative/tuning-skill at 9b88dd0
- Now:
  - **Copied text:** eight consecutive words from the corpus for the level (1: records; 2: plus commit messages and pull request comments; 3: plus transcripts), unless also in Cicadas's own text.
  - **Private words:** words (camelCase split, plural dropped) from another project's records, history, transcripts, identity and remotes that Cicadas's own public text never uses are refused. `--allow WORD` passes one the maintainer has seen.
- Why: A list of whole names cannot catch partial names, code names or words inside links.
- By: builder agent (claude-sonnet-5-6)
- Approved by: same agent that built it (claude-sonnet-5-6)
- Effect: tightens
- Replaces: none

<a id="a4"></a>
### A4
- Changes: Public docs count as own text
- Date and stage: 2026-12-26, on initiative/tuning-skill at e6fbaaa
- Now: "Cicadas's own text" means git-tracked files under `src/cicadas/`, `tools/tuner/`, `docs/` and `README.md`, all of them public.
- Why: Those files are already public, and without their vocabulary ordinary English is refused. Written after the code.
- By: builder agent (claude-sonnet-5-6)
- Approved by: same agent that built it (claude-sonnet-5-6)
- Effect: loosens
- Replaces: none

<a id="a5"></a>
### A5
- Changes: Filter and inbox removed
- Date and stage: 2026-12-26, on initiative/tuning-skill at e793799
- Now: Supersedes ADR-3, the Security section, the findings and inbox data models, inbox.py, and the check-query and submit commands: none of these exist. collect takes no --out and trial prepare takes no --work; each makes a folder under the system temp directory and prints it. The agent writes report.md there.
- Why: The maintainer asked for it: reports are throwaway and never go into the repo, so a privacy filter has no job.
- By: builder agent (claude-sonnet-5-6)
- Approved by: human
- Effect: adds
- Replaces: none
<!-- amendments:end -->
