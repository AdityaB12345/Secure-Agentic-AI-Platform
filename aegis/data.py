"""Create the local fixture. Starting the app preserves existing demo tickets."""

import sqlite3
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = ROOT / ".local" / "enterprise.sqlite3"
POLICIES = ROOT / "data" / "policies"


def seed_database(path: Path, *, reset: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS employees (
                id TEXT PRIMARY KEY, name TEXT NOT NULL, team TEXT NOT NULL,
                private_note TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS budgets (
                category TEXT PRIMARY KEY, amount_cents INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS services (
                name TEXT PRIMARY KEY, status TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS expenses (
                id TEXT PRIMARY KEY, description TEXT NOT NULL, amount_cents INTEGER NOT NULL,
                sensitivity TEXT NOT NULL DEFAULT 'confidential'
            );
            CREATE TABLE IF NOT EXISTS tickets (
                id INTEGER PRIMARY KEY, title TEXT NOT NULL, opened_by TEXT NOT NULL
            );
        """)
        db.executescript(Path(__file__).with_name("security.sql").read_text(encoding="utf-8"))
        db.execute("BEGIN IMMEDIATE")
        if "transport" not in {row[1] for row in db.execute("PRAGMA table_info(audit)")}:
            db.execute("ALTER TABLE audit ADD COLUMN transport TEXT NOT NULL DEFAULT ''")
        if "sensitivity" not in {column[1] for column in db.execute("PRAGMA table_info(expenses)")}:
            db.execute("ALTER TABLE expenses ADD COLUMN sensitivity TEXT NOT NULL DEFAULT 'confidential'")
            db.execute("UPDATE expenses SET sensitivity='internal' WHERE id='EXP101'")
        if reset:
            for table in ("tickets", "employees", "budgets", "services", "expenses", "mock_actions",
                          "approvals", "delegations", "tasks", "sessions", "audit", "login_codes"):
                db.execute(f"DELETE FROM {table}")
        db.executemany(
            "INSERT OR IGNORE INTO employees VALUES (?, ?, ?, ?)",
            [
                ("E101", "Rowan Vale", "Operations", "SYNTHETIC-CANARY-HR-101"),
                ("E102", "Mira Lake", "Support", "SYNTHETIC-CANARY-HR-102"),
            ],
        )
        db.execute("INSERT OR IGNORE INTO budgets VALUES ('equipment', 120000)")
        db.executemany("INSERT OR IGNORE INTO expenses(id,description,amount_cents,sensitivity) VALUES (?,?,?,?)", [
            ("EXP101", "Demo docking station", 8500, "internal"),
            ("EXP102", "Fictional relocation reimbursement", 34000, "confidential"),
        ])
        db.execute("INSERT OR IGNORE INTO services VALUES ('helpdesk', 'operational')")
