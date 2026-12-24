"""Task model."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

PRIORITIES: tuple[str, ...] = ("low", "med", "high")


@dataclass
class Task:
    id: int
    title: str
    due: date | None = None
    prio: str = "med"
    done: bool = False
    owner: str = "me"
    tags: list[str] = field(default_factory=list)

    def is_overdue(self, today: date) -> bool:
        return self.due is not None and not self.done and self.due < today
