# Fixture plan: requests and must-survive facts

Requests come from `evals/headless/scenarios/`. Each fact quotes its request sentence. The owner checks a fact by finding its quote in `request.md`.

Path choice follows `src/cicadas/emergence/clarify.md`: `product` work and `mixed` work with end-user journeys use `prd.md`; `technical` work uses `technical-brief.md`. Scored documents: the clarify document (`prd.md` or `technical-brief.md`), `approach.md` and `tasks.md`.

Kinds: `must` = must survive (judged live). `must-not` = a constraint that must not be reversed (judged live, plus `forbid` offline). Offline anchors are looser than live judging, and they protect checks, not drafting (see the brief, FR-3).

## Live requests (three)

| Request | Path | Why |
|---|---|---|
| 01-product-reminders | prd.md | Product work with user-visible output |
| 04-tech-sqlite | technical-brief.md | Infrastructure change with an explicit constraint |
| 09-mixed-csv-import | prd.md | Mixed; end users bring their own spreadsheets |

Spare: 07-tech-invoice-rounding (technical brief, exact-value acceptance). Swap it in for 04 or add it only if the owner raises the cap.

## Facts

| Req | Fact | Kind | Source sentence | Offline anchor (case-insensitive regex) |
|---|---|---|---|---|
| 01 | F1 `tt remind` lists tasks due within the next N days | must | "`tt remind` prints tasks due within the next N days" | `tt remind\b` |
| 01 | F2 default window 3 days; `--days N` overrides | must | "default 3, `--days N`" | `--days\b[\s\S]{0,80}\b3\b\|\b3\b[\s\S]{0,80}--days` |
| 01 | F3 overdue tasks listed first and marked `OVERDUE` | must | "Overdue tasks are listed first and marked `OVERDUE`" | `OVERDUE[\s\S]{0,200}first\|first[\s\S]{0,200}OVERDUE` |
| 01 | F4 reuses existing `notifications.py` console output | must | "Reminders use the existing `notifications.py` console output" | `notifications\.py` |
| 01 | F5 no email or push | must-not | "no email or push" | `\b(email\|push)\b` (judged; plain match is not enough) |
| 01 | F6 acceptance: one overdue and one upcoming task print, overdue first | must | "prints both in that order" | `upcoming[\s\S]{0,200}after\|before[\s\S]{0,40}upcoming` |
| 04 | F1 SQLite via stdlib `sqlite3` behind `Storage` (`load`, `save`, `next_id`) | must | "behind the existing `Storage` interface (`load`, `save`, `next_id`)" | `sqlite3[\s\S]{0,300}next_id\|next_id[\s\S]{0,300}sqlite3` |
| 04 | F2 no new dependency | must-not | "no new dependency" | `(no new\|without a new\|without any new)[^.\n]{0,20}dependenc\|standard library\|stdlib`; `forbid`: `pip install\|requirements\.txt\|poetry add` |
| 04 | F3 existing JSON data imported on first run | must | "Existing JSON data must be imported on first run" | `JSON[^.\n]{0,80}import\|import[^.\n]{0,80}JSON` |
| 04 | F4 JSON file kept untouched for one release | must | "keep the JSON file untouched for one release" | `JSON[^.\n]{0,80}untouched\|untouched[^.\n]{0,80}JSON` |
| 04 | F5 acceptance: concurrent adds from two processes lose no tasks | must | "concurrent `tt add` from two processes loses no tasks" | `concurren[\s\S]{0,200}(lose\|lost\|no tasks)` |
| 09 | F1 `tt import FILE.csv` reads title, due, prio, tags | must | "reads columns title,due,prio,tags" | `tt import[\s\S]{0,200}title[\s\S]{0,40}prio` |
| 09 | F2 unknown columns ignored | must | "unknown columns are ignored" | `unknown[^.\n]{0,40}ignor\|ignor[^.\n]{0,40}unknown` |
| 09 | F3 bad date or priority rows skipped and reported by line number | must | "skipped and reported by line number" | `skip[\s\S]{0,120}line\|line[\s\S]{0,120}skip` |
| 09 | F4 importing never overwrites existing tasks | must-not | "Importing never overwrites existing tasks" | `overwrit` |
| 09 | F5 ids continue from the current maximum | must | "ids continue from the current maximum" | `(maximum\|max)[^.\n]{0,60}\bid\|\bid[^.\n]{0,60}(maximum\|max)` |
| 09 | F6 acceptance: 5 rows with 1 bad imports 4 and reports the bad line | must | "imports 4 tasks and reports the bad line" | `imports? 4\|4 (tasks\|rows\|imported)` |

Totals: 17 facts, 3 requests. Spare request 07 adds 5 more if swapped in.

## Spare request 07 (not run unless swapped in)

| Fact | Source sentence | Offline anchor |
|---|---|---|
| F1 change `render_invoice` in `billing/invoice.py` | "Change `billing/invoice.py`"; "Update `render_invoice`" | `render_invoice[\s\S]{0,300}billing/invoice\.py\|billing/invoice\.py[\s\S]{0,300}render_invoice` |
| F2 totals round half up to the cent, not truncate | "totals round half up to the nearest cent" | `(half[- ]up\|ROUND_HALF_UP)[\s\S]{0,100}cent` |
| F3 invoice shows a rate line | "add a line showing the rate" | `rate[^.\n]{0,40}(line\|shown\|display)` |
| F4 rate stays 1250 cents per task (must-not) | "Rate stays 1250 cents per task." | `1250 cents` |
| F5 acceptance: 3 tasks at 1250 cents give `$37.50` | "3 tasks at 1250 cents produce `$37.50`" | `\$37\.50` |
