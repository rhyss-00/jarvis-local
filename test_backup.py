import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from backup import backup
from store import Store

class BackupTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.source = self.root / "source #1.sqlite3"
        self.dest = self.root / "snapshot.sqlite3"
        self.store = Store(self.source)
        self.addCleanup(self.store.close)

    def test_snapshot_reopens_with_committed_wal_data(self):
        self.store.db.execute("PRAGMA journal_mode=WAL")
        self.store.add_memory("before")
        backup(self.source, self.dest)
        self.store.add_memory("after")
        copy = Store(self.dest)
        try:
            self.assertEqual([r["content"] for r in copy.list_memories()], ["before"])
        finally:
            copy.close()
        if os.name == "posix":
            self.assertEqual(self.dest.stat().st_mode & 0o077, 0)

    def test_does_not_replace_existing_file_or_source(self):
        self.dest.write_bytes(b"keep")
        with self.assertRaises(FileExistsError):
            backup(self.source, self.dest)
        self.assertEqual(self.dest.read_bytes(), b"keep")
        with self.assertRaises(FileExistsError):
            backup(self.source, self.source)

    def test_missing_and_corrupt_source_leave_no_snapshot(self):
        missing = self.root / "missing.sqlite3"
        with self.assertRaises(sqlite3.Error):
            backup(missing, self.dest)
        self.assertFalse(missing.exists())
        self.assertFalse(self.dest.exists())
        bad = self.root / "bad.sqlite3"
        bad.write_bytes(b"not a database")
        with self.assertRaises(sqlite3.Error):
            backup(bad, self.dest)
        self.assertFalse(self.dest.exists())

    def test_cli_creates_snapshot_and_reports_collision(self):
        script = Path(__file__).with_name("backup.py")
        command = [sys.executable, str(script), str(self.source), str(self.dest)]
        result = subprocess.run(command, capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)
        result = subprocess.run(command, capture_output=True, text=True, timeout=5)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Backup failed", result.stderr)

if __name__ == "__main__":
    unittest.main()
