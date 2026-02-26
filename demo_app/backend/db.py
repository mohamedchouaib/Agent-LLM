"""SQLite database helper for Notes."""
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional

DB_PATH = Path(__file__).parent / "notes.db"


def get_connection() -> sqlite3.Connection:
    """Get database connection."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Initialize database schema."""
    conn = get_connection()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()


def get_all_notes() -> list[dict]:
    """Get all notes."""
    conn = get_connection()
    cursor = conn.execute("SELECT * FROM notes ORDER BY updated_at DESC")
    notes = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return notes


def get_note(note_id: int) -> Optional[dict]:
    """Get a single note by ID."""
    conn = get_connection()
    cursor = conn.execute("SELECT * FROM notes WHERE id = ?", (note_id,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


def create_note(title: str, content: str) -> dict:
    """Create a new note."""
    now = datetime.now().isoformat()
    conn = get_connection()
    cursor = conn.execute(
        "INSERT INTO notes (title, content, created_at, updated_at) VALUES (?, ?, ?, ?)",
        (title, content, now, now)
    )
    note_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return {
        "id": note_id,
        "title": title,
        "content": content,
        "created_at": now,
        "updated_at": now
    }


def update_note(note_id: int, title: str, content: str) -> Optional[dict]:
    """Update an existing note."""
    now = datetime.now().isoformat()
    conn = get_connection()
    cursor = conn.execute(
        "UPDATE notes SET title = ?, content = ?, updated_at = ? WHERE id = ?",
        (title, content, now, note_id)
    )
    if cursor.rowcount == 0:
        conn.close()
        return None
    conn.commit()
    conn.close()
    return get_note(note_id)


def delete_note(note_id: int) -> bool:
    """Delete a note."""
    conn = get_connection()
    cursor = conn.execute("DELETE FROM notes WHERE id = ?", (note_id,))
    success = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return success
