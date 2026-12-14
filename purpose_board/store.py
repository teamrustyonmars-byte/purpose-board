"""SQLite results for Purpose Board."""

from __future__ import annotations

import sqlite3
from pathlib import Path


def connect(path: str) -> sqlite3.Connection:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS checks (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            type TEXT NOT NULL,
            state TEXT NOT NULL,
            reason TEXT NOT NULL,
            last_run TEXT,
            last_pass TEXT,
            repeat_count INTEGER NOT NULL
        )
        """
    )
    return conn


def ensure_pending(path: str, checks: list[dict]) -> None:
    with connect(path) as conn:
        for spec in checks:
            row = conn.execute("SELECT id FROM checks WHERE id = ?", (spec["id"],)).fetchone()
            if row is None:
                conn.execute(
                    """
                    INSERT INTO checks
                    (id, name, type, state, reason, last_run, last_pass, repeat_count)
                    VALUES (?, ?, ?, 'pending', 'Not checked yet.', NULL, NULL, 0)
                    """,
                    (spec["id"], spec.get("name") or spec["id"], spec["type"]),
                )
            else:
                conn.execute(
                    "UPDATE checks SET name = ?, type = ? WHERE id = ?",
                    (spec.get("name") or spec["id"], spec["type"], spec["id"]),
                )
        conn.commit()


def fetch_all(path: str) -> list[dict]:
    with connect(path) as conn:
        return [dict(row) for row in conn.execute("SELECT * FROM checks ORDER BY name")]


def fetch_one(path: str, check_id: str) -> dict | None:
    with connect(path) as conn:
        row = conn.execute("SELECT * FROM checks WHERE id = ?", (check_id,)).fetchone()
        return dict(row) if row else None
