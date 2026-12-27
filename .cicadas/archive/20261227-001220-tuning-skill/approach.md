---
summary: "One partition, built test first: collect, inbox, trial, runbook."
phase: "approach"
when_to_load:
  - "When starting the feature branch."
depends_on:
  - "technical-brief.md"
  - "tech-design.md"
modules:
  - "tools/tuner"
index:
  strategy: "## Strategy"
  partitions: "## Partitions (Feature Branches)"
  sequencing: "## Sequencing"
  risks: "## Risks & Mitigations"
next_section: "Strategy"
---

# Approach: tuning-skill

## Strategy

Sequential. The pieces are small and share one command line.

## Partitions (Feature Branches)

### Partition 1: Tuner → `feat/tuner`
**Modules**: `tools/tuner`, `tests`
**Scope**: FR-1 to FR-6.
**Dependencies**: None

#### Artifact Type
cli

#### How to Run
- start: `python3 tools/tuner/tune.py --help`

#### Acceptance Criteria
- [ ] `collect` on a sample project writes facts and leaves the project unchanged.
- [ ] `submit` refuses a finding containing a project name and files a clean one in the main checkout.
- [ ] `trial run` with the wrong count, an identical copy or an unread change exits 1 and starts no agent.
- [ ] A fake-agent trial reports spread, contradictions and lost items.

#### Implementation Steps
1. Measurements.
2. Inbox and privacy checks.
3. Trials.
4. Runbook and docs.

## Sequencing

One partition.

```yaml partitions
- name: feat/tuner
  modules: [tools/tuner, tests]
  depends_on: []
```

## Risks & Mitigations

| Risk | Mitigation |
|------|------------|
| Privacy check is too strict to use | Exempt Cicadas's own vocabulary; refusals name each hit |
