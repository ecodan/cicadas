# What each spec section contributes (section ablation, 2026-12-27)

**Provisional.** One judge (Jev), labels not reviewed by a human, and it measures only what an implementing agent would get. It says nothing about value to a human reader.

## How to read it

- Each section was removed on its own from every initiative that has it, and the full spec set was judged again against the same 24 items.
- **Change in delivered** is the change in the share of items an implementer would get, averaged over initiatives. -0.050 means about 1 item in 20 was lost.
- **Noise is about ±0.01.** Removing front matter moves the score by that much, and a repeat run changed 2% of verdicts. Treat anything inside it as zero.
- **No effect does not mean useless.** It means the content is also available elsewhere in the set, or does not bear on the 24 items.
- **Avg words** is over the initiatives that have the section. **Found in** shows how many do.
- PRD and UX come from a single initiative, so their rows are anecdotes.

## Effects do not add up

Removing all 26 sections that showed no measurable effect alone, together (40% of all words), changed delivered by **-0.064** (19 items lost, 2 gained, of 264). The sections back each other up. For comparison, shortening every section to 35% of its length changed Jev's score by -0.061, and to 50% by -0.023. **Tightening the writing loses much less than deleting sections.**

## prd.md (1 initiatives, about 1,256 words)

| section | found in | avg words | change in delivered | items lost / gained | reading |
|---|---|---|---|---|---|
| (front matter and title) | 1/1 | 124 | +0.000 | 1 / 1 of 24 | too few to judge |
| Progress | 1/1 | 39 | -0.083 | 2 / 0 of 24 | too few to judge |
| Executive Summary | 1/1 | 106 | -0.042 | 1 / 0 of 24 | too few to judge |
| Project Classification | 1/1 | 57 | -0.042 | 1 / 0 of 24 | too few to judge |
| Success Criteria | 1/1 | 162 | -0.042 | 1 / 0 of 24 | too few to judge |
| User Journeys | 1/1 | 259 | +0.000 | 1 / 1 of 24 | too few to judge |
| Scope | 1/1 | 132 | -0.042 | 1 / 0 of 24 | too few to judge |
| Functional Requirements | 1/1 | 210 | +0.000 | 0 / 0 of 24 | too few to judge |
| Non-Functional Requirements | 1/1 | 56 | +0.000 | 0 / 0 of 24 | too few to judge |
| Open Questions | 1/1 | 38 | -0.042 | 1 / 0 of 24 | too few to judge |
| Risk Mitigation | 1/1 | 73 | +0.042 | 0 / 1 of 24 | too few to judge |

## ux.md (1 initiatives, about 1,026 words)

| section | found in | avg words | change in delivered | items lost / gained | reading |
|---|---|---|---|---|---|
| (front matter and title) | 1/1 | 126 | -0.042 | 1 / 0 of 24 | too few to judge |
| Progress | 1/1 | 48 | -0.042 | 1 / 0 of 24 | too few to judge |
| Design Goals & Constraints | 1/1 | 76 | -0.042 | 1 / 0 of 24 | too few to judge |
| User Journeys & Touchpoints | 1/1 | 150 | -0.042 | 1 / 0 of 24 | too few to judge |
| Information Architecture | 1/1 | 108 | +0.000 | 1 / 1 of 24 | too few to judge |
| Key User Flows | 1/1 | 106 | -0.042 | 1 / 0 of 24 | too few to judge |
| UI States | 1/1 | 101 | -0.042 | 1 / 0 of 24 | too few to judge |
| Copy & Tone | 1/1 | 136 | -0.042 | 1 / 0 of 24 | too few to judge |
| Visual Design Direction | 1/1 | 38 | -0.042 | 1 / 0 of 24 | too few to judge |
| UX Consistency Patterns | 1/1 | 98 | -0.042 | 1 / 0 of 24 | too few to judge |
| Responsive & Accessibility | 1/1 | 39 | -0.042 | 1 / 0 of 24 | too few to judge |

## technical-brief.md (10 initiatives, about 2,018 words)

| section | found in | avg words | change in delivered | items lost / gained | reading |
|---|---|---|---|---|---|
| (front matter and title) | 10/10 | 164 | +0.000 | 2 / 2 of 240 | no measurable effect |
| Progress | 10/10 | 46 | -0.008 | 3 / 1 of 240 | no measurable effect |
| Problem Statement | 10/10 | 121 | -0.008 | 3 / 1 of 240 | no measurable effect |
| Goals and Non-Goals | 10/10 | 165 | -0.008 | 3 / 1 of 240 | no measurable effect |
| Affected Modules | 10/10 | 131 | +0.008 | 1 / 3 of 240 | no measurable effect |
| Users and Operators Affected | 9/10 | 89 | -0.009 | 2 / 0 of 216 | no measurable effect |
| Success Criteria | 10/10 | 82 | +0.008 | 2 / 4 of 240 | no measurable effect |
| Functional Requirements and Acceptance Criteria | 10/10 | 916 | -0.050 | 14 / 2 of 240 | **carries unique content** |
| Risks and Rollback | 10/10 | 174 | +0.004 | 1 / 2 of 240 | no measurable effect |
| Observability and Testing Expectations | 10/10 | 80 | +0.000 | 3 / 3 of 240 | no measurable effect |
| Open Questions | 9/10 | 66 | -0.019 | 4 / 0 of 216 | some unique content |

