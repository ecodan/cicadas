---
summary: "Store tasks in SQLite behind the existing Storage interface, using the standard library sqlite3 module, with a JSON import on first run and the JSON file left untouched for one release."
phase: "clarify"
when_to_load:
  - "When changing task storage."
depends_on: []
modules:
  - "tt storage layer"
index:
  problem: "## Problem Statement"
  goals_non_goals: "## Goals and Non-Goals"
  affected_modules: "## Affected Modules"
  success_criteria: "## Success Criteria"
  requirements: "## Functional Requirements and Acceptance Criteria"
  risks_rollback: "## Risks and Rollback"
  observability_testing: "## Observability and Testing Expectations"
next_section: "Problem Statement"
---

# Technical Brief: Move task storage to SQLite

## Problem Statement

The JSON file storage has no locking, so concurrent writes can corrupt it.

## Goals and Non-Goals

Goal: store tasks in SQLite through the existing Storage interface.
Non-goal: any change to the command line.
There is no new dependency: the standard library sqlite3 module is used.

## Affected Modules

The tt storage layer.

## Success Criteria

Concurrent adds from two processes lose no tasks.

## Functional Requirements and Acceptance Criteria

### FR-1 SQLite behind Storage

The SQLite store implements load, save and next_id from the existing Storage interface.

Acceptance criteria:
- A store built on sqlite3 answers load, save and next_id with the same results as the JSON store.

### FR-2 Import on first run

Existing JSON data is imported on first run, once, into SQLite.

Acceptance criteria:
- A store with an existing JSON file returns every task from that file after the first run.

### FR-3 Rollback

The JSON file is left untouched for one release, so rollback needs no data migration.

Acceptance criteria:
- After the first run the JSON file is byte-identical to its state before the run.

### FR-4 Concurrency

Two processes that each run tt add at the same time keep both tasks.

Acceptance criteria:
- Two concurrent tt add runs leave twenty tasks in the store when they add ten each.

## Risks and Rollback

Risk: a failed import leaves SQLite half filled. Rollback: keep the JSON file and delete the SQLite file.

## Observability and Testing Expectations

Unit tests for each FR, and one concurrency test with two processes.
