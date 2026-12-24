"""Offline checks of remote configuration and authentication; never bind a server."""
import pathlib,sys,types,os,time,io,unittest
from unittest.mock import patch

ROOT=pathlib.Path(__file__).resolve().parent if "__file__" in globals() and __file__!="<stdin>" else pathlib.Path.cwd()
def stub(name,**attrs):
    m=types.ModuleType(name)
    m.__dict__.update(attrs)
    sys.modules[name]=m
    return m
def load(name,path):
    m=stub(name,__file__=str(ROOT/path))
    m.__package__=name.rsplit(".",1)[0]
    exec(compile((ROOT/path).read_text(encoding="utf-8"),str(path),"exec"),m.__dict__)
    return m

with patch("pathlib.Path.mkdir"),patch("pathlib.Path.exists",return_value=False),patch.dict(os.environ,{},clear=True):
    config=load("aria.config.settings","aria/config/settings.py")
auth=load("aria.remote.authentication","aria/remote/authentication.py")
stub("aria.tools.registry",registry=types.SimpleNamespace(execute=lambda *a,**kw:(_ for _ in ()).throw(AssertionError("remote execution attempted"))))
server=load("aria.remote.server","aria/remote/server.py")
KEY="synthetic-test-key-not-a-production-key"

class TestRemoteSafety(unittest.TestCase):
    def setUp(self):
        config.settings.remote_auth_key=""
    def test_loopback_default(self):
        self.assertEqual(config.settings.remote_host,"127.0.0.1")
    def test_no_default_key(self):
        self.assertEqual(config.settings.remote_auth_key,"")
    def test_empty_key_invalid(self):
        self.assertFalse(auth.valid_secret_key(""))
    def test_placeholder_invalid(self):
        self.assertFalse(auth.valid_secret_key("aria_secure_key_change_in_production"))
    def test_empty_key_rejected(self):
        with self.assertRaises(ValueError):
            auth.generate_auth_token("")
    def test_valid_signature(self):
        with patch("time.time",return_value=1000):
            token,_=auth.generate_auth_token(KEY,"example")
            self.assertTrue(auth.verify_auth_token(token,KEY,"example"))
    def test_changed_payload(self):
        with patch("time.time",return_value=1000):
            token,_=auth.generate_auth_token(KEY,"example")
            self.assertFalse(auth.verify_auth_token(token,KEY,"changed"))
    def test_expired_token(self):
        with patch("time.time",return_value=1000):
            token,_=auth.generate_auth_token(KEY,"example")
        with patch("time.time",return_value=1100):
            self.assertFalse(auth.verify_auth_token(token,KEY,"example"))
    def test_missing_key_server(self):
        with patch.object(server,"HTTPServer",side_effect=AssertionError("must not bind")):
            with self.assertRaises(ValueError): server.RemoteAriaServer(host="127.0.0.1").start()
    def test_public_bind_rejected(self):
        config.settings.remote_auth_key=KEY
        with patch.object(server,"HTTPServer",side_effect=AssertionError("must not bind")):
            with self.assertRaises(ValueError): server.RemoteAriaServer(host="0.0.0.0").start()
    def check_route(self,route):
        config.settings.remote_auth_key=KEY
        body="{}"; token,_=auth.generate_auth_token(KEY,body); responses=[]
        handler=types.SimpleNamespace(headers={"X-ARIA-Auth":token,"Content-Length":str(len(body))},rfile=io.BytesIO(body.encode()),path=route,_respond=lambda data,status=200:responses.append((data,status)))
        server.RemoteAgentHandler.do_POST(handler)
        self.assertEqual(responses[0][1],403)
        self.assertFalse(responses[0][0]["success"])
    def test_execute_route_blocked(self): self.check_route("/api/execute")
    def test_screenshot_route_blocked(self): self.check_route("/api/screenshot")

if __name__=="__main__":
    unittest.main(verbosity=2)
