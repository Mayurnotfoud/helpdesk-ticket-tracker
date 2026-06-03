# Helpdesk Ticket Tracker

A command-line ticket management system built with Python and SQLite. Supports priority-based SLA tracking, ticket lifecycle management, and automated daily CSV report generation — designed to mirror real-world ITSM workflows (Jira / ServiceNow).

## Features

- **Priority levels** — P1 (Critical), P2 (High), P3 (Normal) with configurable SLA windows
- **SLA breach detection** — live alerts for breached and at-risk tickets
- **Full ticket lifecycle** — `open → in-progress → resolved → closed`
- **Daily CSV reports** — auto-exported summaries for team handoff and metrics
- **Persistent storage** — SQLite database, zero external dependencies beyond `tabulate`
- **Filtered views** — query by status, priority, or SLA health

## SLA Windows

| Priority | Window | Use Case |
|----------|--------|----------|
| P1 | 1 hour | Critical outage, system down |
| P2 | 4 hours | Degraded service, user blocked |
| P3 | 24 hours | General requests, minor issues |

## Setup

```bash
git clone https://github.com/YOUR_USERNAME/helpdesk-ticket-tracker.git
cd helpdesk-ticket-tracker
pip install -r requirements.txt
```

## Usage

```bash
# Create a new ticket
python tracker.py create -t "VPN not connecting" -p P1 -a alice
python tracker.py create -t "Outlook sync issue" -p P2 -d "Emails not syncing since 9am" -a bob

# List all tickets (sorted by priority)
python tracker.py list

# Filter by status or priority
python tracker.py list --status open
python tracker.py list --priority P1

# View full ticket details
python tracker.py view 3

# Update a ticket
python tracker.py update 3 --status in-progress
python tracker.py update 3 --status resolved --assignee charlie

# Close a ticket
python tracker.py close 3

# Check SLA breaches and at-risk tickets
python tracker.py sla

# Export daily summary report to CSV
python tracker.py report
python tracker.py report --date 2025-10-15
```

## Sample Output

```
╭────┬──────────┬─────────────┬───────────┬──────────────────────────────────────┬──────────┬──────────────────╮
│ ID │ Priority │ Status      │ SLA       │ Title                                │ Assignee │ Created          │
├────┼──────────┼─────────────┼───────────┼──────────────────────────────────────┼──────────┼──────────────────┤
│  1 │ P1       │ open        │ BREACHED ⚠│ VPN not connecting                   │ alice    │ 2025-10-15 09:00 │
│  2 │ P2       │ in-progress │ AT RISK  ⏰│ Outlook sync issue                   │ bob      │ 2025-10-15 09:30 │
│  3 │ P3       │ resolved    │ OK       ✓│ Printer not found on network         │ charlie  │ 2025-10-15 10:00 │
╰────┴──────────┴─────────────┴───────────┴──────────────────────────────────────┴──────────┴──────────────────╯
```

## Report Output (CSV)

Reports are saved to the `reports/` folder as `report_YYYY-MM-DD.csv` and include:
- Total ticket count and SLA breach count
- Breakdown by priority (P1 / P2 / P3)
- Breakdown by status (open / in-progress / resolved / closed)
- Full ticket detail rows for team handoff

## Project Structure

```
helpdesk-ticket-tracker/
├── tracker.py        # Main application
├── requirements.txt  # Dependencies
├── helpdesk.db       # SQLite database (auto-created on first run)
└── reports/          # CSV exports (auto-created on report generation)
```

## Tech Stack

- **Python 3.10+**
- **SQLite** — lightweight persistent storage
- **tabulate** — formatted CLI tables
- **argparse** — CLI interface
- **csv** — report export
- **datetime** — SLA deadline calculation

## Skills Demonstrated

- ITSM workflow design (ticket lifecycle, SLA management, escalation logic)
- SQL schema design and CRUD operations via `sqlite3`
- CLI application architecture with `argparse`
- Automated reporting and data export pipelines
- Priority-based alerting systems
