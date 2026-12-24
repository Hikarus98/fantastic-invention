"""Mocked planner and executor tests; no desktop, shell, browser or real storage access."""
import ast
import pathlib
import runpy
import sys
import types
import unittest

ROOT = pathlib.Path(__file__).resolve().parent if "__file__" in globals() else pathlib.Path.cwd()

def stub(name, **attrs):
    m=types.ModuleType(name)
    m.__dict__.update(attrs)
    sys.modules[name]=m
    return m

parser=runpy.run_path(str(ROOT/'aria/ai/tool_parser.py'))['ToolParser']
stub('aria.ai.tool_parser',ToolParser=parser)
stub('aria.ai.ollama',OllamaBrain=object)
fake_reg=types.SimpleNamespace(get_tool=lambda n:object() if n in {'get_system_status','browser_search','list_windows'} else None)
stub('aria.tools.registry',registry=fake_reg)
stub('psutil',process_iter=lambda _:[])
stub('pygetwindow',getAllWindows=lambda:[])
stub('aria.browser.playwright_engine',browser_engine=types.SimpleNamespace())
def forbidden_screenshot(*args,**kwargs):
    raise AssertionError('unexpected screenshot')
stub('aria.tools.screenshots',ocr_screen=lambda:None,capture_screenshot=forbidden_screenshot)
def load(name,path):
    mod=stub(name)
    mod.__package__='aria.core'
    exec(compile((ROOT/path).read_text(encoding='utf-8'),str(path),'exec'),mod.__dict__)
    return mod
pm=load('aria.core.planner','aria/core/planner.py')
vm=load('aria.core.verifier','aria/core/verifier.py')
statuses=[]; calls=[]
store=types.SimpleNamespace(update_task_status=lambda tid,status,*a,**kw:statuses.append(status),add_task_step=lambda **kw:1,update_step_result=lambda *a,**kw:None)
stub('aria.database.storage',storage=store)
stub('aria.core.recovery',RecoveryManager=types.SimpleNamespace(attempt_recovery=lambda *a,**kw:(_ for _ in ()).throw(AssertionError('unexpected retry'))))
am=load('aria.core.approval','aria/core/approval.py')
em=load('aria.core.executor','aria/core/executor.py')
P=pm.TaskPlanner; V=vm.StateVerifier; E=em.TaskExecutor

class TestCore(unittest.TestCase):
    def setUp(self):
        statuses.clear()
        calls.clear()
        fake_reg.get_tool=lambda n:object() if n in {'get_system_status','browser_search','list_windows'} else None
    def plan(self,content):
        return P(types.SimpleNamespace(chat=lambda *a,**kw:{'content':content})).create_plan('sample')
    def test_metadata(self):
        a=self.plan('{"steps":[{"action":"browser_search","parameters":{"query":"sample"},"description":"Lookup","verification":"loaded"}]}')
        self.assertEqual(a.steps[0].parameters,{'query':'sample'})
        self.assertEqual(a.steps[0].description,'Lookup')
        self.assertEqual(a.steps[0].verification_expectation,'loaded')
    def test_unknown_tool(self):
        self.assertEqual(self.plan('{"steps":[{"action":"unknown_tool","parameters":{}}]}').steps,[])
    def test_unknown_fallback(self):
        self.assertEqual(P(types.SimpleNamespace())._fallback_plan('unrecognized request'),[])
    def test_missing_exit(self):
        self.assertEqual(V.verify_step('powershell_execute',{}, {'success':True})[0],'UNVERIFIED')
    def test_nested_failure(self):
        self.assertEqual(V.verify_step('demo',{}, {'success':True,'result':{'success':False}})[0],'VERIFIED_FAILURE')
    def test_unsupported(self):
        self.assertEqual(V.verify_step('example',{}, {'success':True})[0],'UNVERIFIED')
    def test_exit_zero(self):
        self.assertEqual(V.verify_step('powershell_execute',{}, {'success':True,'result':{'exit_code':0}})[0],'VERIFIED_SUCCESS')
    def test_empty_plan(self):
        self.assertEqual(E().execute_plan(pm.ExecutionPlan('1','empty'))['status'],'BLOCKED')
    def test_cancel(self):
        q=pm.ExecutionPlan('2','cancelled',[pm.PlanStep('x','demo')])
        inst=E(); inst.should_stop=True
        self.assertEqual(inst.execute_plan(q)['status'],'CANCELLED')
    def test_blocked_stops(self):
        fake_reg.get_tool=lambda n:types.SimpleNamespace(risk_level=types.SimpleNamespace(value='CONFIRM_REQUIRED'))
        fake_reg.execute=lambda *a,**kw:calls.append(a)
        q=pm.ExecutionPlan('3','blocked',[pm.PlanStep('x','demo'),pm.PlanStep('y','demo')])
        self.assertEqual(E().execute_plan(q)['status'],'BLOCKED')
        self.assertEqual(calls,[])
    def test_unverified_no_repeat(self):
        fake_reg.get_tool=lambda n:types.SimpleNamespace(risk_level=types.SimpleNamespace(value='SAFE'))
        fake_reg.execute=lambda *a,**kw:(calls.append(a) or {'success':True})
        q=pm.ExecutionPlan('4','unverified',[pm.PlanStep('x','demo'),pm.PlanStep('y','demo')])
        self.assertEqual(E().execute_plan(q)['status'],'FAILED')
        self.assertEqual(len(calls),1)
    def test_approval_mutation_denied(self):
        fake_reg.get_tool=lambda n:types.SimpleNamespace(risk_level=types.SimpleNamespace(value='CONFIRM_REQUIRED'))
        fake_reg.execute=lambda *a,**kw:calls.append(a)
        step=pm.PlanStep('x','demo',parameters={'value':1})
        q=pm.ExecutionPlan('5','review',[step])
        self.assertEqual(E(approval_callback=lambda n,a:(a.update(value=2) or True)).execute_plan(q)['status'],'BLOCKED')
        self.assertEqual(calls,[])
    def test_approved_exact_call_once(self):
        fake_reg.get_tool=lambda n:types.SimpleNamespace(risk_level=types.SimpleNamespace(value='CONFIRM_REQUIRED'))
        fake_reg.execute=lambda name,args,user_approved=False:(calls.append((name,args,user_approved)) or {'success':True,'result':{'exit_code':0}})
        q=pm.ExecutionPlan('6','review',[pm.PlanStep('x','powershell_execute',parameters={'command':'synthetic'})])
        self.assertEqual(E(approval_callback=lambda n,a:True).execute_plan(q)['status'],'COMPLETED')
        self.assertEqual(calls,[('powershell_execute',{'command':'synthetic'},True)])
    def test_no_implicit_screenshot(self):
        tree=ast.parse((ROOT/'aria/core/executor.py').read_text(encoding='utf-8'))
        self.assertFalse(any(isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='capture_screenshot' for n in ast.walk(tree)))

if __name__=='__main__':
    unittest.main(verbosity=2)
