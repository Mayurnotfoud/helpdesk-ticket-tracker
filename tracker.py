"""
Helpdesk Ticket Tracker
=======================
CLI-based ticket management system with:
  - Priority levels P1 / P2 / P3 with SLA breach detection
  - SQLite persistent storage
  - Daily summary report export to CSV
  - Full ticket lifecycle: open → in-progress → resolved → closed

Usage:
    python tracker.py --help
"""

import argparse
import sqlite3
import csv
import os
from datetime import datetime, timedelta
from tabulate import tabulate

# -------------------------------------------------------------------
# CONFIG — SLA response windows per priority (in hours)
# -------------------------------------------------------------------
SLA_HOURS = {
    "P1": 1,    # Critical — 1 hour
    "P2": 4,    # High     — 4 hours
    "P3": 24,   # Normal   — 24 hours
}

VALID_PRIORITIES  = list(SLA_HOURS.keys())
VALID_STATUSES    = ["open", "in-progress", "resolved", "closed"]
DB_PATH           = "helpdesk.db"
REPORTS_DIR       = "reports"

# -------------------------------------------------------------------
# DATABASE
# -------------------------------------------------------------------

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_connection()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS tickets (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            title       TEXT    NOT NULL,
            description TEXT,
            priority    TEXT    NOT NULL CHECK(priority IN ('P1','P2','P3')),
            status      TEXT    NOT NULL DEFAULT 'open',
            assignee    TEXT,
            created_at  TEXT    NOT NULL,
            updated_at  TEXT    NOT NULL,
            resolved_at TEXT
        )
    """)
    conn.commit()
    conn.close()


# -------------------------------------------------------------------
# HELPERS
# -------------------------------------------------------------------

def now_str():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def sla_status(priority: str, created_at: str, resolved_at: str | None) -> str:
    """Return 'OK', 'BREACHED', or 'AT RISK' based on SLA window."""
    deadline = datetime.strptime(created_at, "%Y-%m-%d %H:%M:%S") + timedelta(hours=SLA_HOURS[priority])
    check_time = datetime.strptime(resolved_at, "%Y-%m-%d %H:%M:%S") if resolved_at else datetime.now()

    if check_time > deadline:
        return "BREACHED ⚠"
    elif check_time > deadline - timedelta(minutes=30):
        return "AT RISK  ⏰"
    return "OK       ✓"


def format_tickets(rows):
    """Format rows into a printable table."""
    if not rows:
        return "  No tickets found."
    headers = ["ID", "Priority", "Status", "SLA", "Title", "Assignee", "Created"]
    table = []
    for r in rows:
        table.append([
            r["id"],
            r["priority"],
            r["status"],
            sla_status(r["priority"], r["created_at"], r["resolved_at"]),
            r["title"][:45] + ("…" if len(r["title"]) > 45 else ""),
            r["assignee"] or "—",
            r["created_at"][:16],
        ])
    return tabulate(table, headers=headers, tablefmt="rounded_outline")


# -------------------------------------------------------------------
# COMMANDS
# -------------------------------------------------------------------

def cmd_create(args):
    conn = get_connection()
    ts = now_str()
    cur = conn.execute(
        """INSERT INTO tickets (title, description, priority, status, assignee, created_at, updated_at)
           VALUES (?, ?, ?, 'open', ?, ?, ?)""",
        (args.title, args.description or "", args.priority, args.assignee, ts, ts),
    )
    conn.commit()
    ticket_id = cur.lastrowid
    conn.close()

    sla_window = SLA_HOURS[args.priority]
    print(f"\n  ✅ Ticket #{ticket_id} created  [{args.priority}]")
    print(f"     SLA window : {sla_window} hour(s)")
    print(f"     Breach by  : {(datetime.now() + timedelta(hours=sla_window)).strftime('%Y-%m-%d %H:%M')}\n")


def cmd_list(args):
    conn = get_connection()
    query = "SELECT * FROM tickets WHERE 1=1"
    params = []

    if args.status:
        query += " AND status = ?"
        params.append(args.status)
    if args.priority:
        query += " AND priority = ?"
        params.append(args.priority)

    query += " ORDER BY CASE priority WHEN 'P1' THEN 1 WHEN 'P2' THEN 2 ELSE 3 END, created_at ASC"
    rows = conn.execute(query, params).fetchall()
    conn.close()

    # Flag SLA breaches
    breached = [r for r in rows if "BREACHED" in sla_status(r["priority"], r["created_at"], r["resolved_at"])
                and r["status"] not in ("resolved", "closed")]
    if breached:
        print(f"\n  ⚠  {len(breached)} SLA BREACH(ES) detected — see tickets below\n")

    print(format_tickets(rows))
    print(f"\n  Total: {len(rows)} ticket(s)\n")


def cmd_update(args):
    conn = get_connection()
    row = conn.execute("SELECT * FROM tickets WHERE id = ?", (args.id,)).fetchone()
    if not row:
        print(f"\n  ❌ Ticket #{args.id} not found.\n")
        conn.close()
        return

    ts = now_str()
    resolved_at = row["resolved_at"]

    if args.status in ("resolved", "closed") and not resolved_at:
        resolved_at = ts

    conn.execute(
        """UPDATE tickets
           SET status = COALESCE(?, status),
               assignee = COALESCE(?, assignee),
               priority = COALESCE(?, priority),
               resolved_at = ?,
               updated_at = ?
           WHERE id = ?""",
        (args.status, args.assignee, args.priority, resolved_at, ts, args.id),
    )
    conn.commit()
    conn.close()

    print(f"\n  ✅ Ticket #{args.id} updated.\n")
    # Show current state
    _show_ticket(args.id)


def cmd_view(args):
    _show_ticket(args.id)


def _show_ticket(ticket_id):
    conn = get_connection()
    row = conn.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
    conn.close()
    if not row:
        print(f"\n  ❌ Ticket #{ticket_id} not found.\n")
        return

    sla = sla_status(row["priority"], row["created_at"], row["resolved_at"])
    print(f"""
  ┌─ Ticket #{row['id']} ──────────────────────────────────────
  │  Title      : {row['title']}
  │  Description: {row['description'] or '—'}
  │  Priority   : {row['priority']}   SLA: {sla}
  │  Status     : {row['status']}
  │  Assignee   : {row['assignee'] or '—'}
  │  Created    : {row['created_at']}
  │  Updated    : {row['updated_at']}
  │  Resolved   : {row['resolved_at'] or '—'}
  └────────────────────────────────────────────────────────────
