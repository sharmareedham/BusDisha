"""Database connection that works with SQLite (local) and PostgreSQL (deployed).

If the DATABASE_URL environment variable is set, PostgreSQL is used.
Otherwise a local SQLite file (busmitra.db) is used.
"""

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
IS_POSTGRES = DATABASE_URL.startswith(("postgres://", "postgresql://"))
SQLITE_PATH = Path(__file__).parent / "busmitra.db"

if IS_POSTGRES:
    import psycopg
    from psycopg.rows import dict_row

    IntegrityError = psycopg.IntegrityError
else:
    IntegrityError = sqlite3.IntegrityError

PRIMARY_KEY = "SERIAL PRIMARY KEY" if IS_POSTGRES else "INTEGER PRIMARY KEY AUTOINCREMENT"
FLOAT = "DOUBLE PRECISION"


class Connection:
    """Lets the rest of the code write ? placeholders for both databases."""

    def __init__(self, raw):
        self.raw = raw

    def execute(self, sql, params=()):
        if IS_POSTGRES:
            return self.raw.execute(sql.replace("?", "%s"), params or None)
        return self.raw.execute(sql, params)


@contextmanager
def db():
    if IS_POSTGRES:
        raw = psycopg.connect(DATABASE_URL, row_factory=dict_row)
    else:
        raw = sqlite3.connect(SQLITE_PATH)
        raw.row_factory = sqlite3.Row
        raw.execute("PRAGMA foreign_keys = ON")
    try:
        yield Connection(raw)
        raw.commit()
    finally:
        raw.close()


def create_tables(conn):
    statements = [
        f"""
        CREATE TABLE IF NOT EXISTS places (
            id       {PRIMARY_KEY},
            name     TEXT NOT NULL,
            district TEXT NOT NULL DEFAULT '',
            UNIQUE (name, district)
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS routes (
            id           INTEGER PRIMARY KEY,
            operator     TEXT NOT NULL DEFAULT 'unknown',
            bus_number   TEXT NOT NULL DEFAULT '',
            origin       TEXT NOT NULL,
            destination  TEXT NOT NULL,
            departure    TEXT NOT NULL,
            status       TEXT NOT NULL DEFAULT 'unknown',
            status_note  TEXT NOT NULL DEFAULT '',
            current_stop INTEGER
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS stops (
            id       {PRIMARY_KEY},
            route_id INTEGER NOT NULL REFERENCES routes(id),
            position INTEGER NOT NULL,
            place_id INTEGER NOT NULL REFERENCES places(id),
            time     TEXT NOT NULL,
            platform TEXT,
            lat      {FLOAT} NOT NULL,
            lng      {FLOAT} NOT NULL
        )
        """,
                f"""
        CREATE TABLE IF NOT EXISTS reports (
            id       {PRIMARY_KEY},
            route_id INTEGER NOT NULL REFERENCES routes(id),
            type     TEXT NOT NULL,
            created  TEXT NOT NULL,
            user_id  INTEGER
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS transfers (
            id            {PRIMARY_KEY},
            from_place_id INTEGER NOT NULL REFERENCES places(id),
            to_place_id   INTEGER NOT NULL REFERENCES places(id),
            mode          TEXT NOT NULL DEFAULT 'walk',
            minutes       INTEGER NOT NULL DEFAULT 10,
            note          TEXT NOT NULL DEFAULT ''
        )
        """,
                """
        CREATE TABLE IF NOT EXISTS tickets (
            id             TEXT PRIMARY KEY,
            user_id        INTEGER NOT NULL,
            route_id       INTEGER NOT NULL,
            bus_number     TEXT NOT NULL,
            operator       TEXT NOT NULL,
            from_stop      TEXT NOT NULL,
            to_stop        TEXT NOT NULL,
            departure      TEXT NOT NULL,
            passengers     INTEGER NOT NULL,
            passenger_name TEXT NOT NULL,
            phone          TEXT NOT NULL,
            fare           INTEGER NOT NULL,
            payment_method TEXT NOT NULL,
            txn_id         TEXT NOT NULL,
            status         TEXT NOT NULL DEFAULT 'confirmed',
            booked_at      TEXT NOT NULL,
            cancelled_at   TEXT
        )
        """,
    ]
    for statement in statements:
        conn.execute(statement)