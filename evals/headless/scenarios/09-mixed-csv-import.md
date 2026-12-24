# CSV import

Let users bring tasks from a spreadsheet.

- `tt import FILE.csv` reads columns title,due,prio,tags; unknown columns are ignored.
- Rows with a bad date or priority are skipped and reported by line number; good rows are imported.
- Importing never overwrites existing tasks; ids continue from the current maximum.
- Done when a 5 row file with 1 bad row imports 4 tasks and reports the bad line.
