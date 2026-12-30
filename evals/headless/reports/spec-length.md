# Spec length and rigor against labeled outcomes (2026-12-27)

**Status: provisional. No human reviewed the labels or hand-labeled a sample, so neither judge is validated.**

## Conclusions

1. **There is a curve with a knee.** Cutting the existing spec sets to about half their length cost little or nothing. Loss starts around one third and is steep below one fifth.
2. **In absolute terms the knee is about 2,000 to 3,000 words for a whole initiative spec set.** Above that, 90 to 97% of what the full set delivered was kept. At 1,000 to 2,000 words it was 80% (Jev) to 92% (Sonnet). Under 1,000 it was 37 to 75%. The sets average about 8,200 words. The bands hold few cells (3 to 12) and mix initiatives of different sizes.
3. **The planned 30% cut is on the flat part.** A 50% cut also looks tolerable, with less margin: on the 4 held-out initiatives Jev already showed -0.05 at 56-59% length.
4. **Rigor matters more than length for design and interface items.** The request alone delivers almost none of the design decisions (Jev 0.04, Sonnet 0.16) and few interface details (0.15, 0.41). It delivers much of the behavior and testing items (Jev 0.6, Sonnet 0.83-0.86). Design is also what Jev loses first (0.61 full, 0.49 at one third).
5. **The documents are not equal.** Removing tech design cost the most (-0.14), then the technical brief (-0.09). Removing approach (-0.01), tasks (-0.02) or operator experience (-0.02) barely moved the score, so their content is mostly restated elsewhere or does not bear on these items. This says nothing about their workflow role (partitions, task tracking). PRD and UX appear in only one initiative here, so nothing can be concluded about them.
6. **Specs drafted short held up too.** Freshly drafted specs at full and one-third length scored the same (Jev 0.96 and 0.95). At one sixth they fell to 0.80 (Sonnet 0.94).

## What I would do

- Aim the template and instruction changes at **half** the current length, and treat about 2,500 words for the whole set as a floor, not a target.
- Cut restatement between documents first (approach, tasks, operator experience against tech design and brief).
- Protect design decisions, interfaces and edge cases. Ask for them explicitly, because they are the weakest even at full length.
- Do not set a per-document word limit from this run: per-document compression was not isolated from the rest of the set.

## Method

- **Corpus:** 11 archived initiatives (requirements plus specs; `original/` used where present). 4 held out (`common.HELD_OUT`).
- **Labels:** Claude Sonnet 5.6 wrote 24 items per initiative from the request and the pre-build code, never from a spec (264 items).
- **Ladder:** Sonnet compressed each document to about 75, 50, 35, 20 and 10%. Actual sizes are in the `words` column.
- **Judges:** Jev (`typesafe/jev-1.16` through OpenRouter) on all 198 cells, run through Gavel. Claude Sonnet as a second judge on 121 cells. "Delivered" means `specified` or `inferable`.
- **Controls:** another initiative's specs, request only, plan documents removed, one document removed, and six stated facts deleted per initiative.

## How far to trust it

- **Controls behaved.** Wrong specs scored 0.03. On the deleted items Jev fell from 0.98 to 0.17 and Sonnet from 0.98 to 0.42. Sonnet therefore credits missing facts often, so its flatter curve is probably optimistic and the knee is likelier where Jev puts it.
- **Judge agreement:** 82% of verdicts matched between Jev and Sonnet. On a blind Opus 5.6 sample of 80, Opus matched both in 38 of 40 agreed cases; in 40 disputed cases it matched Sonnet 23 times and Jev 17. Weighted, that is roughly 85% (Jev) and 88% (Sonnet) agreement with Opus, which is not a human.
- **Jev repeatability:** 6 of 264 verdicts changed on a second pass.
- **Compression is not drafting.** A model shortening a finished spec picks what to keep with hindsight. The drafted-short check agrees, but see the next point.
- **Drafted scores cannot be compared with the archived specs.** The same model wrote the labels and the drafts from the same inputs, so the drafts cover the items by construction (0.96 against 0.72). Only the comparison between draft budgets is meaningful.
- **Full specs deliver only 0.72 (Jev) / 0.83 (Sonnet).** Some misses are probably real gaps and some are labels that differ from what was later decided. I did not sort one from the other.
- **One compression replicate**, so compression noise is unmeasured. Intervals are bootstrap over 11 initiatives only.
- **No build was run.** "Delivered" is a judge's prediction about an implementer.
- Deleted-fact passages that the model did not quote exactly were left in place (about 70 passages), which weakens that control slightly.

## Not done

- Decision points and outcomes not approved by the Builder; no hand labels.
- No second drafter model, and no quote check for Jev (it returns no explanations).
- Templates, emergence files and rubrics unchanged.

