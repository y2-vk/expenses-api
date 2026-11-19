"""SQLite access: schema, connection handling and the query layer."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, Optional

SCHEMA = """
CREATE TABLE IF NOT EXISTS expenses (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    description TEXT    NOT NULL,
    amount_cents INTEGER NOT NULL CHECK (amount_cents > 0),
    category    TEXT    NOT NULL,
    spent_on    TEXT    NOT NULL,          -- ISO date, YYYY-MM-DD
    created_at  TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at  TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_expenses_spent_on ON expenses (spent_on);
CREATE INDEX IF NOT EXISTS idx_expenses_category ON expenses (category);
"""


def connect(path: str | Path) -> sqlite3.Connection:
    """Open a connection with sane defaults for a web service."""
    conn = sqlite3.connect(str(path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)
    conn.commit()


@contextmanager
def transaction(conn: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    """Commit on success, roll back on any exception."""
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise


def row_to_dict(row: sqlite3.Row) -> dict:
    return {key: row[key] for key in row.keys()}


class ExpenseRepo:
    """All the SQL lives here so the routes stay readable."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def create(self, description: str, amount_cents: int, category: str, spent_on: str) -> dict:
        with transaction(self.conn):
            cursor = self.conn.execute(
                "INSERT INTO expenses (description, amount_cents, category, spent_on)"
                " VALUES (?, ?, ?, ?)",
                (description, amount_cents, category, spent_on),
            )
        return self.get(cursor.lastrowid)  # type: ignore[return-value]

    def get(self, expense_id: int) -> Optional[dict]:
        row = self.conn.execute("SELECT * FROM expenses WHERE id = ?", (expense_id,)).fetchone()
        return row_to_dict(row) if row else None

    def list(
        self,
        *,
        category: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[dict], int]:
        where, params = [], []
        if category:
            where.append("category = ?")
            params.append(category)
        if date_from:
            where.append("spent_on >= ?")
            params.append(date_from)
        if date_to:
            where.append("spent_on <= ?")
            params.append(date_to)
        clause = f" WHERE {' AND '.join(where)}" if where else ""

        total = self.conn.execute(f"SELECT count(*) FROM expenses{clause}", params).fetchone()[0]
        rows = self.conn.execute(
            f"SELECT * FROM expenses{clause} ORDER BY spent_on DESC, id DESC LIMIT ? OFFSET ?",
            [*params, limit, offset],
        ).fetchall()
        return [row_to_dict(row) for row in rows], total

    def update(self, expense_id: int, changes: dict) -> Optional[dict]:
        if not changes:
            return self.get(expense_id)
        fields = ", ".join(f"{key} = ?" for key in changes)
        with transaction(self.conn):
            cursor = self.conn.execute(
                f"UPDATE expenses SET {fields}, updated_at = datetime('now') WHERE id = ?",
                [*changes.values(), expense_id],
            )
        return self.get(expense_id) if cursor.rowcount else None

    def delete(self, expense_id: int) -> bool:
        with transaction(self.conn):
            cursor = self.conn.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
        return cursor.rowcount > 0

    def summary(self, date_from: Optional[str] = None, date_to: Optional[str] = None) -> dict:
        where, params = [], []
        if date_from:
            where.append("spent_on >= ?")
            params.append(date_from)
        if date_to:
            where.append("spent_on <= ?")
            params.append(date_to)
        clause = f" WHERE {' AND '.join(where)}" if where else ""

        by_category = self.conn.execute(
            f"SELECT category, sum(amount_cents) AS total_cents, count(*) AS count"
            f" FROM expenses{clause} GROUP BY category ORDER BY total_cents DESC",
            params,
        ).fetchall()
        by_month = self.conn.execute(
            f"SELECT substr(spent_on, 1, 7) AS month, sum(amount_cents) AS total_cents"
            f" FROM expenses{clause} GROUP BY month ORDER BY month",
            params,
        ).fetchall()
        total = sum(row["total_cents"] for row in by_category)
        return {
            "total_cents": total,
            "count": sum(row["count"] for row in by_category),
            "by_category": [row_to_dict(row) for row in by_category],
            "by_month": [row_to_dict(row) for row in by_month],
        }
