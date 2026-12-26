# Consistency Findings

All five documents (`technical-brief.md`, `operator-experience.md`, `tech-design.md`, `approach.md`, `tasks.md`) were compared with the source, with each other and with the current code.

## Resolved

- Review age (brief FR-5, design ADR-7): the design did not cover a `review.md` inherited from the base branch. It is now stale, and the brief and approach say so.
- Review scope (design vs `emergence/code-review.md`): each partition overwrites the same `review.md`, so an initiative branch could look fully reviewed. A note now appears when the heading names another branch.
- Outdated evidence (brief FR-6, design verdict table): a gate result from an older commit could have dropped out silently. It now blocks until run again.
- Foreign folders (brief FR-2 vs FR-8): the rule had no meaning on a branch without an initiative. It is a note there.
- Coverage (brief FR-4 vs design): the design now states what happens when no changed file matches the report.
- Doctor (brief FR-1 vs design ADR-4): the design now says how a companion is compared when its source is absent.
- Order of partitions (design sequence, approach, tasks): all three put the companion before the installer. Module scopes do not overlap.
- Coverage of requirements: FR-1 to FR-9 each map to tasks; every source requirement maps to one of them.

## Unresolved

- none
