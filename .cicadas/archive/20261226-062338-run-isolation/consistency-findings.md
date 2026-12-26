# Consistency Findings

Compared again after feedback round 2: `requirements.md`, `technical-brief.md`, `operator-experience.md`, `tech-design.md`, `approach.md`, `tasks.md`, `decisions.md`.

## Resolved

- Brief and tech design: old runs must be finishable without new commits on the person's branch. They are copied into a workspace (ADR-6), recorded as a migration.
- Tech design and approach: shared changes to `utils.py`, `kickoff.py` and `branch.py`, including `default_ref`, are in partition 1 with `has_landed`. No two partitions share a file.
- Tech design and requirements: every document uses `has_landed` for "merged" and `default_ref()` as the default merge ref. The default branch's name is a separate value for the guard (ADR-3, ADR-9).
- Tech design and `HEADLESS.md`: overlap with active work still always escalates, and so does a registry that cannot be read (ADR-8).
- Requirements and tech design: the stricter removal rule for ignored files contradicted source 4 and 8. It is gone.
- Decisions and brief: both now say that `commit=false` changes only in the overlap check.
- Tech design and tests: the eval tools assume run files stay in the starting checkout. They are in partition 3 (task 45).
- Requirements and brief: all nine source requirements map to FR-1 to FR-7, and every FR has tasks.

## Unresolved

- none
