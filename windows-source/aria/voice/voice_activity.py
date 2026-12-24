"""
Voice Activity Detection (VAD) and Microphone Capture for ARIA.
Records audio from default WASAPI input with silence detection.
"""

from __future__ import annotations

import logging
import time
import wave
from pathlib import Path
from typing import Optional

import numpy as np
import sounddevice as sd

from aria.config.settings import settings

logger = logging.getLogger("aria.voice.vad")


def record_until_silence(
    sample_rate: int = 16000,
    silence_threshold: float = 0.015,
    silence_duration: float = 1.2,
    max_duration: float = 15.0
) -> Optional[str]:
    """Record microphone audio until user stops speaking; return wav path."""
    settings.data_dir = settings.db_path.parent
    out_wav = settings.data_dir / "latest_voice_input.wav"

    audio_chunks = []
    silent_time = 0.0
    start_time = time.time()
    has_spoken = False

    chunk_size = int(sample_rate * 0.1)  # 100ms chunks

    def callback(indata, frames, time_info, status):
        audio_chunks.append(indata.copy())

    with sd.InputStream(samplerate=sample_rate, channels=1, dtype="float32", blocksize=chunk_size, callback=callback):
        while time.time() - start_time < max_duration:
            time.sleep(0.1)
            if not audio_chunks:
                continue

            recent_chunk = audio_chunks[-1]
            energy = np.sqrt(np.mean(recent_chunk**2))

            if energy > silence_threshold:
                has_spoken = True
                silent_time = 0.0
            elif has_spoken:
                silent_time += 0.1
                if silent_time >= silence_duration:
                    break

    if not has_spoken or not audio_chunks:
        return None

    full_audio = np.concatenate(audio_chunks, axis=0)
    # Convert float32 to int16
    int16_audio = (full_audio * 32767).astype(np.int16)

    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(int16_audio.tobytes())

    return str(out_wav)
