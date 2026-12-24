# `tt done` completes every task with that id

`tt done 3` loops over all tasks and does not stop at the first match, so corrupt files with duplicate ids mark all of them done.

Expected: only the first task with that id is completed, and an unknown id prints `no such task` and exits 1.
Reproduce: a store with two tasks of id 3, run `tt done 3`.