""")


def cmd_close(args):
    conn = get_connection()
    row = conn.execute("SELECT * FROM tickets WHERE id = ?", (args.id,)).fetchone()
    if not row:
        print(f"\n  ❌ Ticket #{args.id} not found.\n")
        conn.close()
        return
    ts = now_str()
    conn.execute(
        "UPDATE tickets SET status='closed', resolved_at=COALESCE(resolved_at,?), updated_at=? WHERE id=?",
        (ts, ts, args.id),
    )
    conn.commit()
    conn.close()
    print(f"\n  ✅ Ticket #{args.id} closed.\n")


def cmd_report(args):
    """Export daily summary report to CSV."""
    conn = get_connection()

    # Date filter: today by default, or --date YYYY-MM-DD
    date_filter = args.date if args.date else datetime.now().strftime("%Y-%m-%d")
    rows = conn.execute(
        "SELECT * FROM tickets WHERE created_at LIKE ? ORDER BY priority, created_at",
        (f"{date_filter}%",),
    ).fetchall()

    # Aggregate stats
    total      = len(rows)
    by_priority = {p: sum(1 for r in rows if r["priority"] == p) for p in VALID_PRIORITIES}
    by_status   = {s: sum(1 for r in rows if r["status"] == s)   for s in VALID_STATUSES}
    breached    = sum(
        1 for r in rows
        if "BREACHED" in sla_status(r["priority"], r["created_at"], r["resolved_at"])
    )

    os.makedirs(REPORTS_DIR, exist_ok=True)
    filename = os.path.join(REPORTS_DIR, f"report_{date_filter}.csv")

    with open(filename, "w", newline="") as f:
        writer = csv.writer(f)

        # Summary block
        writer.writerow(["HELPDESK DAILY SUMMARY REPORT"])
        writer.writerow(["Date", date_filter])
        writer.writerow(["Generated", now_str()])
        writer.writerow([])
        writer.writerow(["SUMMARY"])
        writer.writerow(["Total Tickets", total])
        writer.writerow(["SLA Breaches", breached])
        writer.writerow([])
        writer.writerow(["BY PRIORITY", "Count"])
        for p, c in by_priority.items():
            writer.writerow([p, c])
        writer.writerow([])
        writer.writerow(["BY STATUS", "Count"])
        for s, c in by_status.items():
            writer.writerow([s, c])
        writer.writerow([])

        # Ticket detail block
        writer.writerow(["TICKET DETAILS"])
        writer.writerow(["ID", "Priority", "Status", "SLA", "Title", "Assignee", "Created", "Resolved"])
        for r in rows:
            writer.writerow([
                r["id"], r["priority"], r["status"],
                sla_status(r["priority"], r["created_at"], r["resolved_at"]),
                r["title"], r["assignee"] or "", r["created_at"], r["resolved_at"] or "",
            ])

    conn.close()

    print(f"""
  📊 Report exported: {filename}

  Summary for {date_filter}
  ─────────────────────────
  Total tickets : {total}
  SLA breaches  : {breached}
  P1 / P2 / P3  : {by_priority['P1']} / {by_priority['P2']} / {by_priority['P3']}
  Open          : {by_status['open']}
  In-Progress   : {by_status['in-progress']}
  Resolved      : {by_status['resolved']}
  Closed        : {by_status['closed']}
