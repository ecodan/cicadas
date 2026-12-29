---
summary: "Signals and events: the procedure, moved verbatim from SKILL.md."
read_when: "Read when checking status or signals, broadcasting a signal, reading or writing the event log, or assessing signal impact."
---

### Check Status & Signals
```
python {cicadas-dir}/scripts/cicadas.py status
python {cicadas-dir}/scripts/cicadas.py check
```
The Agent should check for signals when performing a Check Status operation and assess their relevance.

When `.cicadas/active/{initiative}/lifecycle.json` exists, `status.py` also reports **Merged** (branch pairs where source is merged into target) and **Next** (suggested lifecycle step). Completion is detected via git only (no host API); the agent discovers "PR merged" on the next status run.

### Broadcast: Signal
**Trigger**: A change that affects other feature branches.
```
python {cicadas-dir}/scripts/cicadas.py signal "Changed API: renamed login() to authenticate()"
```
Appends a timestamped signal to the initiative's signal board in `registry.json`.

### Event Log

Each initiative maintains an append-only event log at `.cicadas/active/{initiative}/events.jsonl`. Lifecycle scripts write to it automatically; implementation agents write to it as specified in `implementation.md` Rules 9 and 10.

**Event log path**: `.cicadas/active/{initiative}/events.jsonl`

**Write** (via CLI only — never write directly):
```
python {cicadas-dir}/scripts/cicadas.py emit-event \
  --initiative {name} --type {event-type} [--data '{json}']
```

**Read** (via `get_events.py` — the only read interface):
```
python {cicadas-dir}/scripts/cicadas.py get-events \
  --initiative {name} [--type prefix] [--since ISO8601] [--last N]
```
Outputs JSONL to stdout. Returns exit 0 with empty output if `events.jsonl` does not exist.

**Event schema**:
```json
{"timestamp": "ISO8601", "type": "dotted.string", "initiative": "name", "branch": "git-branch", "data": {}}
```

**Lifecycle event types** (emitted automatically by scripts):

| Event type | Emitted by | Key data fields |
|---|---|---|
| `initiative.kicked_off` | `kickoff.py` | `intent` |
| `branch.created` | `branch.py` | `branch`, `intent`, `modules` |
| `worktree.created` | `branch.py` | `branch`, `worktree_path` |
| `specs.archived` | `archive.py` | `archive_name`, `type` |
| `worktree.removed` | `cleanup_worktree.py` | `branch`, `worktree_path` |
| `pr.opened` | `open_pr.py` | `base`, `head` |
| `pr.blocked` | `open_pr.py` | `reason`, `branch` |

**Agent event types** (emitted by implementation agents per `implementation.md`):

| Event type | When | Key data fields |
|---|---|---|
| `task.complete` | After marking a task `[x]` | `task_id`, `summary` |
| `partition.complete` | All partition tasks done, before PR | `partition`, `summary`, `canon_entry`, `notes_for_evaluator` |

**Design invariant**: `get_events.py` is the only consumer interface — direct file reads are forbidden. This allows the storage format (one file vs. per-branch files) to change without breaking consumers.

---

### Signal Assessment
**Trigger**: After Reflect discovers a cross-branch impact.
**Action**: The Agent evaluates whether a change affects peer branches and runs `cicadas.py signal` autonomously if needed.
