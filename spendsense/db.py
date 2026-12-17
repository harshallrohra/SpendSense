"""Storage: PostgreSQL when DATABASE_URL is set, otherwise a local SQLite file.

The API writes its SQL once with "?" placeholders. Each backend hands out one connection
at a time: PostgreSQL from a pool, SQLite from a per-thread connection (sharing one SQLite
connection between threads mixes up rows under load).
"""
from __future__ import annotations

import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS transactions (
    id {id},
    date {date} NOT NULL,
    description TEXT NOT NULL,
    amount {amount} NOT NULL CHECK (amount > 0),
    category TEXT NOT NULL,
    source TEXT NOT NULL            -- 'model' or 'user'
);
CREATE INDEX IF NOT EXISTS idx_tx_date ON transactions (date);
CREATE INDEX IF NOT EXISTS idx_tx_category_amount ON transactions (category, amount);
CREATE TABLE IF NOT EXISTS corrections (
    merchant_key TEXT PRIMARY KEY,  -- cleaned description, so one fix covers every visit
    category TEXT NOT NULL
);
"""


class SQLite:
    name = "sqlite"

    def __init__(self, path: str | Path):
        self.path = str(path)
        self._local = threading.local()
        with self.transaction() as conn:
            conn.executescript(SCHEMA.format(id="INTEGER PRIMARY KEY AUTOINCREMENT", date="TEXT", amount="REAL"))

    @contextmanager
    def transaction(self):
        """Commit if the block succeeds, roll back if it raises."""
        conn = getattr(self._local, "conn", None)
        if conn is None:
            conn = self._local.conn = sqlite3.connect(self.path, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA journal_mode=WAL")   # readers don't block the writer
            conn.execute("PRAGMA busy_timeout=5000")  # wait for a lock instead of failing
        with conn:
            yield conn

    def query(self, sql: str, params=()) -> list:
        with self.transaction() as conn:
            return conn.execute(sql, params).fetchall()

    def insert_many(self, sql: str, rows: list[tuple]) -> None:
        with self.transaction() as conn:
            conn.executemany(sql, rows)

    def close(self) -> None:
        conn = getattr(self._local, "conn", None)
        if conn is not None:
            conn.close()
            self._local.conn = None


class _PgConn:
    """Lets the API use the same "?" placeholders on PostgreSQL, which expects "%s"."""

    def __init__(self, conn):
        self._conn = conn

    def execute(self, sql: str, params=()):
        return self._conn.execute(sql.replace("?", "%s"), params)


class Postgres:
    name = "postgresql"

    def __init__(self, url: str, max_size: int = 10):
        from psycopg.rows import dict_row
        from psycopg_pool import ConnectionPool

        # check_connection replaces connections that a hosted database closed while the app was idle.
        self._pool = ConnectionPool(url, min_size=1, max_size=max_size, kwargs={"row_factory": dict_row},
                                    check=ConnectionPool.check_connection, open=True)
        with self._pool.connection() as conn:
            conn.execute(SCHEMA.format(id="BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY", date="DATE",
                                       amount="DOUBLE PRECISION"))

    @contextmanager
    def transaction(self):
        """Commit if the block succeeds, roll back if it raises."""
        with self._pool.connection() as conn:
            yield _PgConn(conn)

    def query(self, sql: str, params=()) -> list:
        with self.transaction() as conn:
            return conn.execute(sql, params).fetchall()

    def insert_many(self, sql: str, rows: list[tuple]) -> None:
        with self._pool.connection() as conn, conn.cursor() as cur:
            cur.executemany(sql.replace("?", "%s"), rows)

    def close(self) -> None:
        self._pool.close()


def connect(database_url: str | None, sqlite_path: str | Path) -> SQLite | Postgres:
    return Postgres(database_url) if database_url else SQLite(sqlite_path)