""")


def cmd_sla(args):
    """Show all open/in-progress tickets that are breached or at risk."""
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM tickets WHERE status NOT IN ('resolved','closed') ORDER BY priority, created_at"
    ).fetchall()
    conn.close()

    flagged = [r for r in rows if sla_status(r["priority"], r["created_at"], None) != "OK       ✓"]
    if not flagged:
        print("\n  ✅ No SLA breaches or at-risk tickets right now.\n")
        return

    print(f"\n  ⚠  {len(flagged)} ticket(s) need attention:\n")
    print(format_tickets(flagged))
    print()


# -------------------------------------------------------------------
# CLI
# -------------------------------------------------------------------

def build_parser():
    parser = argparse.ArgumentParser(
        prog="tracker",
        description="Helpdesk Ticket Tracker — CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python tracker.py create -t "VPN not connecting" -p P1 -a alice
  python tracker.py list
  python tracker.py list --status open --priority P1
  python tracker.py update 3 --status resolved
  python tracker.py view 3
  python tracker.py close 3
  python tracker.py report
  python tracker.py report --date 2025-10-15
  python tracker.py sla
        """,
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # create
    p_create = sub.add_parser("create", help="Open a new ticket")
    p_create.add_argument("-t", "--title",       required=True, help="Short title of the issue")
    p_create.add_argument("-d", "--description", help="Detailed description")
    p_create.add_argument("-p", "--priority",    required=True, choices=VALID_PRIORITIES)
    p_create.add_argument("-a", "--assignee",    help="Assignee name / ID")

    # list
    p_list = sub.add_parser("list", help="List tickets (with optional filters)")
    p_list.add_argument("--status",   choices=VALID_STATUSES,  help="Filter by status")
    p_list.add_argument("--priority", choices=VALID_PRIORITIES, help="Filter by priority")

    # view
    p_view = sub.add_parser("view", help="View full details of a ticket")
    p_view.add_argument("id", type=int, help="Ticket ID")

    # update
    p_update = sub.add_parser("update", help="Update a ticket's fields")
    p_update.add_argument("id", type=int, help="Ticket ID")
    p_update.add_argument("--status",   choices=VALID_STATUSES)
    p_update.add_argument("--priority", choices=VALID_PRIORITIES)
    p_update.add_argument("--assignee", help="Reassign to")

    # close
    p_close = sub.add_parser("close", help="Close a ticket")
    p_close.add_argument("id", type=int, help="Ticket ID")

    # report
    p_report = sub.add_parser("report", help="Export daily CSV summary report")
    p_report.add_argument("--date", help="Date to report on (YYYY-MM-DD). Defaults to today.")

    # sla
    sub.add_parser("sla", help="Show all SLA breaches and at-risk tickets")

    return parser


def main():
    init_db()
    parser = build_parser()
    args   = parser.parse_args()

    dispatch = {
        "create": cmd_create,
        "list":   cmd_list,
        "view":   cmd_view,
        "update": cmd_update,
        "close":  cmd_close,
        "report": cmd_report,
        "sla":    cmd_sla,
    }
    dispatch[args.command](args)


if __name__ == "__main__":
    main()
