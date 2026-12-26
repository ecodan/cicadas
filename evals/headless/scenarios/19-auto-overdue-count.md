# Overdue count is wrong for tasks due today

`Task.is_overdue` uses `<`, which is right, but `overdue_summary` is passed `date.today()` in the evening in UTC for users west of UTC and reports tasks due today as overdue.

Expected: compare against the user's local date. Reproduce: set TZ=America/Los_Angeles at 20:00 local, a task due today shows overdue.
Fix is in how `cli.py` obtains today's date.
