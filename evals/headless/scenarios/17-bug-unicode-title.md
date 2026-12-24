# Unicode titles are escaped in the file

`Storage.save` uses `json.dumps` defaults, so a title like `café` is stored as `caf\u00e9`; users who edit the file by hand are confused, and `tt list` is fine.

Expected: titles are written as UTF-8 text (`ensure_ascii=False`) and read back unchanged.
Reproduce: `tt add café` then open the JSON file.
