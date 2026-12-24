"""
Universal Playwright Browser Engine for ARIA.
Supports Firefox, Chromium, Chrome, and Edge with persistent sessions,
tab management, visual/DOM inspection, form automation, and download tracking.
"""

from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from playwright.sync_api import sync_playwright, Browser, BrowserContext, Page

from aria.config.settings import settings
from aria.database.storage import storage

logger = logging.getLogger("aria.browser.engine")


class PlaywrightEngine:
    """Manages persistent browser automation sessions."""

    def __init__(self):
        self._pw = None
        self._browser: Optional[Browser] = None
        self._context: Optional[BrowserContext] = None
        self._pages: List[Page] = []
        self._active_index: int = 0

    def start(self, browser_type: Optional[str] = None, headless: Optional[bool] = None) -> Page:
        b_type = (browser_type or settings.browser_type).lower()
        is_headless = settings.browser_headless if headless is None else headless

        if self._browser and self._context and self._pages:
            try:
                # Test active page
                _ = self.current_page.url
                return self.current_page
            except Exception:
                self.close()

        self._pw = sync_playwright().start()

        # Select browser driver
        if b_type == "firefox":
            launcher = self._pw.firefox
        elif b_type in ("chromium", "chrome", "edge"):
            launcher = self._pw.chromium
        else:
            launcher = self._pw.firefox

        args = []
        profile_dir = settings.browser_user_data_dir
        profile_dir.mkdir(parents=True, exist_ok=True)

        try:
            self._context = launcher.launch_persistent_context(
                user_data_dir=str(profile_dir),
                headless=is_headless,
                viewport={"width": 1366, "height": 768},
                args=args
            )
            self._pages = self._context.pages
            if not self._pages:
                self._pages.append(self._context.new_page())
            self._active_index = 0
            logger.info("Launched %s browser session (headless=%s)", b_type, is_headless)
            return self.current_page
        except Exception as e:
            logger.warning("Persistent context failed, launching standard browser: %s", e)
            self._browser = launcher.launch(headless=is_headless, args=args)
            self._context = self._browser.new_context(viewport={"width": 1366, "height": 768})
            page = self._context.new_page()
            self._pages = [page]
            self._active_index = 0
            return page

    @property
    def current_page(self) -> Page:
        if not self._pages or self._active_index >= len(self._pages):
            return self.start()
        return self._pages[self._active_index]

    def navigate(self, url: str) -> Dict[str, Any]:
        page = self.current_page
        if not url.startswith("http://") and not url.startswith("https://"):
            url = "https://" + url

        resp = page.goto(url, wait_until="domcontentloaded", timeout=30000)
        time.sleep(1.0)
        title = page.title()
        status = resp.status if resp else 200

        storage.log_browser_op(url=url, action="NAVIGATE", title=title, summary=f"HTTP {status}")
        return {
            "url": page.url,
            "title": title,
            "status": status,
            "login_state": self.detect_login_state(),
            "captcha_detected": self.detect_captcha()
        }

    def search(self, query: str, engine: str = "google") -> Dict[str, Any]:
        if engine.lower() == "duckduckgo":
            url = f"https://duckduckgo.com/?q={query}"
        else:
            url = f"https://www.google.com/search?q={query}"
        return self.navigate(url)

    def new_tab(self, url: Optional[str] = None) -> Page:
        if not self._context:
            self.start()
        new_p = self._context.new_page()
        self._pages.append(new_p)
        self._active_index = len(self._pages) - 1
        if url:
            self.navigate(url)
        return new_p

    def switch_tab(self, index: int) -> bool:
        if 0 <= index < len(self._pages):
            self._active_index = index
            self._pages[index].bring_to_front()
            return True
        return False

    def close_current_tab(self) -> None:
        if self._pages:
            p = self._pages.pop(self._active_index)
            try:
                p.close()
            except Exception:
                pass
            self._active_index = max(0, len(self._pages) - 1)

    def click(self, selector: str) -> Dict[str, Any]:
        page = self.current_page
        page.wait_for_selector(selector, timeout=8000)
        page.click(selector)
        time.sleep(0.5)
        return {"clicked_selector": selector, "current_url": page.url}

    def type_text(self, selector: str, text: str, press_enter: bool = False) -> Dict[str, Any]:
        page = self.current_page
        page.wait_for_selector(selector, timeout=8000)
        page.fill(selector, text)
        if press_enter:
            page.press(selector, "Enter")
            time.sleep(1.0)
        return {"selector": selector, "typed": text}

    def extract_text(self, max_chars: int = 10000) -> Dict[str, Any]:
        page = self.current_page
        title = page.title()
        url = page.url
        body = page.inner_text("body")
        trimmed = body[:max_chars].strip()

        # Extract links
        links = []
        try:
            for a in page.query_selector_all("a[href]")[:25]:
                href = a.get_attribute("href")
                t = a.inner_text().strip()
                if href and t:
                    links.append({"text": t, "href": href})
        except Exception:
            pass

        return {
            "title": title,
            "url": url,
            "content": trimmed,
            "links": links
        }

    def take_screenshot(self, save_path: Optional[str] = None) -> str:
        page = self.current_page
        ts = int(time.time() * 1000)
        path = save_path or str(settings.screenshots_dir / f"browser_{ts}.png")
        page.screenshot(path=path)
        return path

    def detect_login_state(self) -> bool:
        page = self.current_page
        try:
            # Check for common signout/logout indicators
            body = page.inner_text("body").lower()
            return any(k in body for k in ["log out", "sign out", "my account", "dashboard", "profile"])
        except Exception:
            return False

    def detect_captcha(self) -> bool:
        page = self.current_page
        try:
            html = page.content().lower()
            return any(c in html for c in ["recaptcha", "hcaptcha", "cf-turnstile", "verify you are human", "robot challenge"])
        except Exception:
            return False

    def close(self) -> None:
        try:
            if self._context:
                self._context.close()
            if self._browser:
                self._browser.close()
            if self._pw:
                self._pw.stop()
        except Exception:
            pass
        self._pw = None
        self._browser = None
        self._context = None
        self._pages = []
        self._active_index = 0


browser_engine = PlaywrightEngine()
