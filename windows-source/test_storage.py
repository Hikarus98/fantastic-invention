"""Storage regression suite. No real settings, database or user data are loaded."""
import pathlib
import runpy
import sqlite3
import sys
import types
import unittest
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parent
SOURCE = (ROOT / "aria/database/storage.py").read_text(encoding="utf-8")
SCHEMA = runpy.run_path(str(ROOT / "aria/database/schema.py"))["SCHEMA_SQL"]

class TestStorage(unittest.TestCase):
    def setUp(self):
        config = types.ModuleType("aria.config.settings")
        config.settings = types.SimpleNamespace(db_path=pathlib.Path("synthetic-test.db"))
        schema = types.ModuleType("aria.database.schema")
        schema.SCHEMA_SQL = SCHEMA
        connect = sqlite3.connect
        uri = "file:aria_regression?mode=memory&cache=shared"
        self.keeper = connect(uri, uri=True)
        self.addCleanup(self.keeper.close)
        self.connections = []
        class Tracked(sqlite3.Connection):
            def close(self):
                self.closed_for_test = True
                super().close()
        def fake_connect(*args, **kwargs):
            c = connect(uri, uri=True, factory=Tracked)
            c.closed_for_test = False
            self.connections.append(c)
            return c
        def close_all():
            for c in self.connections:
                if not c.closed_for_test:
                    c.close()
        self.addCleanup(close_all)
        self.enterContext(patch.dict(sys.modules, {config.__name__: config, schema.__name__: schema}))
        self.enterContext(patch("pathlib.Path.mkdir"))
        self.enterContext(patch("sqlite3.connect", fake_connect))
        ns = {"__name__":"aria.database.storage","__package__":"aria.database"}
        exec(compile(SOURCE,"storage.py","exec"),ns)
        self.store = ns["storage"]

    def test_message(self):
        self.store.add_message("s","user","synthetic")
        self.assertEqual(self.store.get_recent_messages("s")[-1]["content"],"synthetic")

    def test_preference(self):
        self.store.set_preference("x","a")
        self.store.set_preference("x","b")
        self.assertEqual(self.store.get_preference("x"),"b")

    def test_step(self):
        self.store.create_task("t","s","fake")
        i=self.store.add_task_step("t",0,"demo")
        self.store.update_step_result(i,"COMPLETED","VERIFIED_SUCCESS",{"x":1})
        self.assertEqual(self.store.get_task_steps("t")[0]["result"],{"x":1})

    def test_orphan_rejected(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.store.add_task_step("nonexistent",0,"demo")

    def test_connections_closed(self):
        self.store.get_preference("missing")
        self.assertTrue(all(c.closed_for_test for c in self.connections))

if __name__ == "__main__":
    unittest.main(verbosity=2)
