# open-pr must not report success when no PR was opened

Source: punchlist item 8 (multi-harness-support, 2026-12-26).

## Problem
`src/cicadas/scripts/open_pr.py` runs `gh pr create --base B --head H` with no title or body. Without a terminal, `gh` exits 1 with:
"must provide `--title` and `--body` (or `--fill` or `fill-first` or `--fillverbose`) when not running interactively"
(reproduced 2026-12-25 with `gh` installed and logged in). The script swallows the error, falls through, prints "No PR CLI found (gh, glab)" and returns 0. An agent or a script calling it sees success although nothing was created.

## Goal
`open-pr` works without a terminal, and a failure to open a PR is visible to people and to callers.

## Requirements
1. The `gh` call supplies everything `gh` needs to run without a terminal. A title alone is not enough: it also needs a body or `--fill`.
2. Accept an optional `--title`. Without it, the title comes from the commits. `--body-file` keeps working and wins over filled text.
3. The `glab` path gets the equivalent non-interactive treatment.
4. If an installed CLI fails, show its own error text and exit non-zero. Do not try the next host and do not print manual instructions as if no CLI existed.
5. "No PR CLI found" appears only when neither CLI is installed. That case, and the Bitbucket URL case, keep their current exit code 0. A Bitbucket remote gets the Bitbucket URL even when `gh` or `glab` is installed, since neither can open a PR there.
6. A `--body-file` that does not exist is an error, not silently ignored.
7. The "Next: merge the PR" hint is not printed after a failure. The `pr.opened` event is emitted only on success.

## Done when
Tests using a stub `gh` executable on PATH in a real temporary git repository show: a failing stub gives a non-zero exit with its error text shown, no "No PR CLI found" and no `pr.opened` event; a succeeding stub gives exit 0 and receives the expected arguments; and no CLI gives the manual text and exit 0. The full test suite passes.

## Out of scope
PR description quality and branch readiness checks (punchlist item 3).
