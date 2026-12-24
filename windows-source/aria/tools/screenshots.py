"""
Screenshot and Visual OCR Subsystem for ARIA.
Captures screen regions, detects text using RapidOCR with coordinates,
and saves visual artifacts for step verification.
"""

from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import mss
import numpy as np
from PIL import Image

from aria.config.settings import settings
from .registry import registry, RiskLevel

logger = logging.getLogger("aria.tools.screenshots")

_ocr_engine = None


def get_ocr_engine():
    global _ocr_engine
    if _ocr_engine is None:
        try:
            from rapidocr import RapidOCR
            _ocr_engine = RapidOCR()
        except Exception as e:
            logger.warning("RapidOCR initialization failed: %s", e)
    return _ocr_engine


@registry.register(
    name="capture_screenshot",
    description="Capture full desktop or active window screenshot and return file path.",
    parameters={
        "type": "object",
        "properties": {
            "monitor_index": {"type": "integer", "description": "Monitor index to capture (default 1 for primary)"},
            "save_name": {"type": "string", "description": "Optional custom filename prefix"}
        }
    },
    risk_level=RiskLevel.CONFIRM_REQUIRED,
    category="vision"
)
def capture_screenshot(monitor_index: int = 1, save_name: Optional[str] = None) -> Dict[str, Any]:
    settings.screenshots_dir.mkdir(parents=True, exist_ok=True)
    ts = int(time.time() * 1000)
    prefix = save_name or "screen"
    out_path = settings.screenshots_dir / f"{prefix}_{ts}.png"

    with mss.mss() as sct:
        monitors = sct.monitors
        idx = monitor_index if monitor_index < len(monitors) else 1
        mon = monitors[idx]
        shot = sct.grab(mon)
        img = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
        img.save(out_path)

    return {
        "screenshot_path": str(out_path),
        "width": img.width,
        "height": img.height,
        "monitor": idx
    }


@registry.register(
    name="ocr_screen",
    description="Run OCR on the current screen to locate text and its pixel bounding boxes.",
    parameters={
        "type": "object",
        "properties": {
            "query_text": {"type": "string", "description": "Optional substring to filter OCR detections"}
        }
    },
    risk_level=RiskLevel.CONFIRM_REQUIRED,
    category="vision"
)
def ocr_screen(query_text: Optional[str] = None) -> List[Dict[str, Any]]:
    # Capture current screen first
    shot_info = capture_screenshot()
    img_path = shot_info["screenshot_path"]

    ocr = get_ocr_engine()
    if not ocr:
        return []

    try:
        results, _ = ocr(img_path)
    except Exception as e:
        logger.error("OCR execution failed: %s", e)
        return []

    detections = []
    if results:
        q_lower = query_text.lower() if query_text else None
        for item in results:
            box = item[0]  # [[x1, y1], [x2, y2], [x3, y3], [x4, y4]]
            text = item[1]
            conf = float(item[2])

            if q_lower and q_lower not in text.lower():
                continue

            xs = [pt[0] for pt in box]
            ys = [pt[1] for pt in box]
            cx = int(sum(xs) / 4)
            cy = int(sum(ys) / 4)

            detections.append({
                "text": text,
                "confidence": round(conf, 2),
                "center": [cx, cy],
                "box": box
            })

    return detections