## Cost and runs

OpenRouter (Jev): $0.18, against a $10 cap. Claude: 669 `claude -p` calls, reported by the CLI as $84 at list prices; they ran on the logged-in Claude account and hit its 5-hour limit once. Gavel cells: 198. Reproduce with the steps in `evals/spec-length/README.md`.

## Tables


### Length ladder, all

| version | words | judge | n | delivered | specified | change vs full (95% CI) | full-spec items kept |
|---|---|---|---|---|---|---|---|
| r100 | 1.00 | jev | 11 | 0.716 | 0.693 | +0.000 (+0.000, +0.000) | 1.000 |
| r100 | 1.00 | sonnet | 11 | 0.833 | 0.720 | +0.000 (+0.000, +0.000) | 1.000 |
| r75 | 0.78 | jev | 11 | 0.701 | 0.678 | -0.015 (-0.038, +0.011) | 0.949 |
| r75 | 0.78 | sonnet | 11 | 0.830 | 0.723 | -0.004 (-0.030, +0.023) | 0.976 |
| r50 | 0.56 | jev | 11 | 0.693 | 0.663 | -0.023 (-0.045, +0.000) | 0.937 |
| r50 | 0.56 | sonnet | 11 | 0.833 | 0.712 | +0.000 (-0.019, +0.019) | 0.981 |
| r35 | 0.37 | jev | 11 | 0.655 | 0.621 | -0.061 (-0.087, -0.034) | 0.890 |
| r35 | 0.37 | sonnet | 11 | 0.818 | 0.701 | -0.015 (-0.038, +0.011) | 0.956 |
| r20 | 0.20 | jev | 11 | 0.580 | 0.538 | -0.136 (-0.208, -0.068) | 0.767 |
| r20 | 0.20 | sonnet | 11 | 0.788 | 0.629 | -0.045 (-0.106, +0.011) | 0.910 |
| r10 | 0.10 | jev | 11 | 0.333 | 0.269 | -0.383 (-0.481, -0.284) | 0.462 |
| r10 | 0.10 | sonnet | 11 | 0.580 | 0.417 | -0.254 (-0.386, -0.140) | 0.681 |

### Length ladder, development

| version | words | judge | n | delivered | specified | change vs full (95% CI) | full-spec items kept |
|---|---|---|---|---|---|---|---|
| r100 | 1.00 | jev | 7 | 0.714 | 0.679 | +0.000 (+0.000, +0.000) | 1.000 |
| r100 | 1.00 | sonnet | 7 | 0.839 | 0.720 | +0.000 (+0.000, +0.000) | 1.000 |
| r75 | 0.77 | jev | 7 | 0.708 | 0.673 | -0.006 (-0.030, +0.030) | 0.962 |
| r75 | 0.77 | sonnet | 7 | 0.851 | 0.738 | +0.012 (-0.012, +0.030) | 0.989 |
| r50 | 0.54 | jev | 7 | 0.708 | 0.661 | -0.006 (-0.030, +0.018) | 0.950 |
| r50 | 0.54 | sonnet | 7 | 0.845 | 0.714 | +0.006 (-0.012, +0.024) | 0.989 |
| r35 | 0.36 | jev | 7 | 0.673 | 0.619 | -0.042 (-0.071, -0.012) | 0.913 |
| r35 | 0.36 | sonnet | 7 | 0.827 | 0.696 | -0.012 (-0.048, +0.024) | 0.956 |
| r20 | 0.20 | jev | 7 | 0.631 | 0.571 | -0.083 (-0.155, -0.018) | 0.830 |
| r20 | 0.20 | sonnet | 7 | 0.827 | 0.637 | -0.012 (-0.089, +0.042) | 0.949 |
| r10 | 0.10 | jev | 7 | 0.387 | 0.298 | -0.327 (-0.417, -0.226) | 0.531 |
| r10 | 0.10 | sonnet | 7 | 0.637 | 0.458 | -0.202 (-0.339, -0.107) | 0.734 |

### Length ladder, held out

