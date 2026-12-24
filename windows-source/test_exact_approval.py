"""Synthetic NOCA-inspired exact-call approval regression checks."""
import pathlib
import runpy
import unittest

ROOT=pathlib.Path(__file__).resolve().parent
authorize=runpy.run_path(str(ROOT/"aria/core/approval.py"))["authorize_exact_action"]

class ExactApprovalTests(unittest.TestCase):
    def test_no_callback(self): self.assertIsNone(authorize("tool",{},None))
    def test_denied(self): self.assertIsNone(authorize("tool",{},lambda n,a:False))
    def test_truthy_not_approval(self): self.assertIsNone(authorize("tool",{},lambda n,a:"yes"))
    def test_approved_snapshot(self):
        args={"items":[1]}
        out=authorize("tool",args,lambda n,a:True)
        self.assertEqual(out,args)
        self.assertIsNot(out,args)
        out["items"].append(2)
        self.assertEqual(args,{"items":[1]})
    def test_review_mutation(self):
        self.assertIsNone(authorize("tool",{"x":1},lambda n,a:(a.update(x=2) or True)))
    def test_original_mutation(self):
        args={"x":1}
        self.assertIsNone(authorize("tool",args,lambda n,a:(args.update(x=2) or True)))
    def test_callback_error(self):
        def bad(*a): raise RuntimeError("synthetic")
        self.assertIsNone(authorize("tool",{},bad))
    def test_invalid_json(self):
        self.assertIsNone(authorize("tool",{"x":float("nan")},lambda n,a:True))
if __name__=="__main__": unittest.main(verbosity=2)
