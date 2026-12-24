# Architecture

- `models.py`: the `Task` dataclass.
- `storage.py`: a single JSON file; no locking, single user.
- `cli.py`: argparse commands; calls storage and billing.
- `notifications.py`: console summaries.
- `billing/`: invoice rendering. Protected path.
