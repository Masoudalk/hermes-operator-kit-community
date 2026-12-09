# Hermes Operator Kit

A safety-focused Windows desktop automation toolkit with deterministic GUI controls and verification primitives.

This public edition extracts the reusable GUI-control layer from the author's original local operator toolkit, removes device-specific paths and private operator state, and keeps the runtime allow-listed and local-first.

> **Status: early development (0.1.0).** Automated tests validate configuration and packaging behavior. Live GUI integration tests must be run on a Windows desktop with the target application installed. This project does not claim broad adoption or production certification.

## Features

- Explicit JSON allow-list of applications.
- Window discovery by process name and top-level window ownership.
- Input operations require the configured application to already be in the foreground; no automated clicking or focus stealing.
- Launch with `shell=False` and duplicate-window detection.
- Graceful close through `WM_CLOSE` only.
- Clipboard-based text entry and sentinel-based text verification.
- CLI for list, status, launch, close, clear, type, verify, and a focused smoke test.

## Safety properties

- No `shell=True` or arbitrary shell command interface.
- No force-kill APIs.
- No automatic clicking of "Don't Save" or other destructive dialog controls.
- Text input and clearing require foreground-app validation; clearing also requires `--confirm`.
- No network listener, telemetry, API-key handling, or model-provider integration.
- Only applications explicitly present in the local allow-list can be launched.

See [docs/safety-model.md](docs/safety-model.md).

## Requirements

- Windows 10 or Windows 11.
- Python 3.11 or later.

## Install

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install .
```

For development:

```powershell
python -m pip install -e ".[dev]"
```

## Configure

Create a per-user starter configuration:

```powershell
hermes-gui init-config
```

The default path is `%APPDATA%\HermesOperatorKit\apps.json`. You can choose another location with `--config`.

Example:

```json
{
  "apps": {
    "notepad": {
      "name": "Notepad",
      "exe": "C:\\Windows\\System32\\notepad.exe",
      "process": "notepad.exe"
    }
  }
}
```

Only absolute `.exe` paths are accepted. The `process` value must be an executable filename such as `notepad.exe`.

## CLI examples

```powershell
hermes-gui list
hermes-gui status notepad
hermes-gui launch notepad
hermes-gui type notepad "Example text" --confirm
hermes-gui verify notepad "Example text"
hermes-gui clear notepad --confirm
hermes-gui close notepad
```

Before running `type`, `verify`, or `clear`, manually focus the intended application and place the caret in the intended text field. `type` and `clear` require the additional `--confirm` flag. These commands do not click, change focus, or identify an application-specific editor control.

Use `test` for a basic launch, duplicate-prevention, and graceful-close smoke test. Close any existing instance of the configured app manually before running it:

```powershell
hermes-gui test notepad
```

## Verification

On Windows:

```powershell
ruff check src tests
pytest -q
hermes-gui test notepad
```

GitHub Actions runs lint and unit tests on `windows-latest`. A green CI run does not replace a live smoke test on the target desktop.

## Project provenance

This public edition is maintained by `Masoudalk` and is based on the author's original Hermes Operator Kit work. The initial public release is a cleaned and refactored edition; device-specific memories, handoff notes, private policies, and local runtime logs are intentionally not included.

## License

MIT. See [LICENSE](LICENSE).
