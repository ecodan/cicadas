# Consistency Findings

Compared: technical-brief.md, operator-experience.md, tech-design.md, approach.md, tasks.md (and requirements.md as source).

## Resolved

- tech-design.md sketched `package_version()` in `install_skill.py`; approach.md and tasks.md place it in `scripts/utils.py` so the two parallel partitions do not edit the same file. approach.md is authoritative; recorded as an assumption in decisions.md.
- The brief says uninstall removes only stamped installs; symlinks cannot carry a stamp. tech-design ADR-4 and operator-experience define a symlink as owned only when it points at the current source directory; recorded as an assumption.
- The source does not say what `--agent all` does for cursor (which needs `--project`). operator-experience and tech-design both skip it with a note and exit 0 unless `--project` is given; recorded as an assumption.
- Command names, flags, action vocabulary (installed, updated, linked, unchanged, outdated, skipped, removed) and exit codes (0 or 1) agree across the brief, operator-experience and tech-design.
- Every FR in the brief (FR-1 to FR-6) is covered by a partition in approach.md and by tasks in tasks.md; the partition names and DAG in approach.md match the sections in tasks.md.
- The initiative PR target is master in tasks.md, matching the repository default branch.

## Unresolved

- none
