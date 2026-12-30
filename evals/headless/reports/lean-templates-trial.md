# Current vs lean templates: drafting trial (2026-12-27)

**Provisional.** One draft per initiative per version, labels not reviewed by a human.

## Result

**Corrected 2026-12-27.** The first version of this report said the lean templates had "no loss that holds up". That was wrong: the score it relied on hides dropped requirements.

The lean templates made spec sets **23% shorter** (6,830 to 5,232 words), and **some requirements were dropped or made vaguer**. Do not ship them.

- An item counts as "delivered" if the spec states it *or* a developer could infer it. A requirement that goes from stated to merely guessable therefore costs nothing in that score.
- Counting only what the spec states, both judges scored lean lower on both item sets: Jev 0.917 to 0.886 and 0.909 to 0.879; Sonnet 0.958 to 0.947 and 0.958 to 0.955. The Sonnet drops are small.
- Opus, blind, on the 45 items where Jev saw a change in "delivered": 12 went from stated to something weaker, 10 went the other way. On "delivered", lean lost 6 and gained 8. Gains elsewhere do not make up for a lost requirement.
- The technical briefs went from 95 requirements to 76 across the 11 initiatives. Some were merged or moved to the plan; they were not traced one by one.
- Confirmed by reading, `pr-prep-skill` FR-1: five specific acceptance criteria became two vague ones. The rule that a companion folder Cicadas did not create is left alone is not stated anywhere in the lean set; the only trace is a test task in the plan that says "foreign folder" without saying what should happen. The wheel and install checks moved to the plan.

**What a future trial needs:** check every requirement, acceptance criterion, interface, decision and "must not" one by one, fail the version if any is missing, and have a person read the result. Use averages only as a first screen.

## What changed in the lean version

Word budgets in the technical brief (1,400), operator experience (800), tech design (1,950) and merged plan (1,600); a note to keep every section,
write full sentences and give each decision one sentence of reasoning; no Progress checklists; approach and tasks merged into `tasks.md`.
The exact diff is `lean-templates-trial.patch`. No scripts or rubrics were changed, so **this patch is not shippable as it stands**.

## Observations

- Every template section still appeared in the lean drafts.
- The cut fell short of 30%. The merged plan came out far under its budget (1,092 words, -39% against approach plus tasks) while the other three documents cut only 11 to 21%.
- Lean plans had 290 task checkboxes against 350. Whether that is less duplication or coarser tasks needs a human look.
- All 11 lean plans kept the machine-readable partitions block.
- On Jev's hard items, edge cases (0.95 to 0.88), failures (0.92 to 0.86) and sequencing (1.00 to 0.89) slipped. Opus found no net loss in "delivered", but that is the score that hides dropped detail; it was not broken down by kind.

## Limits

- Technical document set only. PRD and UX were not drafted, so removing Project Classification is untested.
- The drafter and the original labeler are the same model, so both versions score near the ceiling (0.89 to 0.98). The Opus-written hard items did not pull scores down much. The eval can show a large loss, not a subtle one.
- Opus only re-judged items where Jev saw a difference.
- Human readability was not measured.

## Cost

Across all work to date: OpenRouter $0.74; 858 `claude -p` calls, $160 at list prices as reported by the CLI. The 5-hour account limit was hit twice.

## Tables

| document | current avg words | lean avg words | change |
|---|---|---|---|
| technical-brief | 1,562 | 1,283 | -18% |
| operator-experience | 942 | 839 | -11% |
| tech-design | 2,541 | 2,019 | -21% |
| approach+tasks | 1,785 | 1,092 | -39% |
| whole set | 6,830 | 5,232 | -23% |

| items | judge | current delivered | lean delivered | difference (95% CI) | current specified | lean specified |
|---|---|---|---|---|---|---|
| original | Jev | 0.920 | 0.894 | -0.027 (-0.072, +0.011) | 0.917 | 0.886 |
| original | Sonnet | 0.970 | 0.981 | +0.011 (-0.008, +0.034) | 0.958 | 0.947 |
| hard | Jev | 0.932 | 0.894 | -0.038 (-0.061, -0.019) | 0.909 | 0.879 |
| hard | Sonnet | 0.977 | 0.981 | +0.004 (-0.008, +0.015) | 0.958 | 0.955 |

| initiative | current words | lean words | hard items, Jev: current | lean |
|---|---|---|---|---|
| build-report | 6,481 | 5,231 | 1.00 | 0.96 |
| headless-cicadas | 10,712 | 6,224 | 0.88 | 0.88 |
| headless-default-policy | 7,255 | 5,237 | 0.92 | 0.88 |
| multi-harness-support | 6,635 | 5,045 | 0.88 | 0.83 |
| packaging-global-install | 5,520 | 5,080 | 1.00 | 1.00 |
| pr-prep-skill | 7,168 | 5,410 | 0.92 | 0.79 |
| remove-code-graph | 4,328 | 4,335 | 1.00 | 1.00 |
| run-isolation | 6,694 | 4,767 | 0.92 | 0.88 |
| spec-amendments | 7,450 | 5,262 | 0.92 | 0.92 |
| technical-initiative-profiles | 4,836 | 4,830 | 1.00 | 0.96 |
| tuning-skill | 8,052 | 6,135 | 0.83 | 0.75 |

### Hard items by kind (Jev)

| kind | items | current | lean |
|---|---|---|---|
| behavior | 56 | 0.95 | 0.91 |
| design | 35 | 0.91 | 0.94 |
| edge | 56 | 0.95 | 0.88 |
| failure | 36 | 0.92 | 0.86 |
| interface | 43 | 0.91 | 0.88 |
| sequencing | 18 | 1.00 | 0.89 |
| testing | 20 | 0.90 | 0.90 |

jev total usd 0.74
