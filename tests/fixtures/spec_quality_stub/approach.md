---
summary: "One partition moves storage to SQLite behind the Storage interface, with the import and the concurrency test."
phase: "approach"
when_to_load:
  - "When starting the storage partition."
depends_on:
  - "technical-brief.md"
modules:
  - "tt storage layer"
index:
  strategy: "## Strategy"
  partitions: "## Partitions (Feature Branches)"
  sequencing: "## Sequencing"
  risks: "## Risks & Mitigations"
next_section: "Strategy"
---

# Approach: Move task storage to SQLite

## Strategy

One partition, built in one pass.

## Partitions (Feature Branches)

### Partition 1: SQLite storage → `feat/sqlite-storage`
**Modules**: `tt storage layer`
**Scope**: The SQLite store, the import and the concurrency test.
**Dependencies**: None

## Sequencing

There is one partition, so there is no order to set.

## Risks & Mitigations

A failed import is handled by keeping the JSON file (see the technical brief).
