"""
Faster-Whisper Speech Recognition for ARIA.
Provides robust Telugu (??????) and English transcription, CUDA-to-CPU fallback,
and Telugu/Hindi mis-classification mitigation.
"""

from __future__ import annotations

import logging
import re
import threading
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

logger = logging.getLogger("aria.voice.stt")

TELUGU_RE = re.compile(r"[\u0C00-\u0C7F]")

_model_lock = threading.Lock()
_whisper_model = None


def get_whisper_model(model_size: str = "small"):
    global _whisper_model
    with _model_lock:
        if _whisper_model is None:
            from faster_whisper import WhisperModel
            try:
                # Try CUDA float16 / int8
                logger.info("Loading Faster-Whisper '%s' on CUDA...", model_size)
                _whisper_model = WhisperModel(model_size, device="cuda", compute_type="int8")
            except Exception as e:
                logger.warning("CUDA unavailable for Whisper (%s), falling back to CPU.", e)
                _whisper_model = WhisperModel(model_size, device="cpu", compute_type="int8")
    return _whisper_model


class SpeechRecognizer:
    """Transcription engine supporting bilingual Telugu/English input."""

    def __init__(self, model_size: str = "small"):
        self.model_size = model_size

    def transcribe_audio_file(self, audio_path: str) -> Dict[str, Any]:
        """Transcribe a recorded audio file with language correction."""
        p = Path(audio_path).resolve()
        if not p.exists():
            return {"text": "", "language": "en", "confidence": 0.0}

        model = get_whisper_model(self.model_size)
        segments, info = model.transcribe(
            str(p),
            beam_size=5,
            vad_filter=True,
            vad_parameters=dict(min_silence_duration_ms=500)
        )

        text_pieces = []
        for s in segments:
            text_pieces.append(s.text.strip())

        raw_text = " ".join(text_pieces).strip()
        detected_lang = info.language
        lang_prob = info.language_probability

        # Telugu vs Hindi mis-classification guard
        # Whisper often confuses Telugu spoken audio with Hindi (or vice versa)
        if detected_lang == "hi":
            # If the output text actually has Telugu Unicode characters or typical phonetic markers
            telugu_chars = len(TELUGU_RE.findall(raw_text))
            if telugu_chars > 0:
                logger.info("Corrected language classification from 'hi' to 'te' based on script analysis.")
                detected_lang = "te"

        return {
            "text": raw_text,
            "detected_language": detected_lang,
            "language_probability": round(lang_prob, 2),
            "duration": round(info.duration, 2)
        }
