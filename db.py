import sqlite3

from config import settings


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(settings.db_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    conn = get_connection()
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                description TEXT,
                due_date TEXT,
                status INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.commit()
    finally:
        conn.close()


def add_task(user_id: int, title: str, description: str | None, due_date: str | None) -> int:
    conn = get_connection()
    try:
        cursor = conn.execute(
            "INSERT INTO tasks (user_id, title, description, due_date) VALUES (?, ?, ?, ?)",
            (user_id, title, description, due_date),
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def get_tasks(user_id: int, include_done: bool = False) -> list[sqlite3.Row]:
    conn = get_connection()
    try:
        query = "SELECT * FROM tasks WHERE user_id = ?"
        if not include_done:
            query += " AND status = 0"
        query += " ORDER BY status, id"
        return conn.execute(query, (user_id,)).fetchall()
    finally:
        conn.close()


def get_task(user_id: int, task_id: int) -> sqlite3.Row | None:
    conn = get_connection()
    try:
        return conn.execute(
            "SELECT * FROM tasks WHERE id = ? AND user_id = ?",
            (task_id, user_id),
        ).fetchone()
    finally:
        conn.close()


def mark_done(user_id: int, task_id: int) -> bool:
    conn = get_connection()
    try:
        cursor = conn.execute(
            "UPDATE tasks SET status = 1 WHERE id = ? AND user_id = ? AND status = 0",
            (task_id, user_id),
        )
        conn.commit()
        return cursor.rowcount > 0
    finally:
        conn.close()


def delete_task(user_id: int, task_id: int) -> bool:
    conn = get_connection()
    try:
        cursor = conn.execute(
            "DELETE FROM tasks WHERE id = ? AND user_id = ?",
            (task_id, user_id),
        )
        conn.commit()
        return cursor.rowcount > 0
    finally:
        conn.close()


def clear_done(user_id: int) -> int:
    conn = get_connection()
    try:
        cursor = conn.execute(
            "DELETE FROM tasks WHERE user_id = ? AND status = 1",
            (user_id,),
        )
        conn.commit()
        return cursor.rowcount
    finally:
        conn.close()


def format_task(row: sqlite3.Row) -> str:
    status = "✅" if row["status"] else "☐"
    due = f" | срок: {row['due_date']}" if row["due_date"] else ""
    description = f"\n   {row['description']}" if row["description"] else ""
    return f"{status} #{row['id']} {row['title']}{due}{description}"
