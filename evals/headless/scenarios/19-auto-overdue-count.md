# Overdue count is wrong for tasks due today

`Task.is_overdue` uses `<`, which is right, but the `tt overdue` command passes `overdue_summary` the UTC date. In the evening for users west of UTC that is already tomorrow, so tasks due today are reported as overdue.

Expected: compare against the user's local date. Reproduce: set TZ=America/Los_Angeles at 20:00 local, a task due today shows overdue.
Fix is in how `cli.py` obtains today's date.
