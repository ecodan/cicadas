# Build report, version 2: design

## Why
A maintainer finishing a build needs one page that says what was built, whether to trust it, and what is left for them to do. The first version copies task lines and cannot answer the last two.

## Approaches
- **A. Layout only.** Quick, but thin on testing, review and worktrees.
- **B. Layout and recording (chosen).** Builds save the facts as they happen and the page shows them.
- **C. B plus required checks.** Most useful, but which checks must run belongs to the separate quality-gates work.

## The page, in order
1. Verdict ("ready to merge" or "not ready") and a numbered list of what the reader must do, in plain sentences.
2. What was built: description, the user's flow, links to the pull request and requirements.
3. Build map: the initiative branch, its feature branches, whether each merged, and each worktree as removed, still present (with uncommitted file count) or gone.
4. Can you trust it: tests, coverage of new code and of all code, functional test, code review, security review, requirements check. Findings expand in place.
5. One line for docs and canon. Reflect is not shown.

A check that did not run says "not run", with the reason if one was given. A fact a build never saved says "not recorded". Neither counts as passing.

## Where each fact comes from
| Fact | Source |
|---|---|
| Description | The requirements spec |
| User flow | The user experience spec (`ux.md` or `operator-experience.md`). Left out when a build has none |
| Worktrees | Cicadas records an event when it creates or removes one. The state on disk is checked when the page is written |
| Tests, coverage, functional test | A Cicadas command runs the project's configured command and saves the result with the commit it ran on, in the initiative's active folder, so it is archived with the specs |
| Code review, security review, requirements check | The agent records each one when it runs: kind, separate reviewer or self-review, model, result, findings |

## Constraints and calls
- Works with any coding agent and any language. Test and coverage detail is read from the common JUnit XML, Cobertura XML and LCOV formats. Without them only pass or fail is shown.
- Agent logs are not read. Their format differs between tools, they live outside the project and they may be deleted.
- The reviewer's model is reported by the agent and is labelled that way.
- A test result from an earlier commit than the final code is shown as out of date.
- Worktree records build on the run-isolation change (PR 34), which must merge first.
- The work is added to the build report pull request (PR 33) before it merges.
- Older builds still produce a page.

## Not in this version
Demo walkthrough links, reading agent logs, and requiring any check to run.

## Left to the builder
Command names, file formats for saved records, and visual styling within the layout above.
