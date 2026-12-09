"""Command-line interface for the explicitly configured application allow-list."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .registry import default_config_path, load_registry, write_example_config


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="hermes-gui",
        description="Run narrow, allow-listed Windows GUI operations.",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=default_config_path(),
        help="Path to the applications JSON config.",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("config-path", help="Print the default per-user config path.")
    commands.add_parser(
        "init-config", help="Create a starter config; never overwrites an existing file."
    )
    commands.add_parser("list", help="List configured applications.")
    for name in ("status", "launch", "close", "test"):
        command = commands.add_parser(name, help=f"{name.title()} a configured application.")
        command.add_argument("app", help="Application key in the config allow-list.")
    type_parser = commands.add_parser(
        "type", help="Paste text into the foreground configured application."
    )
    type_parser.add_argument("app")
    type_parser.add_argument("text")
    type_parser.add_argument(
        "--confirm",
        action="store_true",
        help="Confirm that the focused field is the intended target.",
    )
    verify_parser = commands.add_parser(
        "verify", help="Copy the focused editor text and compare it."
    )
    verify_parser.add_argument("app")
    verify_parser.add_argument("expected")
    clear_parser = commands.add_parser(
        "clear", help="Select all and delete in the foreground configured application."
    )
    clear_parser.add_argument("app")
    clear_parser.add_argument(
        "--confirm",
        action="store_true",
        help="Confirm that deleting the focused field is intended.",
    )
    return parser


def _load_app(config_path: Path, key: str):
    apps = load_registry(config_path)
    try:
        return apps[key]
    except KeyError as exc:
        choices = ", ".join(sorted(apps))
        raise ValueError(f"Unknown app {key!r}. Configured app keys: {choices}") from exc


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.command == "config-path":
        print(default_config_path())
        return 0
    if args.command == "init-config":
        try:
            print(f"CONFIG_CREATED={write_example_config(args.config)}")
            return 0
        except FileExistsError as exc:
            print(f"ERROR={exc}", file=sys.stderr)
            return 2

    try:
        apps = load_registry(args.config)
        if args.command == "list":
            for key, app in sorted(apps.items()):
                print(f"{key}\t{app.name}\t{app.process}")
            return 0
        app = _load_app(args.config, args.app)
    except (OSError, ValueError) as exc:
        print(f"ERROR={exc}", file=sys.stderr)
        return 2

    try:
        from . import win32

        if args.command == "status":
            windows = win32.app_windows(app.process)
            print(f"RUNNING={str(bool(windows)).lower()}")
            print("PIDS=" + ",".join(str(pid) for pid in sorted({w.pid for w in windows})))
            return 0
        if args.command == "launch":
            ok, pid, code = win32.launch_app(app)
            print(f"PID={pid or ''}\nCODE={code}\nRESULT={'OK' if ok else 'FAIL'}")
            return 0 if ok or code == "ALREADY_RUNNING" else 1
        if args.command == "close":
            ok, pid, code = win32.close_app(app)
            print(f"PID={pid or ''}\nCODE={code}\nRESULT={'OK' if ok else 'FAIL'}")
            return 0 if ok or code == "NOT_RUNNING" else 1
        if args.command == "type":
            ok, code = win32.type_text(app, args.text, confirmed=args.confirm)
            print(f"CODE={code}\nRESULT={'OK' if ok else 'FAIL'}")
            return 0 if ok else 1
        if args.command == "verify":
            ok, _actual, code = win32.verify_text(app, args.expected)
            print(f"CODE={code}\nRESULT={'VERIFIED' if ok else 'FAIL'}")
            return 0 if ok else 1
        if args.command == "clear":
            ok, code = win32.clear_text(app, confirmed=args.confirm)
            print(f"CODE={code}\nRESULT={'OK' if ok else 'FAIL'}")
            return 0 if ok else 1
        if args.command == "test":
            before = win32.app_windows(app.process)
            if before:
                print("RESULT=FAIL\nCODE=APP_ALREADY_RUNNING; close it manually before the test")
                return 1
            launched, pid, launch_code = win32.launch_app(app)
            if not launched:
                print(f"RESULT=FAIL\nCODE={launch_code}")
                return 1
            duplicate_ok, duplicate_pid, duplicate_code = win32.launch_app(app)
            duplicate_blocked = duplicate_code == "ALREADY_RUNNING" and duplicate_pid == pid
            closed, _, close_code = win32.close_app(app)
            passed = duplicate_blocked and closed
            print(
                f"PID={pid}\nLAUNCH={launch_code}\n"
                f"DUPLICATE_BLOCKED={str(duplicate_blocked).lower()}"
                f"\nCLOSE={close_code}\nRESULT={'PASS' if passed else 'FAIL'}"
            )
            return 0 if passed else 1
    except OSError as exc:
        print(f"ERROR={exc}", file=sys.stderr)
        return 2

    print(f"ERROR=Unsupported command: {args.command}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
