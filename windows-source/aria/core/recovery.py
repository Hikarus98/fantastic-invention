"""
Error Recovery and Intelligent Retries for ARIA.
Provides automated remediation when execution steps fail or are unverified.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Callable, Dict, Optional, Tuple

from aria.browser.playwright_engine import browser_engine

logger = logging.getLogger("aria.core.recovery")


class RecoveryManager:
    """Selects and applies recovery tactics based on step failure modes."""

    @staticmethod
    def attempt_recovery(
        action: str,
        params: Dict[str, Any],
        error_msg: str,
        retry_num: int = 1
    ) -> Tuple[bool, Dict[str, Any], str]:
        """
        Attempts to remediate step failure.
        Returns: (should_retry: bool, modified_params: dict, recovery_notes: str)
        """
        action_clean = action.lower()

        # Strategy 1: Browser Navigation Timeout or Network Glitch
        if "browser" in action_clean:
            if "timeout" in error_msg.lower() or "net::" in error_msg.lower():
                logger.info("Recovery: Reloading browser page...")
                try:
                    browser_engine.current_page.reload()
                    time.sleep(2.0)
                    return True, params, "Reloaded active page before retry."
                except Exception:
                    pass

        # Strategy 2: Window Focus Failure
        if "focus_window" in action_clean:
            # Try waiting for window to initialize
            time.sleep(1.5)
            return True, params, "Retried after 1.5s delay to allow window to finish rendering."

        # Strategy 3: Standard backoff
        if retry_num <= 2:
            time.sleep(1.0 * retry_num)
            return True, params, f"Retrying with exponential backoff ({retry_num}/2)."

        return False, params, "Exhausted all automated recovery strategies."
