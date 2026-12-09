import json
from pathlib import Path

import pytest

from hermes_operator_kit import win32
from hermes_operator_kit.registry import (
    AppSpec,
    default_config_path,
    load_registry,
    write_example_config,
)


def test_loads_allow_list(tmp_path: Path) -> None:
    config = tmp_path / "apps.json"
    config.write_text(
        json.dumps(
            {
                "apps": {
                    "editor": {
                        "name": "Editor",
                        "exe": r"C:\Tools\editor.exe",
                        "process": "editor.exe",
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    apps = load_registry(config)
    assert apps["editor"].name == "Editor"
    assert apps["editor"].process == "editor.exe"


def test_rejects_relative_executable(tmp_path: Path) -> None:
    config = tmp_path / "apps.json"
    config.write_text(
        json.dumps(
            {
                "apps": {
                    "editor": {
                        "name": "Editor",
                        "exe": "editor.exe",
                        "process": "editor.exe",
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="absolute path"):
        load_registry(config)


def test_rejects_non_exe_path(tmp_path: Path) -> None:
    config = tmp_path / "apps.json"
    config.write_text(
        json.dumps(
            {
                "apps": {
                    "editor": {
                        "name": "Editor",
                        "exe": r"C:\Tools\editor.cmd",
                        "process": "editor.exe",
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match=".exe"):
        load_registry(config)


def test_rejects_invalid_app_key(tmp_path: Path) -> None:
    config = tmp_path / "apps.json"
    config.write_text(
        json.dumps(
            {
                "apps": {
                    "bad key": {
                        "name": "Editor",
                        "exe": r"C:\Tools\editor.exe",
                        "process": "editor.exe",
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="Invalid app key"):
        load_registry(config)


def test_init_config_never_overwrites(tmp_path: Path) -> None:
    config = write_example_config(tmp_path / "apps.json")
    before = config.read_bytes()
    with pytest.raises(FileExistsError):
        write_example_config(config)
    assert config.read_bytes() == before


def test_default_config_is_per_user_and_named() -> None:
    assert default_config_path().name == "apps.json"
    assert default_config_path().parent.name == "HermesOperatorKit"


def test_type_requires_explicit_confirmation() -> None:
    app = AppSpec("editor", "Editor", r"C:\Tools\editor.exe", "editor.exe")
    assert win32.type_text(app, "text") == (False, "CONFIRMATION_REQUIRED")


def test_clear_requires_explicit_confirmation() -> None:
    app = AppSpec("editor", "Editor", r"C:\Tools\editor.exe", "editor.exe")
    assert win32.clear_text(app) == (False, "CONFIRMATION_REQUIRED")
