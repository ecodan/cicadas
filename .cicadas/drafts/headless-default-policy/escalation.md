# Escalation

Run `2026-12-24T23:45:46Z-dbc6` for `headless-default-policy` needs a decision.

Spec-set hash under review: `sha256:43298a1d9fafae4f350ef715abaea20e43cff78cefa89a4d64cdf5a906dfcb44`

## Reasons

- `reviewer_block`: reviewer verdict is BLOCK or has blocking findings
- `protected_path`: reviewer flagged a protected path
- `migration`: requires a migration
- `too_many_assumptions`: 9 assumptions > 3
- `policy_escalate_all`: policy mode is escalate_all

## Next

Approve with `headless approve headless-default-policy` or write feedback to `feedback/round-N/*.md` and run `headless resume headless-default-policy`.
