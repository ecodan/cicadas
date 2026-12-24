# Move task storage to SQLite

The JSON file storage has no locking and corrupts under concurrent writes. Replace it with SQLite behind the existing `Storage` interface (`load`, `save`, `next_id`).

- Use the standard library `sqlite3`; no new dependency.
- Existing JSON data must be imported on first run.
- Rollback: keep the JSON file untouched for one release.
- Done when concurrent `tt add` from two processes loses no tasks.
