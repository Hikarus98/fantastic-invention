"""Mocked credential manager and cloud planning transport (no network or real keys)."""
import pathlib,runpy,unittest,types
from unittest.mock import Mock

ROOT=pathlib.Path(__file__).resolve().parent
mod=runpy.run_path(str(ROOT/"aria/ai/cloud_planner.py"))
Store=mod["ProviderKeyStore"]; Brain=mod["CloudPlannerBrain"]

class FakeVault:
    def __init__(self): self.data={}
    def set_password(self,service,provider,value): self.data[(service,provider)]=value
    def get_password(self,service,provider): return self.data.get((service,provider))
    def delete_password(self,service,provider): self.data.pop((service,provider),None)

class Tests(unittest.TestCase):
    def setUp(self): self.keys=Store(FakeVault())
    def test_save_remove(self):
        self.keys.save("nvidia","synthetic-secret")
        self.assertTrue(self.keys.has("nvidia")); self.assertFalse(self.keys.has("openai"))
        self.keys.remove("nvidia"); self.assertFalse(self.keys.has("nvidia"))
    def test_invalid_provider(self):
        with self.assertRaises(ValueError): self.keys.save("other","synthetic")
    def test_empty_key(self):
        with self.assertRaises(ValueError): self.keys.save("nvidia"," ")
    def test_missing_key_no_request(self):
        session=Mock()
        with self.assertRaises(RuntimeError): Brain("nvidia","model",self.keys,session).chat([{"role":"user","content":"hello"}])
        session.post.assert_not_called()
    def test_fixed_destination(self):
        self.keys.save("nvidia","synthetic-secret")
        session=Mock()
        session.post.return_value=types.SimpleNamespace(status_code=200,json=lambda:{"choices":[{"message":{"content":"hello"}}]})
        result=Brain("nvidia","model",self.keys,session).chat([{"role":"user","content":"hello"}])
        self.assertEqual(result["content"],"hello")
        self.assertEqual(session.post.call_args.args[0],"https://integrate.api.nvidia.com/v1/chat/completions")
        self.assertFalse(session.post.call_args.kwargs["allow_redirects"])
        self.assertFalse(session.trust_env)
        self.assertEqual(result["tool_calls"],[])
    def test_key_in_prompt_blocked(self):
        self.keys.save("openai","synthetic-secret")
        session=Mock()
        with self.assertRaises(ValueError): Brain("openai","model",self.keys,session).chat([{"role":"user","content":"synthetic-secret"}])
        session.post.assert_not_called()
    def test_http_error_no_leak(self):
        self.keys.save("openai","synthetic-secret")
        session=Mock()
        session.post.return_value=types.SimpleNamespace(status_code=401)
        with self.assertRaisesRegex(RuntimeError,"HTTP 401") as err: Brain("openai","model",self.keys,session).chat([{"role":"user","content":"hello"}])
        self.assertNotIn("synthetic-secret",str(err.exception))
    def test_no_tools(self):
        session=Mock()
        with self.assertRaises(ValueError): Brain("openai","model",self.keys,session).chat([{"role":"user","content":"x"}],tools=[{}])
        session.post.assert_not_called()
if __name__=="__main__": unittest.main(verbosity=2)