| version | words | judge | n | delivered | specified | change vs full (95% CI) | full-spec items kept |
|---|---|---|---|---|---|---|---|
| r100 | 1.00 | jev | 4 | 0.719 | 0.719 | +0.000 (+0.000, +0.000) | 1.000 |
| r100 | 1.00 | sonnet | 4 | 0.823 | 0.719 | +0.000 (+0.000, +0.000) | 1.000 |
| r75 | 0.79 | jev | 4 | 0.688 | 0.688 | -0.031 (-0.073, +0.021) | 0.925 |
| r75 | 0.79 | sonnet | 4 | 0.792 | 0.698 | -0.031 (-0.083, +0.021) | 0.952 |
| r50 | 0.59 | jev | 4 | 0.667 | 0.667 | -0.052 (-0.083, -0.021) | 0.913 |
| r50 | 0.59 | sonnet | 4 | 0.812 | 0.708 | -0.010 (-0.042, +0.021) | 0.966 |
| r35 | 0.38 | jev | 4 | 0.625 | 0.625 | -0.094 (-0.125, -0.062) | 0.851 |
| r35 | 0.38 | sonnet | 4 | 0.802 | 0.708 | -0.021 (-0.042, +0.021) | 0.954 |
| r20 | 0.20 | jev | 4 | 0.490 | 0.479 | -0.229 (-0.323, -0.146) | 0.658 |
| r20 | 0.20 | sonnet | 4 | 0.719 | 0.615 | -0.104 (-0.208, +0.000) | 0.843 |
| r10 | 0.10 | jev | 4 | 0.240 | 0.219 | -0.479 (-0.646, -0.281) | 0.341 |
| r10 | 0.10 | sonnet | 4 | 0.479 | 0.344 | -0.344 (-0.594, -0.104) | 0.589 |

### Controls

| version | words | judge | n | delivered | specified | change vs full (95% CI) | full-spec items kept |
|---|---|---|---|---|---|---|---|
| r100 | 1.00 | jev | 11 | 0.716 | 0.693 | +0.000 (+0.000, +0.000) | 1.000 |
| r100 | 1.00 | sonnet | 11 | 0.833 | 0.720 | +0.000 (+0.000, +0.000) | 1.000 |
| reqonly | 0.13 | jev | 11 | 0.348 | 0.307 | -0.367 (-0.504, -0.235) | 0.415 |
| reqonly | 0.13 | sonnet | 11 | 0.553 | 0.345 | -0.280 (-0.379, -0.182) | 0.608 |
| wrong | 1.21 | jev | 11 | 0.030 | 0.030 | -0.686 (-0.788, -0.572) | 0.034 |
| no-plan | 0.74 | jev | 11 | 0.705 | 0.659 | -0.011 (-0.027, +0.004) | 0.952 |
| deleted | 0.81 | jev | 11 | 0.451 | 0.409 | -0.265 (-0.314, -0.220) | 0.591 |
| deleted | 0.81 | sonnet | 11 | 0.689 | 0.511 | -0.144 (-0.201, -0.091) | 0.787 |

### Drafted at a word budget

| version | words | judge | n | delivered | specified | change vs full (95% CI) | full-spec items kept |
|---|---|---|---|---|---|---|---|
| d100 | 0.82 | jev | 11 | 0.958 | 0.958 | +0.242 (+0.152, +0.348) | 0.979 |
| d100 | 0.82 | sonnet | 11 | 0.989 | 0.973 | +0.155 (+0.068, +0.254) | 0.996 |
| d35 | 0.35 | jev | 11 | 0.951 | 0.951 | +0.235 (+0.144, +0.337) | 0.970 |
| d35 | 0.35 | sonnet | 11 | 0.981 | 0.955 | +0.148 (+0.064, +0.246) | 0.996 |
| d15 | 0.16 | jev | 11 | 0.795 | 0.780 | +0.080 (-0.034, +0.216) | 0.866 |
| d15 | 0.16 | sonnet | 11 | 0.939 | 0.871 | +0.106 (+0.011, +0.220) | 0.951 |

### By item kind (share delivered)


jev

| kind | items | r100 | r75 | r50 | r35 | r20 | r10 | reqonly |
|---|---|---|---|---|---|---|---|---|
| behavior | 75 | 0.81 | 0.81 | 0.81 | 0.79 | 0.68 | 0.45 | 0.61 |
| design | 51 | 0.61 | 0.59 | 0.53 | 0.49 | 0.37 | 0.16 | 0.04 |
| edge | 42 | 0.62 | 0.57 | 0.57 | 0.60 | 0.57 | 0.31 | 0.19 |
| failure | 25 | 0.72 | 0.80 | 0.84 | 0.72 | 0.60 | 0.48 | 0.40 |
| interface | 34 | 0.74 | 0.71 | 0.71 | 0.65 | 0.56 | 0.29 | 0.15 |
| sequencing | 16 | 0.75 | 0.69 | 0.69 | 0.62 | 0.62 | 0.25 | 0.56 |
| testing | 21 | 0.76 | 0.71 | 0.71 | 0.67 | 0.71 | 0.33 | 0.57 |

sonnet

