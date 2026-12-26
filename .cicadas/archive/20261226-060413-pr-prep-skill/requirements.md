# PR prep skill

Source: punchlist item 3 (2026-12-25), using the maintainer's existing notes on collecting PR evidence and presenting it to reviewers as method inputs.

## Problem
Nothing robustly checks that a branch is ready before a PR opens. In a real run, commits from other work were on the feature branches and had to be cleaned up by hand.

## Goal
A separate skill, shipped with Cicadas, that an agent runs before `open-pr`. It checks the branch, assembles honest evidence and a well-formed PR description, and ends with READY, READY WITH NOTES or NOT READY.

## Requirements
1. A separate Agent Skill (own `SKILL.md`, passes `validate-skill`) that ships in the Cicadas package. `install-skill` installs, updates, reports and uninstalls it next to the main skill. The mechanism must support further companion skills, because a tuner skill will follow.
2. Branch hygiene, checked by script: commits that do not belong to this work (including `headless(...)` step commits and commits touching another initiative's `.cicadas` folder), merge conflicts with the base, uncommitted files, and leftover conflict markers. The skill proposes a history cleanup and never rewrites history without explicit approval.
3. Gates come from the repository's own CI configuration, project files and agent instructions, not from memory. Record each command, its real result and whether a failure was introduced by the branch or already present at the merge base. A gate that was not run is reported as NOT RUN, never as passed.
4. Coverage of the lines changed by the branch, when the project has a coverage report, with the uncovered lines listed.
5. Cicadas checks: all tasks done, Reflect done, acceptance criteria met one by one, `review.md` verdict present and newer than the last code change, docs and release notes updated. The skill consumes the code review and QA results; it does not perform or invent them. A missing one is a finding.
6. A PR title and description: what changed for users, what was built, what is out of scope, the two or three riskiest places and what breaks if they are wrong, how to try it, and the evidence. The repository's own PR template or convention wins when there is one. The file is ready for `open-pr --title ... --body-file ...`.
7. Optionally, one self-contained HTML page for reviewers made only from the collected evidence, readable offline with no external resources. Decline to make it for a trivial change.
8. Works for `feat/`, `initiative/`, `fix/` and `tweak/` branches, and for a branch with no Cicadas initiative, where it says there was no spec to check against.
9. The Cicadas instructions point to the skill before the steps that open a PR. It is advisory: `open-pr` does not require it.

## Constraints
Neutral about agent harness, model and code host. No company-specific tools, repository profiles or publishing services. Write new text and code for this repository and do not copy the input notes. Python standard library only. Running it sequentially with one agent must always work.

## Done when
`install-skill` places both skills and `--uninstall` removes both, covered by tests. Script tests on real git repositories cover foreign commits, conflicts with the base, a stale or missing review verdict and changed-line coverage. A dry run on a real branch of this repository produces a verdict and a description. The full test suite passes.

## Out of scope
Opening or merging the PR. Performing the code review or QA. Defining the QA phase (punchlist item 2). Video walkthroughs. The session-log tuner skill (punchlist item 4).
