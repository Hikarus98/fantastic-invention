"""
Speech Output (TTS) for ARIA.
Provides clean, non-blocking spoken responses and task status announcements.
"""

from __future__ import annotations

import logging
import threading
from typing import Optional

logger = logging.getLogger("aria.voice.tts")

_tts_lock = threading.Lock()
_engine = None


def _get_engine():
    global _engine
    if _engine is None:
        try:
            import pyttsx3
            _engine = pyttsx3.init()
            _engine.setProperty("rate", 175)
            _engine.setProperty("volume", 0.9)
        except Exception as e:
            logger.warning("pyttsx3 init failed: %s", e)
    return _engine


def speak(text: str, blocking: bool = False) -> None:
    """Announce text verbally."""
    if not text:
        return

    def _speak_worker():
        with _tts_lock:
            eng = _get_engine()
            if eng:
                try:
                    eng.say(text)
                    eng.runAndWait()
                except Exception as e:
                    logger.debug("TTS error: %s", e)

    if blocking:
        _speak_worker()
    else:
        threading.Thread(target=_speak_worker, daemon=True).start()
