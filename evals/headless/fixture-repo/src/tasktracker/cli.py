"""Command-line entry point."""

from __future__ import annotations

import argparse
from datetime import date, datetime, timezone

from tasktracker.billing.invoice import render_invoice
from tasktracker.models import PRIORITIES, Task
from tasktracker.notifications import overdue_summary
from tasktracker.storage import Storage


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="tt", description="Track tasks")
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add", help="add a task")
    a.add_argument("title")
    a.add_argument("--due")
    a.add_argument("--prio", choices=PRIORITIES, default="med")
    ls = sub.add_parser("list", help="list tasks")
    ls.add_argument("--sort", choices=["due", "prio"], default="due")
    d = sub.add_parser("done", help="complete a task")
    d.add_argument("id", type=int)
    inv = sub.add_parser("invoice", help="print an invoice for a user")
    inv.add_argument("user")
    sub.add_parser("overdue", help="summarize overdue tasks")
    args = p.parse_args(argv)
    store = Storage()
    tasks = store.load()
    if args.cmd == "add":
        tasks.append(Task(store.next_id(tasks), args.title, date.fromisoformat(args.due) if args.due else None, args.prio))
        store.save(tasks)
    elif args.cmd == "list":
        key = (lambda t: (t.due is None, t.due)) if args.sort == "due" else (lambda t: PRIORITIES.index(t.prio))
        for t in sorted(tasks, key=key):
            print(f"{t.id:>3} [{'x' if t.done else ' '}] {t.title} ({t.prio}){' due ' + t.due.isoformat() if t.due else ''}")
    elif args.cmd == "done":
        for t in tasks:
            if t.id == args.id:
                t.done = True
        store.save(tasks)
    elif args.cmd == "invoice":
        print(render_invoice(args.user, tasks))
    elif args.cmd == "overdue":
        print(overdue_summary(tasks, datetime.now(timezone.utc).date()))
    return 0
