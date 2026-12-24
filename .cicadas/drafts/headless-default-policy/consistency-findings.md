# Consistency Findings

## Resolved

- Operator experience named the status/verify key `escalation_reasons` while tech design and approach use `reasons`; operator-experience.md now uses `reasons` with `code`, `detail`, `kind`.
- Tech design listed `command_registry.py` as modified and the brief said to register `policy` there; both now say it is unchanged because `headless` already forwards subcommands and `headless.py` dispatches `policy`.
- Brief open question on where the packaged acceptance record lives is answered by tech design ADR-1 and ADR-4 (`headless/default-policy.json`, excluded from the skill hash).
- Brief open question on concrete extreme thresholds is assigned to tasks 31 and 32 (choose from eval data, then freeze); tech design carries provisional values and says so.
- `policy set` key grammar in operator experience (`assumptions.initiative`) matches the grammar in tech design (`SIGNAL.BUILD_TYPE`).
- Approach partitions 1 and 3 both touch `review_policy.py`; partition 3 depends on partition 1 in the DAG, so no overlap.
- All eleven FRs in the brief are referenced by at least one task.

## Unresolved

- none
