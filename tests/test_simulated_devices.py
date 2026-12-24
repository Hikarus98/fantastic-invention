"""Offline unit tests of device boundaries. These do not assert real hardware readiness."""
from types import SimpleNamespace
import sys
import queue
from unittest.mock import Mock, MagicMock, patch

import numpy as np
import pytest

from aria import audio_input, speech, voice, wake
from aria import windows_control as wc, windows_automation as wa
from aria.actions import execute_action
from aria.skills import SkillRegistry
from aria.task_runner import Step, TaskRunner, StepStatus


def test_microphone_missing_dependency(monkeypatch):
    monkeypatch.setitem(sys.modules, "sounddevice", None)
    with pytest.raises(RuntimeError, match="Mic support"):
        audio_input.record_until_silence()
    with pytest.raises(RuntimeError, match="Wake listening"):
        wake.WakeWordListener(lambda _:False, lambda:None).run()


def test_faster_whisper_missing_dependency(monkeypatch):
    monkeypatch.setitem(sys.modules, "faster_whisper", None)
    with pytest.raises(RuntimeError, match="Speech support"):
        voice.transcribe_audio(np.zeros(8, dtype=np.float32))


def test_synthetic_audio_transcription(monkeypatch):
    model = Mock()
    model.transcribe.return_value = ([SimpleNamespace(text=" first "), SimpleNamespace(text="second ")], None)
    factory = Mock(return_value=model)
    monkeypatch.setitem(sys.modules, "faster_whisper", SimpleNamespace(WhisperModel=factory))
    waveform = np.zeros(8, dtype=np.float32)
    assert voice.transcribe_audio(waveform, language="te") == "first second"
    assert speech.Transcriber().transcribe("synthetic.wav", language="en") == "first second"
    factory.assert_called_with("small", device="auto", compute_type="int8")
    model.transcribe.assert_called_with("synthetic.wav", language="en", vad_filter=True)


def test_blank_transcription_does_not_route():
    with patch("aria.voice.record_until_silence", return_value=np.ones(4)), patch(
        "aria.voice.transcribe_audio", return_value=""
    ), patch("aria.voice.route_command") as route:
        assert voice.listen_and_route() == ("", None)
        route.assert_not_called()


def test_audio_capture_silence_after_synthetic_speech(monkeypatch):
    # Deterministic time and supplied samples; no microphone is opened.
    def input_stream(**kwargs):
        callback = kwargs["callback"]
        callback(np.ones((4,1), dtype=np.float32), 4, None, True)
        callback(np.zeros((4,1), dtype=np.float32), 4, None, False)
        return MagicMock()
    monkeypatch.setitem(sys.modules, "sounddevice", SimpleNamespace(InputStream=input_stream))
    clock = Mock(side_effect=[0, 0.1, 0.2, 0.3, 1.5])
    monkeypatch.setattr(audio_input.time, "monotonic", clock)
    audio = audio_input.record_until_silence()
    np.testing.assert_array_equal(audio, [1,1,1,1,0,0,0,0])


def test_audio_capture_silent_stream_times_out(monkeypatch):
    monkeypatch.setitem(sys.modules, "sounddevice", SimpleNamespace(InputStream=MagicMock()))
    monkeypatch.setattr(audio_input.time, "monotonic", Mock(side_effect=[0, 1, 13]))
    fake_queue = Mock()
    fake_queue.get.side_effect = queue.Empty
    monkeypatch.setattr(audio_input.queue, "Queue", Mock(return_value=fake_queue))
    assert audio_input.record_until_silence().size == 0


