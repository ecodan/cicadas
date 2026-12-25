# Decisions

Record every assumption, scope decision, new dependency, migration and suspected directive here, one entry per line in this form:

    - kind: assumption — what you assumed and why

Kinds: assumption, scope, dependency, migration, directive, other.

A `dependency` entry starts with `build-time:` (used only to build, test or lint; reported as a warning) or `runtime:` (shipped or needed at run time; escalates). With no prefix it counts as runtime:

    - kind: dependency — build-time: ruff for linting Delete these instructions and write `- none` if there is nothing to record.

- none
