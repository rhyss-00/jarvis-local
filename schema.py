"""Strict schema bootstrap and version adoption for the local store."""
import re

DDL = {
    "memories": ("CREATE TABLE memories (id INTEGER PRIMARY KEY, "
                 "content TEXT NOT NULL CHECK(length(trim(content)) > 0), "
                 "created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"),
    "tasks": ("CREATE TABLE tasks (id INTEGER PRIMARY KEY, "
              "title TEXT NOT NULL CHECK(length(trim(title)) > 0), "
              "state TEXT NOT NULL CHECK(state IN ('queued', 'active', 'done')), "
              "created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"),
}

class SchemaError(ValueError):
    """The database is not a supported JARVIS store."""

def _normalize(sql):
    return "".join(p if p.startswith("'") else "".join(p.lower().split()) for p in re.split(r"('(?:''|[^'])*')", sql))

def initialize_schema(db):
    """Atomically create v1 or adopt the exact legacy v0 layout."""
    try:
        db.execute("BEGIN IMMEDIATE")
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version not in (0, 1):
            raise SchemaError(f"unsupported schema version: {version}")
        objects = db.execute("SELECT type, name, sql FROM sqlite_master "
                             "WHERE name NOT GLOB 'sqlite_*' ORDER BY name").fetchall()
        if not objects and version == 0:
            for sql in DDL.values():
                db.execute(sql)
            objects = db.execute("SELECT type, name, sql FROM sqlite_master "
                                 "WHERE name NOT GLOB 'sqlite_*' ORDER BY name").fetchall()
        actual = {row[1]: _normalize(row[2] or "") for row in objects if row[0] == "table"}
        expected = {name: _normalize(sql) for name, sql in DDL.items()}
        if len(objects) != len(expected) or actual != expected:
            raise SchemaError("unrecognized database layout; no migration performed")
        if version == 0:
            db.execute("PRAGMA user_version = 1")
        db.commit()
    except BaseException:
        db.rollback()
        raise
