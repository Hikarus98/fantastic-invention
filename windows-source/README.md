# ARIA / AREON / Methavi — Windows source validation

Source-only incremental sync from the Windows development version, without replacing the existing package. Included modules: tool-call parser, diagnostic redaction, SQLite schema and storage manager, and desktop request validation. These are standalone checks; this is not a complete Windows application.

- All 86 current Python files passed syntax validation before incremental fixes.
- 11 offline core regression checks passed, including 1,000 malformed inputs.
- Five offline desktop guard test groups passed (credential-targeted fields are rejected, file-picker operation preserves its action discriminator, invalid picker modes and boolean coordinates are rejected).
- Five storage checks passed with synthetic in-memory data (connection closure, foreign-key enforcement, conversation, task and preference persistence). No actual user database was accessed.
- The file-picker consumer was adjusted locally; its live desktop integration and other runtime modules are not included or validated yet.

```text
python windows-source/test_safe_modules.py
python windows-source/test_desktop_guard.py
python windows-source/test_storage.py
```

No actual conversation data, credentials, recordings, logs, databases, backups or runtime state are included. No UI, model, microphone, account, external network or actual file-picker actions were performed.

## Planner and execution safeguards

12 additional offline checks passed: preserve structured plan metadata, reject unregistered tools and unknown fallback goals, fail closed on missing or nested failure results, block empty plans, preserve cancellation, stop after blocked/unverified actions, and avoid implicit screenshots. Tests use mocks, no desktop or network actions.

Run `python windows-source/test_core_safety.py`. These modules rely on the remaining Windows runtime dependencies for real execution; not a complete application.

## Remote configuration and authentication

12 additional synthetic checks passed. The unvalidated remote listener now defaults to loopback, requires an explicit key, rejects built-in/empty secrets, verifies payload and token expiration, and refuses remote execution or screenshot endpoints pending independent local user authorization. The test suite mocks binding and requests, does not start a server, and never reads the user's real environment or secrets. Remote control remains intentionally disabled.

Run `python windows-source/test_remote_safety.py`. Current total: 45 offline regression checks.

## Ollama model transport and routing

12 additional mocked checks passed in Windows: safe endpoint validation, malformed model lists and tool calls, streaming completion, context size, installed model selection and ordinary responses. No real model, external endpoint or account contacted. Cumulative Windows-source tests: 57. The prior exact public branch passed all 45 offline tests and 79 original package tests on a separate clean Linux checkout. The complete application still requires live device/dependency validation.

Run `python windows-source/test_model_transport.py`.
