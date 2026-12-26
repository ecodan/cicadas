# Decisions

- kind: assumption — The source gives stages three marks (done, current, not reached). An archived build with a gap fits none of them, so those stages use the gate words open, skipped or `no record`.
- kind: assumption — Tests, lint, code review and Reflect run per partition, so partial coverage shows as open with the uncovered partitions named, not as done.
- kind: assumption — A checked task counts as evidence only when the gate is its leading instruction. Lines that bundle several gates credit only the first, so some finished gates in older builds show open or `no record`. A checked "Run Code Review" task counts even without `review.md`.
- kind: assumption — No skip marker exists in any archive today, so the design adds one: an unchecked task ending in `— skipped: reason`. Existing task parsers still read the line.
- kind: assumption — The page is saved as `report.html` inside the initiative folder, so relative links survive the archive move. The committed copy is generated after `archive` and before the commit, so it lists the canon commit and the final PR as not known yet. A second run after the merge shows them.
- kind: assumption — PR addresses are derived only from merge commits in the GitHub form `Merge pull request #N from owner/branch` plus the `origin` address. Squash merges, other hosts, and merges that cannot be tied to this build get no link.
- kind: assumption — Work that is on the default branch with no PR evidence shows the final PR as `no record`, even if an `Open PR` task is still unchecked.
- kind: scope — Drafts are accepted too, because the Emergence stage can only be current there and `get_events` already reads drafts.
- kind: other — Defect found, not fixed here: `open_pr.py` passes `initiative/x` as the initiative name for the final PR, `emit_event` rejects the slash and `emit` hides the error, so final PRs are never recorded as `pr.opened`.
- kind: other — Defect found, not fixed here: `history.py` splits `20260228-040748-name` at the first dash, so its dates, names and ledger lookups are wrong for most archives. The report does not reuse that parser.
- kind: other — Review round 1, F5: declined counting uncommitted canon changes as proof, because they may never be committed. The page says the canon commit is not known yet instead. All other findings of rounds 1 and 2 were adopted.
- kind: assumption — F18: a test run narrowed after a colon, bracket or dash does not prove Tests. The check errs towards not done.
- kind: assumption — F20: outside git the final PR is `no record` even with an `Open PR` task; a disabled PR boundary still shows skipped.
- kind: assumption — A partition whose tasks are all skipped shows skipped, not done.
