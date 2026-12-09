"""Load and validate the explicit application allow-list used by the CLI."""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path, PureWindowsPath
from typing import Any

_APP_KEY = re.compile(r"^[a-zA-Z0-9_-]{1,40}$")


@dataclass(frozen=True, slots=True)
class AppSpec:
    """A single explicitly configured Windows application."""

    key: str
    name: str
    executable: str
    process: str


def default_config_path() -> Path:
    """Return a per-user config path without assuming a username or install directory."""
    if os.name == "nt":
        root = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    else:
        root = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return root / "HermesOperatorKit" / "apps.json"


def _validate_app(key: str, value: Any) -> AppSpec:
    if not _APP_KEY.fullmatch(key):
        raise ValueError(f"Invalid app key {key!r}; use 1-40 letters, numbers, '_' or '-'.")
    if not isinstance(value, dict):
        raise ValueError(f"App {key!r} must be an object.")

    name = value.get("name", key)
    executable = value.get("exe")
    process = value.get("process")
    if not isinstance(name, str) or not name.strip():
        raise ValueError(f"App {key!r} requires a non-empty 'name'.")
    if not isinstance(executable, str) or not executable.strip():
        raise ValueError(f"App {key!r} requires a non-empty 'exe' path.")
    if not isinstance(process, str) or not process.strip():
        raise ValueError(f"App {key!r} requires a non-empty 'process' name.")

    expanded_exe = os.path.expandvars(executable.strip())
    native_path = Path(expanded_exe).expanduser()
    windows_path = PureWindowsPath(expanded_exe)
    if not native_path.is_absolute() and not windows_path.is_absolute():
        raise ValueError(f"App {key!r}: 'exe' must be an absolute path.")
    if windows_path.suffix.lower() != ".exe":
        raise ValueError(f"App {key!r}: 'exe' must point to an .exe file.")
    canonical_exe = str(native_path) if os.name == "nt" else str(windows_path)

    process_name = Path(process.strip()).name.lower()
    if not process_name.endswith(".exe"):
        raise ValueError(f"App {key!r}: 'process' must be an executable filename, e.g. app.exe.")

    return AppSpec(
        key=key,
        name=name.strip(),
        executable=canonical_exe,
        process=process_name,
    )


def load_registry(path: str | Path) -> dict[str, AppSpec]:
    """Load an app allow-list. No shell commands or argument strings are accepted."""
    config_path = Path(path).expanduser()
    try:
        raw = json.loads(config_path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError as exc:
        raise FileNotFoundError(
            f"App config not found: {config_path}. Run 'hermes-gui init-config' first."
        ) from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in {config_path}: {exc}") from exc

    if not isinstance(raw, dict) or not isinstance(raw.get("apps"), dict):
        raise ValueError("Config must contain an object named 'apps'.")
    if not raw["apps"]:
        raise ValueError("The 'apps' allow-list is empty; add at least one application.")

    return {key: _validate_app(key, value) for key, value in raw["apps"].items()}


def write_example_config(path: str | Path, *, overwrite: bool = False) -> Path:
    """Create a starter configuration; refuse to overwrite an existing file."""
    target = Path(path).expanduser()
    if target.exists() and not overwrite:
        raise FileExistsError(f"Refusing to overwrite existing config: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    example = {
        "apps": {
            "notepad": {
                "name": "Notepad",
                "exe": r"C:\Windows\System32\notepad.exe",
                "process": "notepad.exe",
            }
        }
    }
    target.write_text(json.dumps(example, indent=2) + "\n", encoding="utf-8")
    return target
