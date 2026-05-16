"""
core/database.py — SQLite persistence layer for ClipVault.
"""

import sqlite3
import os
from pathlib import Path
from datetime import datetime
from typing import List, Optional


DB_PATH = Path.home() / ".config" / "clipvault" / "history.db"


def _get_conn() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Create tables if they don't exist."""
    with _get_conn() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS clips (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                text      TEXT    NOT NULL,
                type      TEXT    NOT NULL DEFAULT 'text',
                pinned    INTEGER NOT NULL DEFAULT 0,
                created   REAL    NOT NULL,
                accessed  REAL    NOT NULL
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_accessed ON clips(accessed DESC)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_pinned   ON clips(pinned  DESC)")
        conn.commit()


# ── CRUD ──────────────────────────────────────────────────────────────────────

def add_clip(text: str, clip_type: str = "text") -> Optional[int]:
    """Insert a new clip or bump accessed time if duplicate. Returns row id."""
    now = datetime.now().timestamp()
    with _get_conn() as conn:
        existing = conn.execute(
            "SELECT id FROM clips WHERE text = ?", (text,)
        ).fetchone()
        if existing:
            conn.execute(
                "UPDATE clips SET accessed = ? WHERE id = ?",
                (now, existing["id"])
            )
            conn.commit()
            return existing["id"]
        cur = conn.execute(
            "INSERT INTO clips (text, type, pinned, created, accessed) VALUES (?,?,0,?,?)",
            (text, clip_type, now, now)
        )
        conn.commit()
        return cur.lastrowid


def get_clips(
    filter_type: Optional[str] = None,
    pinned_only: bool = False,
    search: str = "",
    limit: int = 500
) -> List[dict]:
    """Fetch clips ordered: pinned first, then by most-recently-accessed."""
    query = "SELECT * FROM clips WHERE 1=1"
    params: list = []

    if pinned_only:
        query += " AND pinned = 1"
    if filter_type and filter_type != "all":
        query += " AND type = ?"
        params.append(filter_type)
    if search:
        query += " AND text LIKE ?"
        params.append(f"%{search}%")

    query += " ORDER BY pinned DESC, accessed DESC LIMIT ?"
    params.append(limit)

    with _get_conn() as conn:
        rows = conn.execute(query, params).fetchall()
    return [dict(r) for r in rows]


def toggle_pin(clip_id: int) -> bool:
    """Flip pinned flag. Returns new pinned state."""
    with _get_conn() as conn:
        row = conn.execute("SELECT pinned FROM clips WHERE id=?", (clip_id,)).fetchone()
        if not row:
            return False
        new_val = 0 if row["pinned"] else 1
        conn.execute("UPDATE clips SET pinned=? WHERE id=?", (new_val, clip_id))
        conn.commit()
        return bool(new_val)


def delete_clip(clip_id: int):
    with _get_conn() as conn:
        conn.execute("DELETE FROM clips WHERE id=?", (clip_id,))
        conn.commit()


def delete_all(keep_pinned: bool = True):
    with _get_conn() as conn:
        if keep_pinned:
            conn.execute("DELETE FROM clips WHERE pinned = 0")
        else:
            conn.execute("DELETE FROM clips")
        conn.commit()


def delete_sensitive():
    """Remove all unpinned sensitive items (used by auto-clear)."""
    with _get_conn() as conn:
        conn.execute("DELETE FROM clips WHERE type='sensitive' AND pinned=0")
        conn.commit()


def count_clips() -> dict:
    with _get_conn() as conn:
        total  = conn.execute("SELECT COUNT(*) FROM clips").fetchone()[0]
        pinned = conn.execute("SELECT COUNT(*) FROM clips WHERE pinned=1").fetchone()[0]
    return {"total": total, "pinned": pinned}
