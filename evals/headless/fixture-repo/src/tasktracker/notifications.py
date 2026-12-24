"""Console notifications (no external services)."""

from __future__ import annotations

from datetime import date

from tasktracker.models import Task


def overdue_summary(tasks: list[Task], today: date) -> str:
    overdue = [t for t in tasks if t.is_overdue(today)]
    return f"{len(overdue)} overdue task(s)" if overdue else "nothing overdue"
