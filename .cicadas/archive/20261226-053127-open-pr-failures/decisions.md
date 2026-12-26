# Decisions

- kind: other — The glab flags come from the current GitLab documentation (checked by the reviewer); glab is not installed here, so the call is tested against a stub only.
- kind: other — glab runs with `--push=false` so that, as with gh, open-pr never pushes a branch.
- kind: other — Without `--title`, the title is whatever `gh --fill` or `glab --fill` derives from the commits; Cicadas adds no title logic of its own.
