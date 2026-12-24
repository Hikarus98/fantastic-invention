"""Headless controller tests: widget adapters are mocks, not a real Tk display."""
from unittest.mock import Mock, patch

from aria import gui
from aria.router import CommandResult


def test_gui_widgets_and_chat_flow(monkeypatch):
    root = Mock()
    root.after.side_effect = lambda ms, callback: callback()
    widget = Mock()
    widget.get.return_value = "   "
    for name in ("Frame", "Label", "Entry", "Text"):
        monkeypatch.setattr(gui.tk, name, Mock(return_value=widget))
    style = Mock()
    style.theme_use.side_effect = gui.tk.TclError("theme unavailable")
    monkeypatch.setattr(gui.ttk, "Style", Mock(return_value=style))
    monkeypatch.setattr(gui.ttk, "Button", Mock(return_value=widget))
    client = Mock()
    client.chat.return_value = "mock response"
    monkeypatch.setattr(gui, "OllamaClient", Mock(return_value=client))
    thread_factory = Mock(side_effect=lambda target, args, daemon: Mock(start=lambda: target(*args)))
    monkeypatch.setattr(gui.threading, "Thread", thread_factory)
    route = Mock(side_effect=[
        CommandResult(True, True, "mock action"),
        CommandResult(False, False, "not a command"),
        RuntimeError("simulated failure"),
    ])
    monkeypatch.setattr(gui, "route_command", route)
    window = gui.ARIAWindow(root)
    window.send()
    thread_factory.assert_not_called()
    for text in ["help", "question", "error"]:
        widget.get.return_value = text
        window.send()
    assert thread_factory.call_count == 3
    client.chat.assert_called_once_with("question")
    messages = [call.args[1] for call in widget.insert.call_args_list]
    assert "mock action\n\n" in messages
    assert "mock response\n\n" in messages
    assert "Error: simulated failure\n\n" in messages
    assert root.after.call_count == 3
    # Verify the actual main function wires the controller and event loop.
    monkeypatch.setattr(gui.tk, "Tk", Mock(return_value=root))
    with patch.object(gui, "ARIAWindow") as controller:
        gui.main()
    controller.assert_called_once_with(root)
    root.mainloop.assert_called_once()
