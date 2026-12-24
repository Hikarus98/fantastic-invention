"""
Autonomous Browser Agent for ARIA.
Executes multi-step web research, navigates pages, extracts information,
and synthesizes findings into structured reports.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Dict, List, Optional

from aria.tools.registry import registry, RiskLevel
from .playwright_engine import browser_engine

logger = logging.getLogger("aria.browser.agent")


# --- Register Tools with Central Tool Registry ---

@registry.register(
    name="browser_open",
    description="Launch the automated browser (Firefox / Chromium) and open home page.",
    parameters={"type": "object", "properties": {}},
    risk_level=RiskLevel.CONFIRM_REQUIRED,
    category="browser"
)
def tool_browser_open() -> Dict[str, Any]:
    page = browser_engine.start()
    return {"status": "OPEN", "url": page.url, "title": page.title()}


@registry.register(
    name="browser_navigate",
    description="Navigate the browser to a destination URL.",
    parameters={
        "type": "object",
        "properties": {
            "url": {"type": "string", "description": "The target website URL"}
        },
        "required": ["url"]
    },
    risk_level=RiskLevel.CONFIRM_REQUIRED,
    category="browser"
)
def tool_browser_navigate(url: str) -> Dict[str, Any]:
    return browser_engine.navigate(url)


@registry.register(
    name="browser_search",
    description="Search the web using Google or DuckDuckGo.",
    parameters={
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "Search keywords or question"},
            "engine": {"type": "string", "enum": ["google", "duckduckgo"], "description": "Search engine (default 'google')"}
        },
        "required": ["query"]
    },
    risk_level=RiskLevel.CONFIRM_REQUIRED,
    category="browser"
)
def tool_browser_search(query: str, engine: str = "google") -> Dict[str, Any]:
    return browser_engine.search(query, engine=engine)


@registry.register(
    name="browser_new_tab",
    description="Open a new browser tab, optionally navigating to a URL.",
    parameters={
        "type": "object",
        "properties": {
            "url": {"type": "string", "description": "Optional URL to load in the new tab"}
        }
    },
    risk_level=RiskLevel.CONFIRM_REQUIRED,
    category="browser"
)
def tool_browser_new_tab(url: Optional[str] = None) -> Dict[str, Any]:
    page = browser_engine.new_tab(url)
    return {"tab_index": len(browser_engine._pages) - 1, "url": page.url}


@registry.register(
    name="browser_read_page",
    description="Extract main text content and clickable links from current webpage.",
    parameters={
        "type": "object",
        "properties": {
            "max_characters": {"type": "integer", "description": "Max text characters to extract (default 8000)"}
        }
    },
    risk_level=RiskLevel.CONFIRM_REQUIRED,
    category="browser"
)
def tool_browser_read_page(max_characters: int = 8000) -> Dict[str, Any]:
    return browser_engine.extract_text(max_chars=max_characters)


@registry.register(
    name="browser_click",
    description="Click a webpage element matching a CSS or text selector.",
    parameters={
        "type": "object",
        "properties": {
            "selector": {"type": "string", "description": "CSS selector or text selector (e.g. 'button#submit', 'text=Sign In')"}
        },
        "required": ["selector"]
    },
    risk_level=RiskLevel.CONFIRM_REQUIRED,
    category="browser"
)
def tool_browser_click(selector: str) -> Dict[str, Any]:
    return browser_engine.click(selector)


@registry.register(
    name="browser_fill",
    description="Fill an input field on the page with text.",
    parameters={
        "type": "object",
        "properties": {
            "selector": {"type": "string", "description": "CSS or name selector"},
            "text": {"type": "string", "description": "Text value to fill"},
            "press_enter": {"type": "boolean", "description": "Whether to press Enter after typing"}
        },
        "required": ["selector", "text"]
    },
    risk_level=RiskLevel.CONFIRM_REQUIRED,
    category="browser"
)
def tool_browser_fill(selector: str, text: str, press_enter: bool = False) -> Dict[str, Any]:
    return browser_engine.type_text(selector, text, press_enter=press_enter)


class BrowserAgent:
    """Multi-step research and automated web workflow orchestrator."""

    def __init__(self, engine=None):
        self.engine = engine or browser_engine

    def execute_research(self, topic: str, max_sites: int = 3) -> Dict[str, Any]:
        """Perform end-to-end web search and summarize key findings."""
        logger.info("Starting web research on topic: %s", topic)
        search_res = self.engine.search(topic)
        page_info = self.engine.extract_text()

        findings = []
        links_to_visit = [
            l["href"] for l in page_info.get("links", [])
            if l["href"].startswith("http") and "google.com" not in l["href"]
        ][:max_sites]

        for link in links_to_visit:
            try:
                logger.info("Visiting candidate source: %s", link)
                nav_res = self.engine.navigate(link)
                content = self.engine.extract_text(max_chars=3000)
                findings.append({
                    "url": link,
                    "title": content.get("title", ""),
                    "summary_sample": content.get("content", "")[:600]
                })
            except Exception as e:
                logger.warning("Failed to visit %s: %s", link, e)

        return {
            "topic": topic,
            "search_url": search_res.get("url"),
            "sources_visited": len(findings),
            "findings": findings
        }


browser_agent = BrowserAgent()