def test_wake_capture_overflow_cooldown_and_shutdown(monkeypatch):
    stream = MagicMock()
    listener = wake.WakeWordListener(lambda chunk: bool(chunk[0]), Mock(), cooldown_seconds=2)
    samples = iter([(np.ones((4,1)), True), (np.zeros((4,1)), False),
                    (np.ones((4,1)), False), (np.ones((4,1)), False), (np.ones((4,1)), False)])
    stream.read.side_effect = lambda _: next(samples)
    def callback():
        if listener.on_wake.call_count == 2:
            listener.stop()
    listener.on_wake.side_effect = callback
    input_stream = MagicMock()
    input_stream.return_value.__enter__.return_value = stream
    monkeypatch.setitem(sys.modules, "sounddevice", SimpleNamespace(InputStream=input_stream))
    monkeypatch.setattr(wake.time, "monotonic", Mock(side_effect=[10,11,13]))
    listener.run()
    assert listener.on_wake.call_count == 2
    assert stream.stop.call_count == 2
    assert stream.start.call_count == 1


def test_windows_allowlist_and_process_verification(monkeypatch):
    monkeypatch.setattr(wc.platform, "system", lambda:"Windows")
    monkeypatch.setattr(wc.subprocess, "run", Mock(return_value=SimpleNamespace(stdout='"notepad.exe","101"')))
    monkeypatch.setattr(wc.subprocess, "Popen", Mock())
    assert wc.launch_app("notepad").verified
    assert not wc.launch_app("unknown").success
    assert not wc.is_app_running("unknown")
    monkeypatch.setattr(wc.subprocess, "run", Mock(side_effect=OSError("unavailable")))
    assert not wc.is_app_running("notepad")
    result = wc.launch_app("notepad", verify_timeout=0)
    assert result.success and not result.verified


def test_windows_launch_failure_and_non_windows(monkeypatch):
    monkeypatch.setattr(wc.platform, "system", lambda:"Linux")
    assert not wc.launch_app("notepad").success
    monkeypatch.setattr(wc.platform, "system", lambda:"Windows")
    monkeypatch.setattr(wc.subprocess, "Popen", Mock(side_effect=OSError("missing")))
    monkeypatch.setattr(wc.os, "startfile", Mock(side_effect=OSError("fallback failed")), raising=False)
    assert not wc.launch_app("notepad").success


def test_windows_explicit_launch_and_install_mock(tmp_path, monkeypatch):
    exe = tmp_path / "mock.exe"
    exe.write_bytes(b"not an executable")
    process = Mock(pid=42)
    process.poll.side_effect = [None, 1]
    popen = Mock(return_value=process)
    monkeypatch.setattr(wa.sys, "platform", "win32")
    monkeypatch.setattr(wa.subprocess, "Popen", popen)
    monkeypatch.setattr(wa.time, "sleep", Mock())
    assert not wa.launch_program(str(tmp_path / "missing.exe")).success
    assert wa.launch_program(str(exe)).success
    assert not wa.launch_program(str(exe)).success
    assert wa.run_installer(str(exe), approved=True).success
    assert all(call.kwargs["shell"] is False for call in popen.call_args_list)
    popen.side_effect = OSError("failed to spawn")
    assert not wa.launch_program(str(exe)).success
    assert not wa.run_installer(str(exe), approved=True).success


def test_windows_explicit_process_checks_and_rejects_nonweb(monkeypatch, tmp_path):
    monkeypatch.setattr(wa.sys, "platform", "win32")
    run = Mock(return_value=SimpleNamespace(stdout='"mock.exe","42"'))
    monkeypatch.setattr(wa.subprocess, "run", run)
    assert wa.process_running("mock.exe").success
    assert not wa.process_running("unknown.exe").success
    assert not wa.process_running("").success
    run.side_effect = OSError("unavailable")
    assert not wa.process_running("mock.exe").success
    assert not wa.installed_executable([str(tmp_path / "missing")]).success
    assert not wa.download_file("file:///not-allowed", str(tmp_path / "new")).success


def test_invalid_registry_arguments_and_execution_failure():
    assert not execute_action("open_application").success
    with pytest.raises(ValueError):
        SkillRegistry().register("", "invalid", lambda:None)
    report = TaskRunner().run([Step("failed", lambda: False, lambda: True)])
    assert report.steps[0].status == StepStatus.FAILED
    assert not report.succeeded
