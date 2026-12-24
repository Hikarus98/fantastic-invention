"""Ollama transport and model configuration tests with mocked I/O only."""
import pathlib,types,sys,runpy,unittest,json,io
from unittest.mock import patch

ROOT=pathlib.Path(__file__).resolve().parent if "__file__" in globals() and __file__!="<stdin>" else pathlib.Path.cwd()
def stub(name,**attrs):
    m=types.ModuleType(name); m.__dict__.update(attrs); sys.modules[name]=m; return m
def load(name,path):
    m=stub(name,__file__=str(ROOT/path)); m.__package__=name.rsplit(".",1)[0]
    exec(compile((ROOT/path).read_text(encoding="utf-8"),str(path),"exec"),m.__dict__); return m
cfg=types.SimpleNamespace(ollama_base_url="http://localhost:11434",ollama_model="synthetic",ollama_timeout=10,ollama_context_tokens=1024,ollama_keep_alive="1m",ollama_fallback_model="",ai_provider="ollama",update_model=lambda v:None)
stub("aria.config.settings",settings=cfg)
stub("aria.ai.tool_parser",ToolParser=runpy.run_path(str(ROOT/"aria/ai/tool_parser.py"))["ToolParser"])
B=load("aria.ai.ollama","aria/ai/ollama.py").OllamaBrain
R=load("aria.ai.model_router","aria/ai/model_router.py").ModelRouter
Config=load("jarvis.config.ollama","jarvis/config/ollama.py").OllamaConfig
def response(obj): return io.BytesIO(json.dumps(obj).encode())
MESSAGES=[{"role":"user","content":"test"}]
class TestModel(unittest.TestCase):
    def test_bad_endpoint(self):
        with self.assertRaises(ValueError): B(base_url="file:///example")
    def test_model_list(self):
        data={"models":[None,{"name":"sample","details":{"capabilities":["tools"]}}]}
        with patch("urllib.request.urlopen",return_value=response(data)):
            self.assertEqual(B().get_available_models(),data["models"][1:])
    def test_invalid_native_call(self):
        with patch("urllib.request.urlopen",return_value=response({"message":{"content":"","tool_calls":[{"function":{"name":"","arguments":[]}}]}})):
            self.assertEqual(B().chat(MESSAGES,max_retries=0)["tool_calls"],[])
    def test_missing_done(self):
        with patch("urllib.request.urlopen",return_value=io.BytesIO(b'{"message":{"content":"partial"}}\n')),patch("time.sleep"):
            with self.assertRaises(RuntimeError): B().chat(MESSAGES,stream=True,max_retries=0)
    def test_oversized(self):
        with self.assertRaises(ValueError): B()._prune_context([{"role":"user","content":"x"*100}],max_chars=10)
    def test_normal(self):
        with patch("urllib.request.urlopen",return_value=response({"message":{"content":"hello"}})):
            self.assertEqual(B().chat(MESSAGES,max_retries=0)["content"],"hello")
    def test_complete_stream(self):
        with patch("urllib.request.urlopen",return_value=io.BytesIO(b'{"message":{"content":"hi"},"done":true}\n')):
            self.assertEqual(B().chat(MESSAGES,stream=True,max_retries=0)["content"],"hi")
    def brain(self):
        return types.SimpleNamespace(model="existing",get_available_models=lambda:[{"name":"existing"},{"name":"other"}])
    def test_blank_model(self):
        brain=self.brain(); self.assertFalse(R(brain).switch_model("")); self.assertEqual(brain.model,"existing")
    def test_missing_model(self):
        brain=self.brain(); self.assertFalse(R(brain).switch_model("missing")); self.assertEqual(brain.model,"existing")
    def test_valid_model(self):
        brain=self.brain(); self.assertTrue(R(brain).switch_model("other")); self.assertEqual(brain.model,"other")
    def test_config_invalid_endpoints(self):
        for endpoint in ("file:///example","https://user:pass@example.com/"):
            with self.subTest(endpoint=endpoint),self.assertRaises(ValueError):
                Config.from_env({"VA_OLLAMA_URL":endpoint})
    def test_config_default(self):
        self.assertTrue(Config.from_env({}).url.startswith("http://localhost"))
if __name__=="__main__":
    unittest.main(verbosity=2)
