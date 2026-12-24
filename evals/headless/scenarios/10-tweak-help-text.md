# Clearer help for `tt list`

The `--sort` option help just says `sort`. Change it to describe the choices: `sort by due date (default) or priority`.

Only the argparse help string in `cli.py` changes. Done when `tt list --help` shows the new text.
