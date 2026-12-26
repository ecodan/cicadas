# Decisions

- kind: assumption — Initiative profile is technical, so the clarify artifact is technical-brief.md, matching the preset.
- kind: assumption — Module paths in Affected Modules (review_policy.py, spec_hash.py, headless*.py, run_state.py) come from CLAUDE.md's description; Tech Design must confirm exact files.
- kind: assumption — A dependency entry with no build-time/runtime classification is treated as runtime (fail safe); the source does not specify this.
- kind: assumption — A verdict missing `files_read` is treated as missing coverage and escalates, for safety.
- kind: assumption — Extreme threshold values are left to Approach, derived from eval data, because the source gives no numbers.
- kind: assumption — Schema 1 policy files keep the legacy evaluation path and schema 2 selects the new model, so backward compatibility holds without a data migration.
- kind: assumption — protected_paths, approvers and the sampling salt are excluded from the schema 2 policy hash because they can only add escalations or restrict approvers.
- kind: assumption — The packaged default-policy.json is excluded from the skill hash because it holds the acceptance record.
- kind: assumption — Threshold numbers in tech-design.md are provisional starting points to be fixed from eval data in the evals-docs partition.
- kind: scope — The 9 hard triggers in R2 are treated as the complete unconditional-escalation list.
