"""Tests for NOCA status observer; no NOCA executable or service is contacted."""
import pathlib
import runpy
import subprocess
import unittest
from unittest.mock import patch

ROOT=pathlib.Path(__file__).resolve().parent
NocaObserver=runpy.run_path(str(ROOT/"aria/noca_observer.py"))["NocaObserver"]

class TestNOCA(unittest.TestCase):
    def test_disabled(self):
        with patch("subprocess.run") as run:
            self.assertEqual(NocaObserver().inspect("sandbox","task")["reason"],"disabled")
            run.assert_not_called()
    def test_invalid_ids(self):
        with patch("subprocess.run") as run:
            self.assertEqual(NocaObserver(True).inspect("--flag","task")["reason"],"invalid_identifier")
            self.assertEqual(NocaObserver(True).inspect("sandbox","../task")["reason"],"invalid_identifier")
            run.assert_not_called()
    def test_native_windows(self):
        with patch("platform.system",return_value="Windows"),patch("subprocess.run") as run:
            self.assertEqual(NocaObserver(True).inspect("sandbox","task")["reason"],"unsupported_operator_platform")
            run.assert_not_called()
    def test_not_installed(self):
        with patch("platform.system",return_value="Linux"),patch("shutil.which",return_value=None):
            self.assertEqual(NocaObserver(True).inspect("sandbox","task")["reason"],"cli_not_installed")
    def query(self, result):
        with patch("platform.system",return_value="Linux"),patch("shutil.which",return_value="/usr/bin/noca"),patch("subprocess.run",return_value=result) as run:
            output=NocaObserver(True).inspect("sandbox","task")
            self.assertEqual(run.call_args.args[0],["/usr/bin/noca","--output","json","task","status","sandbox","--task-id","task"])
            self.assertFalse(run.call_args.kwargs["shell"])
            self.assertLessEqual(run.call_args.kwargs["timeout"],12)
            return output
    def test_normalize_state(self):
        self.assertEqual(self.query(subprocess.CompletedProcess([],0,'{"status":"awaiting_input","message":"private"}')) ,{"available":True,"state":"awaiting_feedback","completion_verified":False})
    def test_completed_not_verified(self):
        self.assertEqual(self.query(subprocess.CompletedProcess([],0,'{"task":{"state":"completed"}}')) ,{"available":True,"state":"completed","completion_verified":False})
    def test_failed_command(self):
        self.assertEqual(self.query(subprocess.CompletedProcess([],1,'sensitive output'))["reason"],"status_failed")
    def test_malformed_json(self):
        self.assertEqual(self.query(subprocess.CompletedProcess([],0,'not json'))["reason"],"status_unavailable")
    def test_unknown(self):
        self.assertEqual(self.query(subprocess.CompletedProcess([],0,'{"state":"mystery"}'))["reason"],"unrecognized_state")
    def test_timeout(self):
        with patch("platform.system",return_value="Linux"),patch("shutil.which",return_value="/usr/bin/noca"),patch("subprocess.run",side_effect=subprocess.TimeoutExpired("noca",12)):
            self.assertEqual(NocaObserver(True).inspect("sandbox","task")["reason"],"status_unavailable")

if __name__=="__main__":
    unittest.main(verbosity=2)
