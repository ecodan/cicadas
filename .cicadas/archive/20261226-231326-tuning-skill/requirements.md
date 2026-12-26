# Cicadas tuner skill

Punch list item 4. A maintainer's tool, `cicadas-tuner`, that reviews how Cicadas runs go and proposes improvements. It lives in the Cicadas repo, is not installed with Cicadas, and runs only when a maintainer chooses to.

## Why
Nobody looks across runs, so friction repeats. The maintainer wants to know:
1. **Is token use efficient?** Can PRD, UX and tech design (and the instructions that produce them) be shorter with the same results?
2. **Do round-trips and checks earn their cost?** Cicadas flows one way; anything that sends work back must prove its worth.
3. **Is Cicadas current** with techniques now on the market?

## Approaches
| Approach | Trade-off |
|---|---|
| Review only | Cheap; cannot show that shorter text works as well |
| **Review, plus trials when asked (chosen)** | Proof only where it matters, paid for only on request |
| Trials every run | Strongest evidence; slow and expensive every time |

## Requirements

**Running it**
- R1. A maintainer starts it on demand and names the project or projects to review, which may be unrelated to Cicadas. It asks which records to read, and reads nothing beyond that level. With no answer it uses level 1.
  1. Project records: specs, events, checks, decisions, reviews and archives under `.cicadas/`.
  2. Level 1 plus git history and pull request comments.
  3. Level 2 plus agent session transcripts, from a folder the user confirms.
- R2. It never edits Cicadas, its instructions or a project's specs.
- R3. It works with any agent harness and model.

**Review (every run)**
- R4. Token use: size of each document type and instruction file; text repeated between documents; sections that nothing later reads or cites. Real token counts only at level 3; otherwise word counts, labelled as such.
- R5. Round-trips and checks: for each, how often it ran, how often it changed anything, and what it cost. Also skipped gates, overstated progress and overridden defaults. Too few runs to judge is reported as such, not guessed.
- R6. Techniques: web search for current spec-driven and agent workflow practice, each claim with its source. Queries contain nothing about the user or project, and are listed in the report.

**Trials (only when the user asks)**
- R7. Compare current instructions with a leaner copy, made in a temporary folder, on sample requirements from `evals/headless/scenarios/`.
- R8. Before starting, state the number of agent runs and get a yes.
- R9. Run each version more than once (default 3) and report the spread.
- R10. Judge the documents blind, with fresh context (a different model is recommended): required content covered, checks passed, contradictions, size. "Same results" means no required item lost.

**Output**
- R11. A short dated report, plus ranked findings: problem, evidence, proposed change, expected saving.
- R12. Each run writes one self-contained file (report and findings) to `.cicadas/inbox/` in the maintainer's Cicadas checkout (the main one, shared by its worktrees). The folder is git-ignored. Without a checkout on that machine, it writes the file locally and says to carry it over. Nothing goes to the reviewed project's punch list, and nothing is published. A maintainer promotes findings by hand; duplicates of punch list or inbox entries are marked.
- R13. Findings are written about Cicadas only: no project, company or people names, paths, code or transcript excerpts.

## Where findings go
| Option | Trade-off |
|---|---|
| **Inbox in the Cicadas checkout (chosen)** | Private and simple; other maintainers do not see it |
| GitHub issues | Shared, but public at once |
| Private tracker or repo | Shared and private; one more thing to maintain |

## Limits (my calls; say if wrong)
- Trials compare **documents, not the code built from them**. Building both would cost many times more.
- Trials need a Cicadas source checkout, where the sample requirements live. Elsewhere the skill does review only.
- No schedule or hooks.

## Left to the builder
File layout, the scripts that do the counting, report format, and reuse of the existing eval tooling.
