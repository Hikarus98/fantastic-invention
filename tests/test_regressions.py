"""Regression tests for startup, routing, diagnostics, and data preservation."""
from io import BytesIO
from unittest.mock import patch
import subprocess
import sys

import pytest

from aria import main, windows_automation as wa
from aria.browser_control import normalize_url
from aria.router import route_command
from aria.settings import AssistantSettings, SettingsStore
from aria.windows_control import LaunchResult


def test_module_help_starts_without_syntax_error():
    result = subprocess.run([sys.executable, "-m", "aria.main", "--help"],
                            text=True, capture_output=True, check=True)
    assert "--check" in result.stdout


@pytest.mark.parametrize("healthy", [True, False])
def test_cli_diagnostics_exit_status_without_creating_memory(monkeypatch, healthy, capsys):
    monkeypatch.setattr(sys, "argv", ["aria", "--check"])
    with patch("aria.main.OllamaClient.health", return_value=healthy), patch("aria.main.MemoryStore") as memory:
        assert main.main() == (0 if healthy else 1)
        memory.assert_not_called()
    assert ("connected" if healthy else "not reachable") in capsys.readouterr().out


def test_cli_windows_paths_preserved():
    assert main.split_command(r'launch "C:\Program Files\ARIA\aria.exe"') == [
        "launch", r'C:\Program Files\ARIA\aria.exe']
    assert main.split_command(r'download https://example.com/a C:\Temp\a.exe')[-1] == r'C:\Temp\a.exe'


def test_blank_tab_through_real_router_and_browser_helper():
    with patch("aria.browser_control.webbrowser.open", return_value=True) as browser:
        assert route_command("open a new tab").success
        browser.assert_called_once_with("about:blank", new=2)


@pytest.mark.parametrize("value", ["https://", "https://a.example:bad", "https://user@a.example",
                                  "https://a.example\nheader", "javascript:alert(1)", "about:config"])
def test_bad_urls_rejected(value):
    assert normalize_url(value) is None


def test_open_the_app_phrase_strips_suffix():
    with patch("aria.actions.launch_app", return_value=LaunchResult(True, "firefox", "ok")) as launch:
        assert route_command("open the Firefox app").success
        launch.assert_called_once_with("firefox")


@pytest.mark.parametrize("data", ["[]", "null", '{"name": 3, "system_prompt": null}'])
def test_malformed_settings_do_not_crash_prompt(tmp_path, data):
    path = tmp_path / "settings.json"
    path.write_text(data)
    assert SettingsStore(path).load() == AssistantSettings()


def test_download_refuses_existing_file(tmp_path):
    path = tmp_path / "keep.bin"
    path.write_bytes(b"must preserve")
    with patch.object(wa.sys, "platform", "win32"), patch("aria.windows_automation.urllib.request.urlopen") as fetch:
        result = wa.download_file("https://example.com/file", str(path))
    assert not result.success
    assert path.read_bytes() == b"must preserve"
    fetch.assert_not_called()


@pytest.mark.parametrize("payload", [b"", b"synthetic file"])
def test_download_new_file(tmp_path, payload):
    path = tmp_path / "new.bin"
    with patch.object(wa.sys, "platform", "win32"), patch(
        "aria.windows_automation.urllib.request.urlopen", return_value=BytesIO(payload)):
        result = wa.download_file("https://example.com/file", str(path))
    assert result.success == bool(payload)
    if payload:
        assert path.read_bytes() == payload
    else:
        assert not path.exists()


def test_failed_download_removes_only_new_file(tmp_path):
    path = tmp_path / "new.bin"
    with patch.object(wa.sys, "platform", "win32"), patch(
        "aria.windows_automation.urllib.request.urlopen", side_effect=OSError("network failure")):
        result = wa.download_file("https://example.com/file", str(path))
    assert not result.success and not path.exists()
