import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("jarvis.py")

class CLITests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = str(Path(self.tmp.name) / "test.sqlite3")

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *args, input_text=""):
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--db", self.db, *args],
            input=input_text, text=True, capture_output=True, timeout=10
        )

    def test_memory_roundtrip_across_processes(self):
        added = self.run_cli("remember", input_text="Private note\n")
        self.assertEqual(0, added.returncode, added.stderr)
        ident = json.loads(added.stdout)["id"]
        found = self.run_cli("find", "--query", "note")
        self.assertEqual(0, found.returncode, found.stderr)
        self.assertEqual("Private note", json.loads(found.stdout)[0]["content"])
        deleted = self.run_cli("forget", str(ident))
        self.assertTrue(json.loads(deleted.stdout)["deleted"])
        self.assertEqual([], json.loads(self.run_cli("find").stdout))

    def test_task_flow_and_errors(self):
        added = self.run_cli("task-add", input_text="Test CLI")
        ident = json.loads(added.stdout)["id"]
        self.assertNotEqual(0, self.run_cli("transition", str(ident), "done").returncode)
        self.assertEqual(0, self.run_cli("transition", str(ident), "active").returncode)
        self.assertEqual(0, self.run_cli("transition", str(ident), "done").returncode)
        self.assertEqual("done", json.loads(self.run_cli("tasks").stdout)[0]["state"])
        self.assertNotEqual(0, self.run_cli("remember", input_text="  ").returncode)
        self.assertNotEqual(0, self.run_cli("remember", input_text="x" * 100001).returncode)

if __name__ == "__main__":
    unittest.main()
