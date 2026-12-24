# Shorter priority flag

`tt add --prio` is annoying to type. Also accept `-p` as an alias; the long form keeps working.

One argparse line in `cli.py`. Done when `tt add x -p high` stores a high priority task.
