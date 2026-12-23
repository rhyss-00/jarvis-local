"""Local persistence primitives for the JARVIS foundation."""
import sqlite3
from pathlib import Path
from schema import initialize_schema

class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.path.touch(mode=0o600, exist_ok=True)
        self.db = sqlite3.connect(self.path)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys = ON")
        self.db.execute("PRAGMA secure_delete = ON")
        try:
            initialize_schema(self.db)
        except BaseException:
            self.db.close()
            raise

    def close(self):
        self.db.close()

    @staticmethod
    def _text(value):
        if not isinstance(value, str) or not value.strip():
            raise ValueError("text must not be blank")
        return value.strip()

    def add_memory(self, content):
        content = self._text(content)
        with self.db:
            cursor = self.db.execute("INSERT INTO memories(content) VALUES (?)", (content,))
        return cursor.lastrowid

    def list_memories(self, query="", limit=50):
        if not isinstance(query, str) or not isinstance(limit, int) or not 1 <= limit <= 500:
            raise ValueError("invalid query or limit")
        rows = self.db.execute(
            "SELECT id, content, created_at FROM memories "
            "WHERE instr(lower(content), lower(?)) > 0 ORDER BY id DESC LIMIT ?",
            (query, limit),
        ).fetchall()
        return [dict(row) for row in rows]

    def delete_memory(self, memory_id):
        with self.db:
            cursor = self.db.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
        return cursor.rowcount == 1

    def add_task(self, title):
        title = self._text(title)
        with self.db:
            cursor = self.db.execute(
                "INSERT INTO tasks(title, state) VALUES (?, 'queued')", (title,)
            )
        return cursor.lastrowid

    def list_tasks(self):
        rows = self.db.execute("SELECT id, title, state, created_at FROM tasks ORDER BY id").fetchall()
        return [dict(row) for row in rows]

    def transition(self, task_id, target):
        allowed = {"queued": {"active"}, "active": {"queued", "done"}, "done": set()}
        row = self.db.execute("SELECT state FROM tasks WHERE id = ?", (task_id,)).fetchone()
        if row is None:
            raise KeyError(task_id)
        current = row["state"]
        if target not in allowed[current]:
            raise ValueError(f"invalid transition: {current} -> {target}")
        with self.db:
            cursor = self.db.execute(
                "UPDATE tasks SET state = ? WHERE id = ? AND state = ?",
                (target, task_id, current),
            )
            if cursor.rowcount != 1:
                raise RuntimeError("task changed concurrently")
