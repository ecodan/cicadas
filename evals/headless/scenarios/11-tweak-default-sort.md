# Default sort for list

When two tasks have the same due date, `tt list` order is arbitrary. Break ties by priority (high first), then by id.

Change is limited to the sort key in `cli.py`. Done when two tasks due the same day list the high priority one first.
