
---
summary: "{One tight paragraph summarizing the execution plan, current partition focus, and the most important delivery checkpoints. Keep it compact enough to drive next-task selection.}"
phase: "tasks"
when_to_load:
  - "When selecting the next implementation task or reviewing completion state."
  - "When checking partition progress, PR boundaries, or execution sequencing."
depends_on:
  - "prd.md"
  - "ux.md"
  - "tech-design.md"
  - "approach.md"
modules:
  - "{Primary files, modules, or packages targeted by these tasks}"
index:
  partition_one: "## Partition: feat/{branch-name-1}"
  partition_two: "## Partition: feat/{branch-name-2}"
  initiative_boundary: "## Initiative Boundary"
next_section: "## Partition: feat/{branch-name-1}"
---

# Tasks: {Initiative Name}

<!-- Add one section per partition defined in approach.md. -->
<!-- Use the format shown below for task lines, with unique numeric ids. -->
<!-- Cite every requirement ID (e.g. FR-1.1 from prd.md, FR-n from technical-brief.md) in the task that delivers it. -->
<!-- Requirement IDs in fenced code blocks do not count. -->
<!-- Give each gate its own task line, starting with the action, e.g. "Run the full suite", "Run lint", "Run Code Review". -->
<!-- Code Review and Security review each go to their own agent: see emergence/code-review.md. -->
<!-- Inject Open PR tasks only at the lifecycle boundaries configured for this initiative. -->

## Partition: feat/{branch-name-1}

- [ ] {First concrete, testable task for this partition} <!-- id: 1 -->
- [ ] {Next task for this partition} <!-- id: 2 -->
<!-- Optional: inject a feature-boundary PR task here only when lifecycle.json enables feature PRs. -->

## Partition: feat/{branch-name-2}

- [ ] {First concrete, testable task for this partition} <!-- id: 10 -->
- [ ] {Next task for this partition} <!-- id: 11 -->

## Initiative Boundary

- [ ] Update canon and archive on the initiative branch (synthesize canon, `archive --type initiative`, `update-index`, commit) before opening the PR <!-- id: 99 -->
- [ ] Open PR: initiative/{initiative-name} -> main and await merge approval before continuing <!-- id: 100 -->
