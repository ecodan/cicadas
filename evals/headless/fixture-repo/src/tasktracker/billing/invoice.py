"""Invoices. PROTECTED: changes here need human review (see review policy)."""

from __future__ import annotations

from tasktracker.models import Task

RATE_PER_TASK_CENTS: int = 1250


def render_invoice(user: str, tasks: list[Task]) -> str:
    mine = [t for t in tasks if t.owner == user and t.done]
    total = len(mine) * RATE_PER_TASK_CENTS
    return f"Invoice for {user}: {len(mine)} task(s), total ${total / 100:.2f}"
