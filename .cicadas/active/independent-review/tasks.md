---
summary: "Four partitions: reviewer rules and gate; local findings; cleanup; review command. Separate code and security review for each. One initiative PR to master."
phase: "tasks"
when_to_load:
  - "When selecting the next task or checking partition progress and the PR boundary."
depends_on:
  - "technical-brief.md"
  - "tech-design.md"
  - "approach.md"
modules:
  - "src/cicadas"
  - ".cicadas/archive"
index:
  partition_one: "## Partition: feat/review-rules"
  partition_two: "## Partition: feat/local-findings"
  partition_three: "## Partition: feat/findings-cleanup"
  partition_four: "## Partition: feat/review-command"
  initiative_boundary: "## Initiative Boundary"
next_section: "## Partition: feat/review-rules"
---

# Tasks: independent-review

"Done when" for each partition is its acceptance criteria in `approach.md`. Reviews are by two separate subagents until `cicadas review` exists. Use this repository's scripts. Until partition 2 merges, do not pass `--findings` to `record review`.

## Partition: feat/review-rules

- [x] Add `branch` to review records and `latest_verdicts`, by timestamp; test <!-- id: 1 -->
- [x] Make `open-pr` and `cicadas review` use records, with `review.md` only for builds without them; test each PR kind, lifting and old builds <!-- id: 2 -->
- [x] Make the report (`report_evidence.py`, `report_view.py`) agree with the gate, and `pr_prep` agree on `block`; test <!-- id: 3 -->
- [x] Write the reviewer rules, three modes, security review and commit-then-review in `code-review.md` <!-- id: 4 -->
- [x] Point `SKILL.md`, `implementation.md`, `HEADLESS.md` and the tasks template to it; add text checks, including the word limit and the self-review fallback <!-- id: 5 -->
- [x] Run the full suite <!-- id: 6 -->
- [x] Run lint <!-- id: 7 -->
- [x] Run Code Review <!-- id: 8 -->
- [x] Run Security review <!-- id: 9 -->
- [x] Run Reflect <!-- id: 10 -->

## Partition: feat/local-findings

- [x] Add `ensure_ignore_rules` with the ignore and attribute files, called from every writer; test from a linked worktree <!-- id: 20 -->
- [x] Commit the rule files at kickoff, headless included <!-- id: 21 -->
- [x] Save findings per branch and kind, and read them in the report; test <!-- id: 22 -->
- [x] Exclude findings from the forced headless add; test a run through kickoff with `git ls-files` <!-- id: 23 -->
- [x] Test headless approval in a clone without ignored files, with `consistency-findings.md` still committed and hashed <!-- id: 24 -->
- [x] Run the full suite <!-- id: 25 -->
- [x] Run lint <!-- id: 26 -->
- [x] Run Code Review <!-- id: 27 -->
- [x] Run Security review <!-- id: 28 -->
- [x] Run Reflect <!-- id: 29 -->

## Partition: feat/findings-cleanup

- [x] Save a `cicadas-tuner` baseline outside the repository <!-- id: 40 -->
- [x] Add this repository's rule files, then untrack and delete every match <!-- id: 41 -->
- [x] Remove `findings` from tracked code and security records <!-- id: 42 -->
- [x] Verify the acceptance criteria <!-- id: 43 -->
- [x] Run the full suite <!-- id: 44 -->
- [x] Run Code Review <!-- id: 45 -->
- [x] Run Security review <!-- id: 46 -->

## Partition: feat/review-command

- [x] Spike the Claude Code flags, including a hostile `CLAUDE.md`; stop and tell the Builder if it fails <!-- id: 60 -->
- [x] Add `review_model` and `review_tool`, project over user; test <!-- id: 61 -->
- [x] Ignore a home `.cicadas` without `registry.json` when finding the root; test <!-- id: 62 -->
- [x] Add `init --review-model` and `--review-tool`, and the `kickoff` line; test <!-- id: 63 -->
- [x] Add launch entries: Claude Code, and Codex only if its documentation confirms the flags (Codex left out: not installed here, so a hostile repository could not be tried) <!-- id: 64 -->
- [x] Add `review code` and `review security`, with model fallback, large diffs and time limit; record the commit the reviewer was given; test with a stand-in tool <!-- id: 65 -->
- [x] Make the command the default in the instructions, run in the background, with the `review-model` gate; text checks <!-- id: 66 -->
- [x] Update docs: README and release notes, including untracking old findings <!-- id: 67 -->
- [x] Run one real `cicadas review code` on a named model <!-- id: 68 -->
- [x] Run the full suite <!-- id: 69 -->
- [x] Run lint <!-- id: 70 -->
- [x] Run Code Review with `cicadas review code` <!-- id: 71 -->
- [x] Run Security review with `cicadas review security` <!-- id: 72 -->
- [x] Run Reflect <!-- id: 73 -->

## Initiative Boundary

- [ ] Check requirement alignment with the final check, by a separate agent <!-- id: 90 -->
- [ ] Update canon and archive on the initiative branch (synthesize canon, `archive --type initiative`, `update-index`, commit) before opening the PR <!-- id: 99 -->
- [ ] Open PR: initiative/independent-review -> master and await merge approval before continuing <!-- id: 100 -->
