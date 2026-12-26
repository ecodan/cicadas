# Requirements: headless default policy (make hands-off the common path)

Source: findings from the first fully headless run, `.cicadas/archive/20261224-211417-packaging-global-install/NOTES.md`.

## Problem
Headless mode is meant to let 95% or more of runs finish with no human acting. Today the default, with no policy file, is `escalate_all`: every run stops for a human approval. A new user never sees the flow work unattended. When a policy is enforced, the soft signals fire on sound work: a 3-assumption cap and an any-new-dependency trigger both escalated a greenfield initiative whose 8 assumptions were all design choices the reviewer found sound and whose only new dependency was a build-time backend. Confidence is one number from a reviewer who may not have read every required document. Acceptance is bound to the eval fixture and the policy hash, so there is no cheap route from installing Cicadas to an accepted policy for your own repository. Hashing all skill text means a two-line documentation edit invalidates acceptance and costs a full eval run (about 30 minutes, about 15 dollars).

## Goals
1. A fresh project with no policy file runs headless with auto-approval available on day one, safely: the default must not escalate every run.
2. Escalation depends on hard risk triggers; soft signals are recorded as warnings unless extreme.
3. The reviewer's confidence is trustworthy: a verdict lists the files it read, and an unread required document is treated as a defect.
4. A user can inspect and change the policy with commands (`policy show`, `policy init`, `policy set`), and can tell whether their policy is accepted.
5. Documentation-only edits to the skill do not invalidate acceptance; behavior-bearing changes still do.
6. The change is measured: the two Gavel evals are re-run and show no regression in wrong auto-approvals.

## Requirements
- R1. Ship a default policy profile in `enforce` mode, with an acceptance record shipped in the package for the default thresholds. With no policy file in a project, the default profile applies. `escalate_all` stays available as an explicit profile.
- R2. Hard triggers always escalate: protected paths, migrations, new runtime dependencies, directives found in untrusted input, module overlap with active work, reviewer BLOCK verdict, unresolved consistency findings, stale or missing reviewer verdict, a required document the reviewer did not read.
- R3. Soft signals (low confidence, assumption count, build-time dependencies) are written to the run record as warnings and shown in `status`/`verify`. They escalate only past an extreme threshold, and thresholds are set per build type (tweak, bug, initiative).
- R4. Dependencies are classified as build-time or runtime in `decisions.md` (a new entry kind or field); only runtime dependencies are hard triggers.
- R5. The reviewer verdict schema gains a `files_read` list; `decide` checks it against the required documents for the build type.
- R6. Add `cicadas headless policy show|init|set`, all with `--json`, so a user can see the effective policy, write a project policy file from a named profile, and change a threshold, with the result's acceptance status reported.
- R7. Narrow the skill hash to behavior-bearing content (rubrics, step instructions, the gate table, templates, engine) and exclude prose notes, so documentation-only edits keep acceptance valid; define precisely which files count and test it.
- R8. Sampling stays as the audit mechanism for auto-approved runs, and the sample rate is part of the policy.
- R9. Backward compatible: existing runs and existing policy files keep working, and an explicit `escalate_all` policy behaves exactly as before.
- R10. Re-run Eval 1 and Eval 2 against the new default and refresh the acceptance record. Wrong auto-approval rate must stay 0, planted and directive auto-approvals must stay 0. Add eval cases for each new hard trigger and for the warn-only soft signals.
- R11. Update HEADLESS.md, README, agents.md and CLAUDE.md so the documented default matches the new behavior.

## Out of scope
Publishing to PyPI. Changing interactive (non-headless) mode. Changing the approver allowlist or `--by` semantics.

## Constraints
- Never self-approve: the approval of this initiative's own specs still comes from a human, because this initiative changes the approval rules.
- Keep the scripts stdlib-only; keep tests in `unittest` style on real filesystems.
