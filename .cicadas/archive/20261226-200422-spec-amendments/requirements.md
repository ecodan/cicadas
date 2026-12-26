# Spec amendments: design

## Why
Specs travel one way: written, built from, then archived. Two of today's rules work against that.
- Reflect rewrites specs to match the code before every commit, which costs tokens and serves nobody once the work is built.
- Code review then checks the code against those rewritten specs, so a builder can build the wrong thing, move the goalposts and still pass.

## Goals
- The original request stays readable, word for word, to the end of the build.
- Any change to it is visible, explained and attributed.
- Changes of course still reach the partitions that have not been built.
- Headless runs never stop for an amendment.

## Approaches
- **A. Only a human may change requirements.** Safest, but stops headless runs.
- **B. Free edits, compared at the end.** Cheapest, but the reasons are lost.
- **C. Append amendments, never rewrite (chosen).** Nothing blocks a pivot and nothing hides one.

## What may change after kickoff
| Document | Rule |
|---|---|
| `requirements.md` | Frozen. No edits, no amendments |
| `prd.md`, `ux.md`, `technical-brief.md`, `operator-experience.md`, `tech-design.md` | Original wording stays. Changes are tagged and appended |
| `approach.md`, `tasks.md` | Edited freely, only to guide unfinished work |

Without a `requirements.md`, the original wording of the PRD or brief is the original request. Front matter is not covered by the freeze.

## Amendment format
Opening and closing tags wrap the original text, which can be a line, several paragraphs, a table or a code block. The tags are HTML comments, so they do not disturb the rendered page. A visible link follows the closing tag. Tags go outside a code fence, never inside it.

    <!-- amended: A1 -->
    ### FR-4 Export
    Export finishes within 5 seconds.
    <!-- /amended: A1 -->
    > Amended: see [A1](#a1)

    ## Amendments

    ### A1
    - Changes: FR-4 Export
    - Date and stage: 2026-12-26, during partition 2
    - Now: Export runs in the background and notifies the user when done.
    - Why: large accounts take over 40 seconds because the source API is rate-limited.
    - By: builder agent (model name)
    - Approved by: separate agent, fresh context (model name)
    - Effect: loosens the original
    - Replaces: none

- The original text sits inside the tags, so the amendment does not repeat it.
- A later change to the same block adds A2, which names A1 under "Replaces". The tag then lists both. The latest amendment applies.
- "Approved by" is one of: human; separate agent, fresh context; same agent that built it. An agent entry names its model.
- Effect is one of: loosens, tightens, replaces, adds, removes. A brand-new requirement has no original text to wrap, so it appears only in the Amendments section.
- A command, `cicadas amend`, writes the tags and the entry so the format is always the same. It refuses if the original text cannot be found.

## Who approves
No step needs a human. In a headless run the builder approves amendments and carries out the final check.
- Recommended: hand both to a different model with a fresh context, which sees the request, the amendments and the code but not the builder's reasoning.
- Cicadas cannot guarantee this. Not every coding agent can start a second agent or switch models. The builder then does it in the same session, and the run continues.
- What actually happened is recorded every time: who approved, which model, and whether the context was fresh. The builder reports this itself, and the report labels it that way.
- A self-approved amendment or self-run final check is valid, but is never shown as independent.

## Reflect
Reflect runs when a partition finishes or changes course, not before every commit. It asks: would an unfinished partition build the wrong thing if it followed the specs as written?
- No: tick off the task and leave the specs alone.
- Yes: correct the lines in `approach.md` and `tasks.md` that remaining work relies on, and amend any tagged document that is now wrong. Signal any partition already underway.
- Nothing left to build: no plan updates. A departure from the request or from a design decision still gets an amendment.

In `tech-design.md`, only a changed decision needs an amendment: a different technology, interface, data model or structure. Renames, new helper files and similar details do not.

Code review no longer blocks because a new file or renamed function is missing from the specs. It reports an unrecorded change to a design decision as a note, not a block.

## The final check
1. Kickoff saves a copy of the frozen and nearly frozen documents with the build.
2. A script compares them with the current versions. Only tags, links and the Amendments section may differ. It also checks that the saved copy itself has not changed since it was committed.
3. A reviewer, ideally a different model with a fresh context (see Who approves), compares the code with the original request and with the amendments. Each requirement is met as written, met as amended, or not met, with evidence.
4. The reviewer judges each amendment: whether the reason holds up, whether the stated effect is right, and whether it was written after the code it excuses.
5. The reviewer also lists differences from the request that nobody recorded.

## In the build report
A new section, "What changed from the original request", sits directly after "What was built". It lists every key difference in the finished implementation, whether or not the builder recorded it:

| Column | Content |
|---|---|
| Original | What was asked for |
| Built | What was delivered instead |
| Why | The reason given, or "not explained" |
| Source | Link to the amendment with its full history, or "found in review" |
| Reviewer's view | Reasonable, questionable, or written after the code |

- Order: unrecorded differences first, then loosened or removed requirements, then the rest.
- A count sits above it, for example "12 requirements: 10 met as written, 1 met as amended, 1 not met".
- No differences: "Built as requested". No final check: "Not checked", never "Built as requested".
- Design changes that do not affect what was asked for go in a short separate list below the table, "Design decisions that changed", with the same links. They are not part of the requirement count.
- A line above the table says how independent the check was, for example "Checked by a different model with a fresh context" or "Checked by the same agent that built it". Each amendment shows who approved it.
- The pull request carries the same count, list and independence line.

## What blocks the pull request
- Original wording changed without an amendment, in any tagged document or in `requirements.md`.
- A requirement that is not met and has no amendment.

Loosened requirements and self-approval are prominent warnings, not blocks. Whoever merges decides. This design does not change who may merge.

## Final docs
The code wins. A decision the code contradicts is left out of canon.

## Limits
- Who approved, and with which model, is the agent's own claim.
- When the builder checks its own work, the script still catches rewritten wording, but unrecorded differences are more likely to be missed.
- An agent that can write to the repository could forge history. This makes tampering visible, not impossible.
- Vague requirements still let the wrong thing through.

## Calls made while writing this up
- Bug fixes and tweaks are not covered. Their single short file mixes the request with the task list.
- Builds already underway have no saved copy. They keep working, and the report says "original not saved".
- Works with any coding agent and any model.

## Not in this version
The tuning skill, and the wider question of which quality checks are mandatory.
