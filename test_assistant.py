import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import assistant
from inference import InferenceError
from store import Store


class AssistantTests(unittest.TestCase):
    def test_prompt_bounds_and_json(self):
        rows = [{"id": 1, "content": "x" * 600}] * 6
        data = json.loads(assistant.build_prompt("hello", rows).split("Data: ", 1)[1])
        self.assertEqual(len(data["memories"]), 5)
        self.assertEqual(len(data["memories"][0]["content"]), 500)
        with self.assertRaises(ValueError):
            assistant.build_prompt(" ", [])
        with self.assertRaises(ValueError):
            assistant.build_prompt("\x01" * 10000, [])

    def test_no_memory_without_opt_in(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "missing.sqlite3"
            out = io.StringIO()
            with patch("sys.stdin", io.StringIO("question")), patch("assistant.generate", return_value="stub") as gen, redirect_stdout(out):
                result = assistant.main(["--model", "test", "--db", str(db)])
            self.assertEqual(result, 0)
            self.assertEqual(out.getvalue(), "stub\n")
            self.assertFalse(db.exists())
            data = json.loads(gen.call_args.args[0].split("Data: ", 1)[1])
            self.assertEqual(data, {"question": "question", "memories": []})

    def test_opt_in_uses_matching_recent_memories(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "store.sqlite3"
            store = Store(db)
            for i in range(7):
                store.add_memory(f"alpha {i}")
            store.add_memory("unrelated")
            store.close()
            out, err = io.StringIO(), io.StringIO()
            with patch("sys.stdin", io.StringIO("what?")), patch("assistant.generate", return_value="stub") as gen, redirect_stdout(out), redirect_stderr(err):
                result = assistant.main(["--model", "test", "--db", str(db), "--memory-query", "alpha", "--port", "1234"])
            self.assertEqual(result, 0)
            data = json.loads(gen.call_args.args[0].split("Data: ", 1)[1])
            self.assertEqual([m["content"] for m in data["memories"]], [f"alpha {i}" for i in range(6, 1, -1)])
            self.assertEqual(gen.call_args.args[1:], ("test", 1234))
            self.assertIn("5 matching memories", err.getvalue())

    def test_errors_do_not_generate(self):
        err = io.StringIO()
        with patch("sys.stdin", io.StringIO("question")), patch("assistant.generate") as gen, redirect_stderr(err):
            result = assistant.main(["--model", "test", "--memory-query", " "])
        self.assertEqual(result, 1)
        gen.assert_not_called()
        with patch("sys.stdin", io.StringIO("question")), patch("assistant.generate", side_effect=InferenceError("offline")), redirect_stderr(err):
            self.assertEqual(assistant.main(["--model", "test"]), 1)
        self.assertIn("offline", err.getvalue())


if __name__ == "__main__":
    unittest.main()
