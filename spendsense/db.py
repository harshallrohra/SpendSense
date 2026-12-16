"""SQLite storage: transactions and the user's category corrections."""
from __future__ import annotations

import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    description TEXT NOT NULL,
    amount REAL NOT NULL CHECK (amount > 0),
    category TEXT NOT NULL,
    source TEXT NOT NULL            -- "model" or "user"
);
CREATE TABLE IF NOT EXISTS corrections (
    merchant_key TEXT PRIMARY KEY,  -- cleaned description, so one fix covers every visit
    category TEXT NOT NULL
);
"""


def connect(path: str | Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")   # readers don't block the writer
    conn.execute("PRAGMA busy_timeout=5000")  # wait for a lock instead of failing
    conn.executescript(SCHEMA)
    return conn
