import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from inference import generate, InferenceError

class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        size = int(self.headers["Content-Length"])
        self.server.seen = (self.path, json.loads(self.rfile.read(size)))
        body = self.server.body
        self.send_response(self.server.status)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass

class InferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def setUp(self):
        self.server.status = 200
        self.server.body = b'{"response":"Answer"}'
        self.server.seen = None
        self.port = self.server.server_address[1]

    def test_local_request_and_budget(self):
        self.assertEqual("Answer", generate("hello", "test-model", self.port, timeout=2))
        path, payload = self.server.seen
        self.assertEqual("/api/generate", path)
        self.assertEqual("hello", payload["prompt"])
        self.assertEqual("test-model", payload["model"])
        self.assertFalse(payload["stream"])
        self.assertEqual(256, payload["options"]["num_predict"])
        self.assertEqual(2048, payload["options"]["num_ctx"])

    def test_invalid_input_does_not_send(self):
        for prompt in ("", "  ", "x" * 16001):
            with self.assertRaises(ValueError):
                generate(prompt, "m", self.port)
        with self.assertRaises(ValueError):
            generate("hello", "", self.port)
        with self.assertRaises(ValueError):
            generate("hello", "m", 0)
        self.assertIsNone(self.server.seen)

    def test_bad_server_responses(self):
        for status, body in ((500, b"error"), (200, b"bad json"), (200, b'{"response":1}'), (200, b"x" * 100001)):
            self.server.status, self.server.body = status, body
            with self.subTest(status=status, size=len(body)):
                with self.assertRaises(InferenceError):
                    generate("hello", "m", self.port, timeout=2)

if __name__ == "__main__":
    unittest.main()