| kind | items | r100 | r75 | r50 | r35 | r20 | r10 | reqonly |
|---|---|---|---|---|---|---|---|---|
| behavior | 75 | 0.87 | 0.89 | 0.89 | 0.89 | 0.85 | 0.65 | 0.83 |
| design | 51 | 0.75 | 0.69 | 0.73 | 0.71 | 0.67 | 0.53 | 0.16 |
| edge | 42 | 0.76 | 0.76 | 0.79 | 0.76 | 0.74 | 0.48 | 0.38 |
| failure | 25 | 0.92 | 0.92 | 0.92 | 0.88 | 0.84 | 0.72 | 0.68 |
| interface | 34 | 0.85 | 0.88 | 0.82 | 0.82 | 0.74 | 0.41 | 0.41 |
| sequencing | 16 | 0.94 | 0.88 | 0.88 | 0.88 | 0.94 | 0.62 | 0.69 |
| testing | 21 | 0.86 | 0.86 | 0.86 | 0.81 | 0.86 | 0.71 | 0.86 |

### Dropping one document (Jev)

| document | n | its share of words | change in delivered | change in specified | kinds hit hardest |
|---|---|---|---|---|---|
| prd | 1 | 0.29 | -0.083 | -0.083 | sequencing -1.00, interface -0.33 |
| ux | 1 | 0.24 | -0.083 | -0.083 | sequencing -1.00, behavior -0.14 |
| technical-brief | 10 | 0.25 | -0.087 | -0.096 | sequencing -0.13, behavior -0.12 |
| operator-experience | 10 | 0.14 | -0.021 | -0.029 | interface -0.10, edge -0.03 |
| tech-design | 11 | 0.34 | -0.140 | -0.152 | interface -0.29, design -0.25 |
| approach | 11 | 0.14 | -0.008 | -0.015 | sequencing -0.06, interface -0.03 |
| tasks | 11 | 0.12 | -0.019 | -0.042 | testing -0.10, sequencing -0.06 |

### Deleted-fact control (only the items whose passages were removed)

- jev: delivered 0.98 -> 0.17; specified 0.97 -> 0.11
- sonnet: delivered 0.98 -> 0.42; specified 0.98 -> 0.17

### Per initiative (delivered, Jev / Sonnet)

| initiative | words | held out | r100 | r75 | r50 | r35 | r20 | r10 | reqonly |
|---|---|---|---|---|---|---|---|---|---|
| build-report | 8073 |  | 0.88/0.96 | 0.83/1.00 | 0.83/0.96 | 0.88/0.96 | 0.79/1.00 | 0.46/0.71 | 0.21/0.46 |
| headless-cicadas | 21139 | yes | 0.75/0.83 | 0.71/0.75 | 0.71/0.79 | 0.71/0.79 | 0.58/0.71 | 0.29/0.58 | 0.50/0.42 |
| headless-default-policy | 10169 |  | 0.42/0.54 | 0.42/0.50 | 0.42/0.50 | 0.42/0.50 | 0.42/0.50 | 0.33/0.42 | 0.29/0.50 |
| multi-harness-support | 10394 |  | 0.62/0.75 | 0.58/0.75 | 0.58/0.75 | 0.54/0.75 | 0.46/0.75 | 0.33/0.62 | 0.21/0.54 |
| packaging-global-install | 7366 |  | 0.92/0.88 | 0.88/0.92 | 0.92/0.92 | 0.92/0.96 | 0.88/0.96 | 0.62/0.83 | 0.29/0.62 |
| pr-prep-skill | 7926 | yes | 0.92/1.00 | 0.88/1.00 | 0.83/0.96 | 0.79/0.96 | 0.67/0.92 | 0.29/0.58 | 0.17/0.50 |
| remove-code-graph | 3778 |  | 0.83/0.92 | 0.83/0.96 | 0.88/0.96 | 0.79/0.88 | 0.88/0.96 | 0.50/0.79 | 0.83/0.92 |
| run-isolation | 8111 |  | 0.75/0.96 | 0.75/0.96 | 0.71/0.96 | 0.67/0.96 | 0.67/0.96 | 0.42/0.79 | 0.29/0.50 |
| spec-amendments | 5510 | yes | 0.79/0.92 | 0.83/0.83 | 0.79/0.92 | 0.71/0.88 | 0.42/0.67 | 0.12/0.21 | 0.58/0.67 |
| technical-initiative-profiles | 4276 | yes | 0.42/0.54 | 0.33/0.58 | 0.33/0.58 | 0.29/0.58 | 0.29/0.58 | 0.25/0.54 | 0.17/0.38 |
| tuning-skill | 3139 |  | 0.58/0.88 | 0.67/0.88 | 0.62/0.88 | 0.50/0.79 | 0.33/0.67 | 0.04/0.29 | 0.29/0.58 |
