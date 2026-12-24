"""JSON file storage for tasks (single user, single file)."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from tasktracker.models import Task

DEFAULT_PATH: Path = Path.home() / ".tasktracker" / "tasks.json"


class Storage:
    def __init__(self, path: Path = DEFAULT_PATH) -> None:
        self.path: Path = path

    def load(self) -> list[Task]:
        if not self.path.exists():
            return []
        raw = json.loads(self.path.read_text())
        return [Task(r["id"], r["title"], date.fromisoformat(r["due"]) if r.get("due") else None, r.get("prio", "med"), r.get("done", False), r.get("owner", "me"), r.get("tags", [])) for r in raw]

    def save(self, tasks: list[Task]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps([{"id": t.id, "title": t.title, "due": t.due.isoformat() if t.due else None, "prio": t.prio, "done": t.done, "owner": t.owner, "tags": t.tags} for t in tasks]))

    def next_id(self, tasks: list[Task]) -> int:
        return max((t.id for t in tasks), default=0) + 1
