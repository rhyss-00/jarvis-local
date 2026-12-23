import os
import tempfile
import unittest
from pathlib import Path
from store import Store

class StoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "data" / "store.sqlite3"
        self.store = Store(self.path)

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def test_memory_persists_searches_and_deletes(self):
        first = self.store.add_memory("  Local inference  ")
        second = self.store.add_memory("A different note")
        self.assertEqual([first], [r["id"] for r in self.store.list_memories("INFERENCE")])
        self.assertEqual(second, self.store.list_memories(limit=1)[0]["id"])
        self.store.close()
        self.store = Store(self.path)
        self.assertEqual("Local inference", self.store.list_memories("local")[0]["content"])
        self.assertTrue(self.store.delete_memory(first))
        self.assertFalse(self.store.delete_memory(first))
        self.assertEqual([], self.store.list_memories("local"))

    def test_input_validation(self):
        for value in ("", "   ", None, 7):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.store.add_memory(value)
                with self.assertRaises(ValueError):
                    self.store.add_task(value)
        for limit in (0, 501, "1"):
            with self.assertRaises(ValueError):
                self.store.list_memories(limit=limit)
        self.assertEqual([], self.store.list_memories("x' OR 1=1 --"))

    def test_task_state_machine_and_persistence(self):
        ident = self.store.add_task("Implement storage")
        with self.assertRaises(ValueError):
            self.store.transition(ident, "done")
        self.store.transition(ident, "active")
        self.store.transition(ident, "queued")
        self.store.transition(ident, "active")
        self.store.transition(ident, "done")
        with self.assertRaises(ValueError):
            self.store.transition(ident, "active")
        with self.assertRaises(KeyError):
            self.store.transition(99999, "active")
        self.store.close()
        self.store = Store(self.path)
        self.assertEqual("done", self.store.list_tasks()[0]["state"])

    @unittest.skipUnless(os.name == "posix", "POSIX permissions only")
    def test_new_file_is_not_group_or_world_readable(self):
        self.assertEqual(0, self.path.stat().st_mode & 0o077)

if __name__ == "__main__":
    unittest.main()
