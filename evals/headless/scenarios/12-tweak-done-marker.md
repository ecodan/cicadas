# Done marker

Completed tasks show `[x]` in `tt list`. Show `[✓]` instead when the terminal supports UTF-8 (`sys.stdout.encoding` is utf-8), else keep `[x]`.

Only the format string in `cli.py` changes. Done when a done task prints `[✓]` under a UTF-8 terminal.