## operator-experience.md (10 initiatives, about 1,170 words)

| section | found in | avg words | change in delivered | items lost / gained | reading |
|---|---|---|---|---|---|
| (front matter and title) | 10/10 | 126 | +0.008 | 1 / 3 of 240 | no measurable effect |
| Progress | 10/10 | 31 | -0.008 | 3 / 1 of 240 | no measurable effect |
| Operator Goals and Constraints | 10/10 | 93 | +0.000 | 2 / 2 of 240 | no measurable effect |
| Affected Surfaces | 10/10 | 304 | -0.013 | 5 / 2 of 240 | some unique content |
| Operator Flows | 10/10 | 301 | -0.008 | 3 / 1 of 240 | no measurable effect |
| States and Feedback | 10/10 | 183 | -0.004 | 2 / 1 of 240 | no measurable effect |
| Copy and Message Guidelines | 9/10 | 81 | +0.009 | 1 / 3 of 216 | no measurable effect |
| Accessibility and Readability | 9/10 | 66 | +0.000 | 2 / 2 of 216 | no measurable effect |

## tech-design.md (11 initiatives, about 2,787 words)

| section | found in | avg words | change in delivered | items lost / gained | reading |
|---|---|---|---|---|---|
| (front matter and title) | 11/11 | 169 | -0.011 | 5 / 2 of 264 | some unique content |
| Progress | 11/11 | 50 | -0.004 | 4 / 3 of 264 | no measurable effect |
| Overview & Context | 11/11 | 230 | +0.004 | 2 / 3 of 264 | no measurable effect |
| Tech Stack & Dependencies | 11/11 | 97 | -0.011 | 4 / 1 of 264 | some unique content |
| Project / Module Structure | 11/11 | 137 | -0.019 | 8 / 3 of 264 | some unique content |
| Architecture Decisions (ADRs) | 11/11 | 1,058 | -0.045 | 14 / 2 of 264 | **carries unique content** |
| Data Models | 10/11 | 245 | -0.025 | 8 / 2 of 240 | some unique content |
| API & Interface Design | 10/11 | 458 | -0.054 | 15 / 2 of 240 | **carries unique content** |
| Implementation Patterns & Conventions | 10/11 | 129 | -0.004 | 3 / 2 of 240 | no measurable effect |
| Security & Performance | 10/11 | 141 | -0.004 | 4 / 3 of 240 | no measurable effect |
| Implementation Sequence | 10/11 | 124 | -0.004 | 2 / 1 of 240 | no measurable effect |
| (headings not in the template) | 2/11 | 268 | -0.021 | 1 / 0 of 48 | too few to judge |

## approach.md (11 initiatives, about 1,249 words)

| section | found in | avg words | change in delivered | items lost / gained | reading |
|---|---|---|---|---|---|
| (front matter and title) | 11/11 | 116 | +0.011 | 0 / 3 of 264 | no measurable effect |
| Progress | 1/11 | 27 | +0.000 | 0 / 0 of 24 | too few to judge |
| Strategy | 11/11 | 71 | +0.008 | 1 / 3 of 264 | no measurable effect |
| Partitions (Feature Branches) | 11/11 | 771 | +0.011 | 1 / 4 of 264 | no measurable effect |
| Sequencing | 11/11 | 77 | +0.000 | 1 / 1 of 264 | no measurable effect |
| Migrations & Compat | 9/11 | 58 | +0.000 | 2 / 2 of 216 | no measurable effect |
| Risks & Mitigations | 11/11 | 98 | -0.004 | 2 / 1 of 264 | no measurable effect |
| Alternatives Considered | 9/11 | 82 | +0.000 | 2 / 2 of 216 | no measurable effect |

## tasks.md (11 initiatives, about 1,014 words)

| section | found in | avg words | change in delivered | items lost / gained | reading |
|---|---|---|---|---|---|
| (front matter and title) | 11/11 | 110 | +0.000 | 4 / 4 of 264 | no measurable effect |
| Partitions | 11/11 | 843 | -0.019 | 6 / 1 of 264 | some unique content |
| Initiative Boundary | 11/11 | 61 | +0.004 | 2 / 3 of 264 | no measurable effect |
