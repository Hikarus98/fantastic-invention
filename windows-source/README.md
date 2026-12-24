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

## Modular Windows package sync

The source-only Windows package was expanded to 41 Python modules after isolated import verification using the existing Windows Python 3.13 environment. All 41 imports succeeded with device and network calls blocked; 29 sensitive registry operations were denied before dispatch without approval; 11 additional startup/registry/remote/config checks passed. Background worker and MCP connection no longer start on import; tool dispatch requires an explicit per-action approval callback for sensitive operations. The dashboard does not grant blanket approval. There are no credentials, actual user files, databases, recordings, caches or archives in this snapshot.

The Windows package is a development snapshot, not a production release. Device actions, real Ollama inference, GUI interactions, voice capture/playback and third-party integrations are not live-tested. Remote command/screenshot endpoints are deliberately blocked. Legacy root voice assistant and external integrations are not included. The original package in `src/aria/` remains unchanged.

To repeat the integration validation on Windows with the project's dependencies installed: `python windows-source/validate_windows_imports.py`. It copies only the modular source to an isolated temporary directory, creates synthetic state there, and blocks all network, process, and desktop operations.

## NVIDIA NOCA (optional)

ARIA includes a read-only NOCA task observer, following the [official NOCA CLI guide](https://docs.nvidia.com/noca/docs/docs/cli-reference). It is disabled by default, accepts only a sandbox ID and a task ID, and never creates a sandbox, links a target, starts a task, approves a tool, or sends a controller action. NOCA requires a separately configured supported Linux/WSL2/macOS operator and OpenShell/Docker; the Windows app itself does not provide that host runtime. No NOCA runtime has been installed or linked in this project. Run on the configured operator host only, with an existing task:

```sh
python -m aria.noca_observer --enable --sandbox YOUR_SANDBOX --task-id YOUR_TASK
```

The exact-call approval guard is inspired by [NVIDIA's five controls](https://research.nvidia.com/ai-security/five-controls-help-keep-computer-use-agents-within-scope), not a replacement for NOCA's independent sandbox/controller authorization. It validates an explicit callback against the reviewed argument snapshot, fails closed if it changes, and never retries unverified actions. A reported NOCA completed state does not by itself establish independently verified results.

## AI Provider / API Key

Open `aria_gui.py` (System → AI Provider / API Key) or the modular dashboard (Settings). Local Ollama is default. Select NVIDIA NIM or OpenAI, enter a provider model ID and your key in the masked field, press Save key securely, then select the cloud planner only if you explicitly agree to send text prompts to that provider. Keys are saved to Windows Credential Manager through WinVaultKeyring, not source, logs or GitHub. The app never auto-falls back to a paid provider. Inference uses official fixed HTTPS endpoints, [NVIDIA NIM](https://docs.api.nvidia.com/nim/reference/llm-apis) and OpenAI; live inference has not been tested with a real key. Costs/quota depend on your provider account. The API dialog was tested offscreen using a synthetic key backend and blocked network access. Direct GUI sensitive actions use one exact approval. Autonomous unrestricted access remains disabled.

New standalone tests: `python windows-source/test_noca_observer.py`, `python windows-source/test_exact_approval.py`, `python windows-source/test_cloud_planner.py`. The prior 57 standalone tests and 79 original tests passed on exact commit 138cb85; the updated suite adds 28 offline tests (85 total Windows-source standalone checks). Separate legacy source-copy validation passed 67 existing tests with synthetic GPU and speech mocks; personal profile and legacy job modules were not published. Real microphone, provider credentials, paid API, NOCA/remote target and live application execution remain unverified.
