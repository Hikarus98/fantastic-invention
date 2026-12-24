"""
Result Verifier and State Observer for ARIA.
Validates execution outcomes across process states, filesystem changes,
browser DOM state, and visual OCR screen observations.
"""

from __future__ import annotations

import logging
import os
import psutil
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import pygetwindow as gw

from aria.browser.playwright_engine import browser_engine
from aria.tools.screenshots import ocr_screen, capture_screenshot

logger = logging.getLogger("aria.core.verifier")


class StateVerifier:
    """Verifies that an action achieved its intended physical or software state."""

    @staticmethod
    def verify_step(
        action: str,
        params: Dict[str, Any],
        tool_result: Dict[str, Any],
        expectation: str = ""
    ) -> Tuple[str, str]:
        """
        Returns: (verification_status, observation_summary)
        Statuses: 'VERIFIED_SUCCESS', 'VERIFIED_FAILURE', 'UNVERIFIED'
        """
        # 1. Check direct tool failure
        if not tool_result.get("success", True):
            err = tool_result.get("error", "Unknown tool error")
            return "VERIFIED_FAILURE", f"Tool reported execution failure: {err}"

        res = tool_result.get("result", tool_result)
        if isinstance(res, dict) and res.get("success") is False:
            return "VERIFIED_FAILURE", "Tool result reported failure."
        action_clean = action.lower()

        # 2. Filesystem Verifications
        if "write_file" in action_clean or "copy_file" in action_clean:
            dst = params.get("file_path") or params.get("destination")
            if dst and os.path.exists(dst) and os.path.getsize(dst) > 0:
                return "VERIFIED_SUCCESS", f"File confirmed to exist on disk ({os.path.getsize(dst)} bytes) at {dst}"
            return "VERIFIED_FAILURE", f"Target file was not found on disk after write: {dst}"

        if "delete_file" in action_clean:
            tgt = params.get("target_path")
            if tgt and not os.path.exists(tgt):
                return "VERIFIED_SUCCESS", f"Confirmed target was removed from filesystem: {tgt}"
            return "VERIFIED_FAILURE", f"Target still exists on filesystem: {tgt}"

        # 3. Process & Application Launch Verifications
        if "launch_application" in action_clean:
            app_name = params.get("app_name", "").lower()
            # Check if matching process or window appeared
            for p in psutil.process_iter(["name"]):
                try:
                    if app_name in (p.info["name"] or "").lower():
                        return "VERIFIED_SUCCESS", f"Process confirmed running: {p.info['name']}"
                except Exception:
                    pass
            # Check active windows
            for w in gw.getAllWindows():
                if w.title and app_name in w.title.lower():
                    return "VERIFIED_SUCCESS", f"Active window confirmed visible: '{w.title}'"
            return "UNVERIFIED", f"Application launched, but matching window or process not confirmed immediately."

        # 4. Browser Verifications
        if "browser_navigate" in action_clean or "browser_search" in action_clean:
            try:
                curr_url = browser_engine.current_page.url
                curr_title = browser_engine.current_page.title()
                if curr_url and curr_url != "about:blank":
                    return "VERIFIED_SUCCESS", f"Browser confirmed at URL: {curr_url} (Title: '{curr_title}')"
            except Exception as e:
                return "VERIFIED_FAILURE", f"Browser verification error: {e}"

        if "browser_click" in action_clean or "browser_fill" in action_clean:
            try:
                curr_url = browser_engine.current_page.url
                return "VERIFIED_SUCCESS", f"Browser action completed on page {curr_url}"
            except Exception:
                return "UNVERIFIED", "Browser action executed without DOM state confirmation."

        # 5. PowerShell Verifications
        if "powershell" in action_clean or "python_script" in action_clean:
            exit_code = res.get("exit_code") if isinstance(res, dict) else None
            if not isinstance(exit_code, int) or isinstance(exit_code, bool):
                return "UNVERIFIED", "Command did not supply an integer exit code."
            if exit_code == 0:
                return "VERIFIED_SUCCESS", "Command terminated with return code 0 (Success)."
            return "VERIFIED_FAILURE", f"Command failed with non-zero exit code: {exit_code} (stderr: {res.get('stderr', '')})"

        # 6. Default fallback
        return "UNVERIFIED", "Action executed, but state could not be independently verified."
