# tasktracker

A tiny command-line task tracker (fictitious fixture for Cicadas headless evals).

## Usage

```
tt add "Write report" --due 2025-01-31 --prio high
tt list [--sort due|prio]
tt done ID
tt invoice USER
```

Tasks live in `~/.tasktracker/tasks.json`.
