# CLI plugin loading

Let third parties add commands without editing `cli.py`.

- Discover plugins through the `tasktracker.commands` entry-point group using `importlib.metadata`.
- A plugin exposes `register(subparsers)`; a broken plugin is skipped with a warning, never a crash.
- Built-in commands keep working if no plugins are installed.
- Done when a sample plugin adds `tt hello` and a broken plugin only produces a warning.
