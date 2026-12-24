# Decisions

- kind: assumption — Initiative profile is technical, so the clarify artifact is technical-brief.md, matching the preset.
- kind: assumption — Module paths in Affected Modules (review_policy.py, spec_hash.py, headless*.py, run_state.py) come from CLAUDE.md's description; Tech Design must confirm exact files.
- kind: assumption — A dependency entry with no build-time/runtime classification is treated as runtime (fail safe); the source does not specify this.
- kind: assumption — A verdict missing `files_read` is treated as missing coverage and escalates, for safety.
- kind: assumption — Extreme threshold values are left to Approach, derived from eval data, because the source gives no numbers.
- kind: scope — The 9 hard triggers in R2 are treated as the complete unconditional-escalation list.
