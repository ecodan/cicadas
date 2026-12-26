# Soft-signal thresholds for the default policy

The shipped `default-policy.json` holds a `warn` and an `extreme` limit per signal and build type. A signal past `warn` is recorded as a warning; past `extreme` it escalates. The limits were chosen from the real-agent run `full6` (24 scenarios, drafting and review agents via `claude -p`, before this change), measured on the drafted documents and the reviewer verdicts of the 21 scenarios that reached `drafted`.

| Build type (n) | Assumptions (min-max) | Partitions | Tasks | Reviewer confidence | Build-time deps |
|---|---|---|---|---|---|
| initiative (12) | 3-9 (typical 4-5) | 1-3 | 7-18 | 0.70-0.85 | 0 |
| tweak (5) | 1-2 | 0 | 3 | 0.90-0.95 | 0 |
| bug (4) | 2 | 0 | 4 | 0.80-0.92 | 0 |

Limits (`warn` / `extreme`):

| Signal | initiative | tweak | bug |
|---|---|---|---|
| assumptions | 3 / 15 | 1 / 5 | 1 / 6 |
| confidence (floor) | 0.8 / 0.5 | 0.8 / 0.5 | 0.8 / 0.5 |
| partitions | 5 / 12 | 1 / 2 | 1 / 2 |
| tasks | 40 / 120 | 5 / 15 | 8 / 20 |
| build-time dependencies | 0 / 10 | 0 / 3 | 0 / 3 |

Reasoning:
- Every observed value sits below its `extreme` limit by a wide margin, so a normal run never escalates on a soft signal alone; the only initiative past the old assumption limit of 3 that had no other reason was a routine one (4-5 assumptions), which is what motivated this change.
- A tweak or bug is meant to be small and unambiguous. Its limits are far tighter than an initiative's (5 and 6 assumptions against 15), and the same eight assumptions escalate a tweak but not an initiative. The observed maximum for either is 2.
- The one scenario with 9 assumptions (`20-auto-team-permissions`) also carried a migration and a new dependency; those hard triggers, not the assumption count, are what escalate it.
- The numbers are a judgement from one run of 24 scenarios, not a measured optimum. Operators can change any of them with `headless policy set`.
