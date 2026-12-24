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
