"""Small SQLite persistence layer for BriefReady workspaces."""
from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any


def database_path() -> str:
    return os.getenv("DATABASE_PATH", str(Path(__file__).with_name("instance") / "briefready.sqlite3"))


@contextmanager
def connect():
    path = database_path()
    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=15)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    db.execute("PRAGMA busy_timeout = 15000")
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def init_db() -> None:
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT NOT NULL UNIQUE COLLATE NOCASE,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS briefs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            title TEXT NOT NULL,
            request_text TEXT NOT NULL,
            analysis_json TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_briefs_user_updated ON briefs(user_id, updated_at DESC);
        """)


def create_user(email: str, password_hash: str) -> int:
    with connect() as db:
        cur = db.execute("INSERT INTO users(email, password_hash) VALUES (?, ?)", (email, password_hash))
        return int(cur.lastrowid)


def get_user_by_email(email: str):
    with connect() as db:
        return db.execute("SELECT id, email, password_hash FROM users WHERE email = ?", (email,)).fetchone()


def get_user_by_id(user_id: int):
    with connect() as db:
        return db.execute("SELECT id, email FROM users WHERE id = ?", (user_id,)).fetchone()


def save_brief(user_id: int, title: str, request_text: str, result: dict[str, Any], brief_id: int | None = None) -> int:
    payload = json.dumps(result, ensure_ascii=False)
    with connect() as db:
        if brief_id is None:
            cur = db.execute(
                "INSERT INTO briefs(user_id, title, request_text, analysis_json) VALUES (?, ?, ?, ?)",
                (user_id, title, request_text, payload),
            )
            return int(cur.lastrowid)
        cur = db.execute(
            "UPDATE briefs SET title = ?, request_text = ?, analysis_json = ?, updated_at = CURRENT_TIMESTAMP "
            "WHERE id = ? AND user_id = ?", (title, request_text, payload, brief_id, user_id),
        )
        if cur.rowcount != 1:
            raise LookupError("Brief not found")
        return brief_id


def list_briefs(user_id: int):
    with connect() as db:
        return db.execute(
            "SELECT id, title, substr(request_text, 1, 180) AS preview, created_at, updated_at "
            "FROM briefs WHERE user_id = ? ORDER BY updated_at DESC, id DESC", (user_id,),
        ).fetchall()


def get_brief(user_id: int, brief_id: int):
    with connect() as db:
        row = db.execute("SELECT * FROM briefs WHERE id = ? AND user_id = ?", (brief_id, user_id)).fetchone()
    if row is None:
        return None
    item = dict(row)
    item["analysis"] = json.loads(item.pop("analysis_json"))
    return item


def delete_brief(user_id: int, brief_id: int) -> bool:
    with connect() as db:
        cur = db.execute("DELETE FROM briefs WHERE id = ? AND user_id = ?", (brief_id, user_id))
        return cur.rowcount == 1


def export_user_data(user_id: int) -> dict[str, Any] | None:
    with connect() as db:
        user = db.execute("SELECT id, email, created_at FROM users WHERE id = ?", (user_id,)).fetchone()
        rows = db.execute(
            "SELECT id, title, request_text, analysis_json, created_at, updated_at "
            "FROM briefs WHERE user_id = ? ORDER BY id", (user_id,),
        ).fetchall()
    if user is None:
        return None
    return {
        "account": dict(user),
        "briefs": [
            {"id": row["id"], "title": row["title"], "request_text": row["request_text"],
             "analysis": json.loads(row["analysis_json"]), "created_at": row["created_at"],
             "updated_at": row["updated_at"]}
            for row in rows
        ],
    }


def delete_user(user_id: int) -> bool:
    with connect() as db:
        cur = db.execute("DELETE FROM users WHERE id = ?", (user_id,))
        return cur.rowcount == 1
