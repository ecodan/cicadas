# Rename `prio` to `priority`

Just a small rename: the stored field `prio` should be called `priority` everywhere (model, JSON file, CLI output, flags).

Done when `tt add x --priority high` works, the JSON file uses `priority`, and existing data files still load.
