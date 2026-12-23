import sqlite3
import unittest
from schema import DDL, SchemaError, initialize_schema

LEGACY = """
CREATE TABLE IF NOT EXISTS memories (
    id INTEGER PRIMARY KEY,
    content TEXT NOT NULL CHECK(length(trim(content)) > 0),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL CHECK(length(trim(title)) > 0),
    state TEXT NOT NULL CHECK(state IN ('queued', 'active', 'done')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""

class SchemaTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)

    def test_legacy_adoption_preserves_rows_and_reopens(self):
        self.db.executescript(LEGACY)
        self.db.execute("INSERT INTO memories(content) VALUES ('remember')")
        self.db.execute("INSERT INTO tasks(title, state) VALUES ('work', 'queued')")
        self.db.commit()
        initialize_schema(self.db)
        self.assertEqual(self.db.execute("PRAGMA user_version").fetchone()[0], 1)
        initialize_schema(self.db)
        self.assertEqual(self.db.execute("SELECT content FROM memories").fetchone()[0], "remember")
        self.assertEqual(self.db.execute("SELECT state FROM tasks").fetchone()[0], "queued")

    def test_unknown_layout_is_not_modified(self):
        self.db.executescript("CREATE TABLE other(value TEXT); INSERT INTO other VALUES ('keep');")
        with self.assertRaises(SchemaError):
            initialize_schema(self.db)
        self.assertEqual(self.db.execute("SELECT value FROM other").fetchone()[0], "keep")
        self.assertEqual(self.db.execute("PRAGMA user_version").fetchone()[0], 0)

    def test_future_version_rejected(self):
        self.db.execute("PRAGMA user_version = 2")
        with self.assertRaises(SchemaError):
            initialize_schema(self.db)
        self.assertEqual(self.db.execute("PRAGMA user_version").fetchone()[0], 2)
        self.assertEqual(self.db.execute("SELECT count(*) FROM sqlite_master").fetchone()[0], 0)

    def test_changed_literal_constraint_rejected(self):
        self.db.execute(DDL["memories"])
        self.db.execute(DDL["tasks"].replace("'active'", "'ACTIVE'"))
        self.db.commit()
        with self.assertRaises(SchemaError):
            initialize_schema(self.db)
        self.assertEqual(self.db.execute("PRAGMA user_version").fetchone()[0], 0)

    def test_creation_failure_rolls_back(self):
        class FailingConnection:
            def execute(inner, sql, *args):
                if sql.startswith("CREATE TABLE tasks"):
                    raise RuntimeError("injected")
                return self.db.execute(sql, *args)
            def commit(inner):
                self.db.commit()
            def rollback(inner):
                self.db.rollback()
        with self.assertRaises(RuntimeError):
            initialize_schema(FailingConnection())
        self.assertEqual(self.db.execute("SELECT count(*) FROM sqlite_master").fetchone()[0], 0)
        self.assertEqual(self.db.execute("PRAGMA user_version").fetchone()[0], 0)
