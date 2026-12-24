# Invoice rounding

Invoices currently truncate cents. Change `billing/invoice.py` so totals round half up to the nearest cent and add a line showing the rate.

- Rate stays 1250 cents per task.
- Update `render_invoice` and its output format.
- Done when 3 tasks at 1250 cents produce `$37.50` and a rate line.
