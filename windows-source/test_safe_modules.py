"""Safe standalone Windows-source regression checks (no accounts, hardware, or live data)."""
import json
import pathlib
import random
import runpy
import sqlite3
import unittest

ROOT = pathlib.Path(__file__).resolve().parent
parser = runpy.run_path(str(ROOT / "aria/ai/tool_parser.py"))["ToolParser"]
red = runpy.run_path(str(ROOT / "jarvis/monitoring/redaction.py"))
schema = runpy.run_path(str(ROOT / "aria/database/schema.py"))["SCHEMA_SQL"]

class Test(unittest.TestCase):
    def test_plain(self): self.assertEqual(parser.extract_tool_calls('{"name":"demo","arguments":{"x":1}}'),[{"name":"demo","arguments":{"x":1}}])
    def test_xml(self): self.assertEqual(parser.extract_tool_calls('<tool_call>{"name":"demo","arguments":{}}</tool_call>')[0]["name"],"demo")
    def test_invalid(self): self.assertEqual(parser.extract_tool_calls('not JSON'),[])
    def test_array(self): self.assertEqual(len(parser.extract_tool_calls('[{"name":"a"},{"name":"b"}]')),2)
    def test_bad_args(self): self.assertEqual(parser.extract_tool_calls('{"action":"demo","target":"x","params":99}'),[])
    def test_empty_name(self): self.assertEqual(parser.extract_tool_calls('{"function":{"arguments":{}}}'),[])
    def test_bad_string_args(self): self.assertEqual(parser.extract_tool_calls('{"name":"demo","arguments":"[1,2]"}'),[])
    def test_redact(self): self.assertEqual(red['safe_origin']('https://foo:bar@example.com/private?token=abc#x'),'https://example.com')
    def test_bad_origin(self): self.assertEqual(red['safe_origin']('not a URL'),'unknown-origin')
    def test_schema(self):
        with sqlite3.connect(':memory:') as db:
            db.executescript(schema)
            db.executescript(schema)
            rows=db.execute("select name from sqlite_master where type='table'").fetchall()
            self.assertTrue({'conversations','task_steps','tasks','browser_history'}.issubset({r[0] for r in rows}))
    def test_fuzz(self):
        rng=random.Random(42)
        values=[None,False,True,0,1,-1,{},[],[1],{'abc':1},'test','{"k":2}','']
        for _ in range(1000):
            obj={rng.choice(['name','tool','action','function']):rng.choice(values),rng.choice(['arguments','params','parameters','args']):rng.choice(values),'target':rng.choice(values)}
            for action in parser.extract_tool_calls(json.dumps(obj)):
                self.assertTrue(isinstance(action['name'],str) and action['name'].strip())
                self.assertIsInstance(action['arguments'],dict)

if __name__ == "__main__":
    unittest.main(verbosity=2)
