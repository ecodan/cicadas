# Duplicate ids after deleting the highest task

If the task with the highest id is removed from the JSON file by hand, `next_id` reuses that id for the next task, and a later `tt done ID` marks the wrong task if an old reference exists.

Expected: ids are never reused. Reproduce: add tasks 1 and 2, edit the file to remove task 2, add a new task: it gets id 2 again.
Fix is isolated to `Storage.next_id` (persist the high-water mark in the file).
