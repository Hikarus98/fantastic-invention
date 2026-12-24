# ARIA validation — 2026-12-24

The audit reproduced a Python syntax error preventing CLI startup and fixed it.
Additional fixes cover command parsing, app routing, URL normalization,
diagnostics, invalid settings and protecting existing destination files.

- 79/79 automated tests passed (39 existing, 40 new regression cases).
- Line coverage: 683/689 statements (99.13%).
- Branch coverage: 150/160 (93.75%).
- Combined line/branch coverage: 98.12%, measured across all 18 source modules.
- CLI entry point and all Python source files verified on Linux.

Run in a Python environment with the project dependencies and `pytest`:

```sh
python -m pytest -q
```

For coverage, install the development-only `coverage` package and run:

```sh
python -m coverage run --branch --source=aria -m pytest -q
python -m coverage report
```

Tests use synthetic temporary SQLite data, simulated device and GUI interactions,
mock HTTP and Windows process calls. Actual Windows desktop operation, physical
microphone, real Ollama model responses, and hardware integration require
separate testing. Coverage is not a guarantee of bug-free or production-ready
software.
