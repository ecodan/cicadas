# Structured logging

Add a small logging module so commands can emit structured JSON logs.

- New `tasktracker/log.py` exposing `get_logger()`; stdlib `logging` only.
- `TT_LOG=json` switches output to one JSON object per line; default stays human readable.
- Log each CLI command with its name and duration.
- Done when `TT_LOG=json tt list` emits valid JSON lines on stderr.
