# ARIA / AREON / Methavi — Windows source validation (increment 1)

This directory holds three independently validated modules from the Windows development version: tool-call parser, diagnostic redaction, and SQLite schema. It is an incremental source-only sync, not a complete Windows application or replacement for the existing package.

On Windows Python 3.12.10, 11 standalone regression checks passed, including 1,000 deterministic malformed-call cases. The parser now rejects non-object argument payloads and missing tool names rather than returning invalid calls or raising TypeError. All 86 local current Python files passed syntax validation, but the other modules still need dependency, privacy and runtime review.

Run these self-contained tests with `python windows-source/test_safe_modules.py`. No actual conversation data, credentials, recordings, logs, databases, backups, or runtime state are included. The schema is structure only. GUI, remote execution, voice and live model features are not validated or included in this increment.
