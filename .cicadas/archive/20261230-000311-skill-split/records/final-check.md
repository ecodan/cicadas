# Final check (Cicadas operation), initiative skill-split at 11f8a21

Run by a separate agent with a fresh context, following emergence/final-check.md. Result: 8 of 16 requirements met; the rest are differences from the request, listed below.

Not met as written:
- The pilot gate (tech-design layer 5, D8). The pilot ran and failed its preset gate, in the original and corrected scoring. The owner chose to go ahead. Partition 3 merged without a passing pilot.
- The packaging test did not require operations/ and reference/ in the wheel. Fixed in 884e3b9 (test_packaging.py now requires operations/feature.md and reference/cli.md).
- The rule-anchor manifest and checker were removed in e3790d9 (approved change; replaced by tests/test_skill_contract.py, which checks the core size, guardrails 1 to 10, pointers, the routing table, gate markers and the Cursor bundle).

Partly met:
- Core section order differs from FR-2: the guardrails come after the branch model and routing.
- The contract test checks the guardrails and the Override only, not the autonomy table or the one-line hard stops.
- Gate markers: tasks-present and untrusted-input are in the core; no-proceed-without-approval is in operations/start.md (D6 said three markers stay in the core).
- Token script: measure.py was removed in ec97d4d; records/measurements.txt holds its last output.
- The Override is an owner decision that makes defaults overridable. It is recorded in reworded-rules.md, not as an amendment of prd.md or tech-design.md.

Differences from the request, recorded or to record:
- Amendment A1 (tech-design) records the checker removal; its approved-by is the building agent, not the owner.
- C1 was approved as signalboard.py and shipped as cicadas.py signal (reworded-rules.md).
- C2 was approved as "passed or skipped with a reason" and shipped as "must pass" (stricter).
- Front matter has only summary and read_when, not the rules field from tech-design line 49.
- implementation.md's pointer names operations/feature.md; this is not in reworded-rules.md.
- Reviews of afe9cef and later commits: the reviews above are the only ones for the final state.
- Stale figures in tech-design (core 9,300 characters) and pilot-plan.md (8,562); actual 10,440 with the Override.
