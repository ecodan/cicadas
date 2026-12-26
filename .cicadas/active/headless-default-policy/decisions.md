# Decisions

- kind: assumption — Initiative profile is technical, so the clarify artifact is technical-brief.md, matching the preset.
- kind: assumption — Module paths in Affected Modules (review_policy.py, headless*.py, run_state.py) come from CLAUDE.md's description; Tech Design must confirm exact files.
- kind: assumption — A dependency entry with no build-time/runtime classification is treated as runtime (fail safe); the source does not specify this.
- kind: assumption — A verdict missing `files_read` is treated as missing coverage and escalates under schema 2, for safety.
- kind: assumption — Extreme threshold values are left to Approach, derived from eval data, because the source gives no numbers; numbers in tech-design.md are provisional.
- kind: assumption — Schema 1 policy files merge over the legacy defaults (including their own mode) and schema 2 selects the packaged default, so backward compatibility holds without a data migration.
- kind: assumption — Stale `acceptance` and `acceptance_thresholds` keys in existing policy files are silently ignored (approver round 1), and `acceptance_missing_or_stale` is no longer emitted for any policy.
- kind: assumption — (superseded 2026-12-25: evals are advisory, the checker is evals/headless/advise.py and never fails) The release-bar checker lived at evals/headless/release_bar.py; the exact report fields are confirmed from evals/headless/README.md when the evals-docs partition starts.
- kind: scope — The 9 hard triggers in R2 (ten reason codes, stale and missing verdict being one trigger) are the complete unconditional-escalation list.
- kind: scope — Approver feedback round 1 supersedes R7 and amends R1, R6, R9 and R10 of requirements.md: runtime acceptance is removed, the skill-hash narrowing is dropped, the spec-set hash is kept, and evals become a maintainer release gate with a bar of zero. requirements.md is left as the original source.
- kind: other — Removals are of runtime-only behavior and leftover acceptance keys are ignored, so no stored data changes shape.
