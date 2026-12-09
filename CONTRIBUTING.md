# Contributing

1. Open an issue before large changes so the behavior and safety boundary can be discussed.
2. Keep changes narrow and add tests for configuration parsing or behavior changes.
3. Do not add telemetry, remote access, credential handling, or destructive dialog automation without a separate design discussion.
4. Run `ruff check src tests` and `pytest -q` before opening a pull request.
5. Describe Windows versions and reproduction steps for OS-specific changes.
