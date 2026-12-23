"""Subprocess-to-loopback integration with a fake model server."""
import json
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path

from store import Store
from test_inference import Handler


class AssistantE2ETests(unittest.TestCase):
    def test_memory_to_local_server(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "store.sqlite3"
            store = Store(db)
            store.add_memory("alpha context")
            store.add_memory("unrelated")
            store.close()
            server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
            server.status = 200
            server.body = b'{"response":"stub answer"}'
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                script = Path(__file__).with_name("assistant.py")
                result = subprocess.run(
                    [sys.executable, str(script), "--model", "test", "--db", str(db),
                     "--memory-query", "alpha", "--port", str(server.server_port)],
                    input="What?", capture_output=True, text=True, timeout=5,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout, "stub answer\n")
                path, payload = server.seen
                self.assertEqual(path, "/api/generate")
                self.assertEqual(payload["model"], "test")
                self.assertFalse(payload["stream"])
                data = json.loads(payload["prompt"].split("Data: ", 1)[1])
                self.assertEqual(data["question"], "What?")
                self.assertEqual([m["content"] for m in data["memories"]], ["alpha context"])
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
