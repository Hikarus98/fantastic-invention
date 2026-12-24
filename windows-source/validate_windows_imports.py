"""Windows source-only integration validation. Uses installed deps but no actual devices, accounts or network."""
import pathlib, tempfile, shutil, sys, types, os, importlib, socket, urllib.request, subprocess, ast, io
from unittest.mock import patch

def denied(*args, **kwargs):
    raise AssertionError("External or hardware action blocked in validation")

def main(source=None):
    source=pathlib.Path(source or pathlib.Path(__file__).resolve().parent).resolve()
    stage=pathlib.Path(tempfile.mkdtemp(prefix="aria-source-validation-")).resolve()
    paths=[]
    for p in (source/"aria").rglob("*.py"):
        rel=p.relative_to(source)
        if any(v in rel.parts for v in ("tests","open_jarvis","integrations","__pycache__")) or rel.as_posix()=="aria/voice/voice_assistant.py":
            continue
        dest=(stage/rel).resolve()
        assert p.resolve().is_relative_to(source) and dest.is_relative_to(stage)
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(p,dest)
        ast.parse(dest.read_text(encoding="utf-8-sig"))
        paths.append(rel)
    os.chdir(stage)
    sys.path.insert(0,str(stage))
    names=["pyautogui","pygetwindow","pyperclip","sounddevice","mss"]
    for mod in names:
        sys.modules[mod]=types.ModuleType(mod)
    modules=sorted({p.with_suffix("").as_posix().replace("/",".").removesuffix(".__init__") for p in paths})
    with patch("socket.socket.connect",denied),patch("socket.create_connection",denied),patch("urllib.request.urlopen",denied),patch("subprocess.Popen",denied),patch("os.system",denied):
        for name in modules:
            importlib.import_module(name)
        from aria.tools.registry import registry,RiskLevel,ToolRegistry,ToolDefinition
        sensitive=["browser_open","browser_navigate","browser_search","browser_new_tab","browser_read_page","browser_click","browser_fill","remote_control_execute","remote_control_screenshot","launch_application","search_files","read_file","write_file","copy_file","move_file","delete_file","create_zip_archive","powershell_execute","powershell_execute_dangerous","run_python_script","capture_screenshot","ocr_screen","mouse_click","mouse_scroll","keyboard_type","keyboard_hotkey","list_windows","focus_window","inspect_ui_elements"]
        for name in sensitive:
            tool=registry.get_tool(name)
            assert tool and tool.risk_level==RiskLevel.CONFIRM_REQUIRED,name
            outcome=registry.execute(name,{},user_approved=False)
            assert not outcome["success"] and outcome.get("blocked"),name
        from aria.core.agent import agent
        from aria.mcp.manager import mcp_manager
        assert not agent.task_manager._running
        assert not mcp_manager.clients
        r=ToolRegistry()
        r.register_tool(ToolDefinition(name="synthetic_failure",description="test",parameters={},func=lambda:{"success":False}))
        assert not r.execute("synthetic_failure",{})["success"]
        assert not r.execute("synthetic_failure",[])["success"]
        r.register_tool(ToolDefinition(name="synthetic_success",description="test",parameters={},func=lambda:{"value":1}))
        assert r.execute("synthetic_success",{})["verified"] is False
        from aria.remote.client import RemoteAriaClient
        client=RemoteAriaClient()
        assert not client.execute_remote_tool("dummy",{})["success"]
        assert not client.get_remote_screenshot()["success"]
        from aria.mcp.configuration import load_mcp_servers
        with patch("pathlib.Path.exists",return_value=False),patch("pathlib.Path.home",side_effect=AssertionError("unrelated config")):
            assert load_mcp_servers()=={}
        for malformed in ("[]",'{"mcpServers":[]}','{"mcpServers":{"x":null}}'):
            with patch("pathlib.Path.exists",return_value=True),patch("builtins.open",return_value=io.StringIO(malformed)):
                assert load_mcp_servers()=={}
    print("Import checks:",len(modules))
    print("Sensitive tool approval checks:",len(sensitive))
    print("Additional registry, startup, remote and MCP checks: 11")
    print("No hardware, browsing, external communications or real personal data accessed.")
    print("Temporary isolated copy:",stage)

if __name__=="__main__":
    main(sys.argv[1] if len(sys.argv)>1 else None)
