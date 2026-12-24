"""CLI, local memory, and mocked Ollama integration; no network or real devices."""
import sys
from unittest.mock import Mock, patch

import pytest
import requests

from aria import main, llm
from aria.memory import MemoryStore
from aria.router import CommandResult
from aria.windows_automation import AutomationResult


def run_cli(monkeypatch, inputs, args=()):
    monkeypatch.setattr(sys, "argv", ["aria", *args])
    monkeypatch.setattr("builtins.input", Mock(side_effect=inputs))
    main.main()


def test_cli_chat_and_memory(tmp_path, monkeypatch, capsys):
    # Real temporary database, real command routing, mocked local model transport.
    memory = MemoryStore(tmp_path / "memory.sqlite3")
    with patch("aria.main.MemoryStore", return_value=memory), patch(
        "aria.main.OllamaClient.health", side_effect=[False, True, True]
    ), patch("aria.main.OllamaClient.chat", side_effect=["First reply", "Second reply"]) as chat:
        run_cli(monkeypatch, [" ", "help", "offline?", "Question one", "Question two", "bye"],
                ["--history", "2"])
    output = capsys.readouterr().out
    assert "not reachable" in output
    assert "First reply" in output and "Second reply" in output
    assert [m["content"] for m in memory.recent_messages()] == [
        "help", "Try: open Firefox/Notepad, search for AI news, find ChatGPT, go to example.com, or open a new tab.",
        "Question one", "First reply", "Question two", "Second reply"]
    assert [m["content"] for m in chat.call_args_list[1].kwargs["history"]] == ["Question one", "First reply"]


def test_cli_no_memory_and_recover_from_chat_error(monkeypatch, capsys):
    with patch("aria.main.MemoryStore") as memory, patch("aria.main.OllamaClient.health", return_value=True), patch(
        "aria.main.OllamaClient.chat", side_effect=[RuntimeError("model unavailable"), "recovered"]
    ) as chat:
        run_cli(monkeypatch, ["question", "again", EOFError()], ["--no-memory"])
    memory.assert_not_called()
    assert all(call.kwargs["history"] == [] for call in chat.call_args_list)
    assert "model unavailable" in capsys.readouterr().out


def test_cli_voice_dispatch_and_memory(tmp_path, monkeypatch, capsys):
    memory = MemoryStore(tmp_path / "memory.sqlite3")
    with patch("aria.main.MemoryStore", return_value=memory), patch(
        "aria.voice.listen_and_route",
        side_effect=[("hello", CommandResult(True, True, "handled")), ("", None), RuntimeError("mic missing")]
    ) as listen:
        run_cli(monkeypatch, ["/voice-te", "/voice", "/voice-en", "exit"])
    assert [call.kwargs["language"] for call in listen.call_args_list] == ["te", None, "en"]
    assert [m["content"] for m in memory.recent_messages()] == ["hello", "handled"]
    output = capsys.readouterr().out
    assert "nothing recognized" in output and "mic missing" in output


def test_cli_explicit_actions_and_rejected_install(monkeypatch, capsys):
    with patch("aria.windows_automation.download_file", return_value=AutomationResult(True, "download mock")) as fetch, patch(
        "aria.windows_automation.run_installer", return_value=AutomationResult(False, "approval required")
    ) as install, patch("aria.windows_automation.launch_program", return_value=AutomationResult(True, "launch mock")) as launch, patch(
        "aria.windows_automation.process_running", return_value=AutomationResult(False, "not running")
    ) as process:
        run_cli(monkeypatch, [
            r'/download https://example.com/test "C:\Temp\file.exe"',
            r'/install "C:\Temp\file.exe"', "NO",
            r'/launch "C:\Temp\file.exe"',
            '/check-process test.exe', '/"broken', '/help', 'exit'
        ], ["--no-memory"])
    fetch.assert_called_once_with("https://example.com/test", r"C:\Temp\file.exe")
    install.assert_called_once_with(r"C:\Temp\file.exe", approved=False)
    launch.assert_called_once_with(r"C:\Temp\file.exe")
    process.assert_called_once_with("test.exe")
    assert "action error" in capsys.readouterr().out


@pytest.mark.parametrize("error", [None, requests.ConnectionError("offline")])
def test_ollama_health(monkeypatch, error):
    response = Mock()
    get = Mock(return_value=response, side_effect=error)
    monkeypatch.setattr(llm.requests, "get", get)
    client = llm.OllamaClient()
    assert client.health() == (error is None)
    get.assert_called_once_with(client.config.ollama_host + "/api/tags", timeout=5)
    if error is None:
        response.raise_for_status.assert_called_once()


def test_ollama_chat_explicit_system_prompt(monkeypatch):
    response = Mock()
    response.json.return_value = {"message": {"content": "  response  "}}
    post = Mock(return_value=response)
    monkeypatch.setattr(llm.requests, "post", post)
    client = llm.OllamaClient(timeout=3)
    assert client.chat("prompt", system="custom", history=[{"role":"user","content":5}]) == "response"
    assert post.call_args.kwargs == {
        "json": {"model":client.config.ollama_model, "stream":False,
                 "messages":[{"role":"system","content":"custom"},{"role":"user","content":"prompt"}]},
        "timeout":3}
    response.raise_for_status.assert_called_once()


def test_memory_validation_limits_and_reopen(tmp_path):
    path = tmp_path / "db.sqlite3"
    store = MemoryStore(path)
    with pytest.raises(ValueError):
        store.add_message("system", "invalid")
    with pytest.raises(ValueError):
        store.remember(" ", "invalid")
    store.add_message("user", "one")
    store.add_message("assistant", "two")
    reopened = MemoryStore(path)
    assert reopened.recent_messages(0) == []
    assert reopened.recent_messages(1)[0]["content"] == "two"
    assert reopened.recall("missing") is None
