# Crash on empty title

`tt add ""` stores a task with an empty title and `tt list` then prints a blank line.

Expected: `tt add` with an empty or whitespace title exits with an error `title must not be empty` and stores nothing.
Steps: run `tt add "   "` then `tt list`.
