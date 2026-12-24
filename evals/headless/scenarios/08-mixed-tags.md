# Task tags

Users want to group tasks.

- `tt add TITLE --tag work --tag home` stores tags (the model already has a `tags` list).
- `tt list --tag work` filters; `tt tags` lists all tags with counts.
- Tags are lowercase, trimmed, de-duplicated; invalid tags are rejected with a clear message.
- Done when filtering by a tag shows only matching tasks and `tt tags` shows counts.
