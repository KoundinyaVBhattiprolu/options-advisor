"""SQLite storage: fills, deposits, snapshots, journal, lessons, alerts.

Sample fills/deposits/journal are seeded on first run so every command works
out of the box. Seed data is labelled SAMPLE in the UI and CLI.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from . import sample_data
from .config import PROJECT_ROOT

DB_PATH = Path(__file__).resolve().parent.parent / "advisor.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS fills (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account TEXT, date TEXT, symbol TEXT, kind TEXT, strike REAL,
    expiration TEXT, side TEXT, qty INTEGER, price REAL, amount REAL,
    order_id TEXT
);
CREATE TABLE IF NOT EXISTS deposits (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account TEXT, date TEXT, amount REAL
);
CREATE TABLE IF NOT EXISTS snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT, account TEXT, symbol TEXT, kind TEXT, strike REAL,
    expiration TEXT, qty INTEGER, mark REAL
);
CREATE TABLE IF NOT EXISTS journal (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT, symbol TEXT, setup TEXT, type TEXT, emotion TEXT,
    result TEXT, pnl REAL, lesson TEXT
);
CREATE TABLE IF NOT EXISTS lessons (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    level INTEGER, topic TEXT, done INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT, message TEXT, seen INTEGER DEFAULT 0
);
"""


def connect(db_path: Path | str = DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def seed_if_empty(conn: sqlite3.Connection) -> bool:
    """Seed sample fills/deposits/journal once. Returns True if seeded."""
    n = conn.execute("SELECT COUNT(*) FROM fills").fetchone()[0]
    if n:
        return False
    for f in sample_data.FILLS:
        conn.execute(
            "INSERT INTO fills (account, date, symbol, kind, strike, expiration,"
            " side, qty, price, amount, order_id) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (f["account"], f["date"], f["symbol"], f["kind"], f["strike"],
             f["expiration"], f["side"], f["qty"], f["price"], f["amount"], f["order_id"]),
        )
    for d in sample_data.DEPOSITS:
        conn.execute("INSERT INTO deposits (account, date, amount) VALUES (?,?,?)",
                     (d["account"], d["date"], d["amount"]))
    for j in sample_data.JOURNAL_SEED:
        conn.execute(
            "INSERT INTO journal (date, symbol, setup, type, emotion, result, pnl, lesson)"
            " VALUES (?,?,?,?,?,?,?,?)",
            (j["date"], j["symbol"], j["setup"], j["type"], j["emotion"],
             j["result"], j["pnl"], j["lesson"]),
        )
    conn.commit()
    return True


def get_db() -> sqlite3.Connection:
    conn = connect()
    seed_if_empty(conn)
    return conn


def all_fills(conn: sqlite3.Connection, account: str | None = None,
              symbol: str | None = None) -> list[dict]:
    sql = "SELECT * FROM fills WHERE 1=1"
    params: list = []
    if account:
        sql += " AND account = ?"
        params.append(account)
    if symbol:
        sql += " AND symbol = ?"
        params.append(symbol.upper())
    sql += " ORDER BY date"
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


def all_deposits(conn: sqlite3.Connection) -> list[dict]:
    return [dict(r) for r in conn.execute("SELECT * FROM deposits ORDER BY date").fetchall()]


def all_journal(conn: sqlite3.Connection) -> list[dict]:
    return [dict(r) for r in conn.execute("SELECT * FROM journal ORDER BY date").fetchall()]


def add_journal(conn: sqlite3.Connection, entry: dict) -> int:
    cur = conn.execute(
        "INSERT INTO journal (date, symbol, setup, type, emotion, result, pnl, lesson)"
        " VALUES (?,?,?,?,?,?,?,?)",
        (entry["date"], entry["symbol"], entry["setup"], entry["type"],
         entry["emotion"], entry.get("result", ""), entry.get("pnl", 0.0),
         entry.get("lesson", "")),
    )
    conn.commit()
    return cur.lastrowid
