from datetime import date

from tasktracker.models import Task


def test_overdue() -> None:
    assert Task(1, "x", due=date(2020, 1, 1)).is_overdue(date(2020, 1, 2))
    assert not Task(1, "x", due=date(2020, 1, 1), done=True).is_overdue(date(2020, 1, 2))
