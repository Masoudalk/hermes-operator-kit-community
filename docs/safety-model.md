# Safety model

Hermes Operator Kit is a local desktop automation utility. It is not a remote administration service and does not include a network listener, telemetry collector, model API client, or credential store.

## Default boundaries

- Applications must be explicitly listed in the user's `apps.json` allow-list.
- The launcher accepts one executable path from that allow-list; it does not accept shell fragments or arbitrary argument strings.
- Processes are started with `shell=False`.
- Graceful close sends `WM_CLOSE` to visible top-level windows.
- The toolkit never calls `TerminateProcess`, `taskkill /F`, `Process.kill()`, or equivalent force-termination APIs.
- The toolkit never clicks a dialog button such as "Don't Save". If a close request is blocked by a dialog, it reports `STILL_OPEN_CHECK_APP_DIALOG` and leaves the decision to the user.
- Typing, verification, and clearing operate only when the configured application is already the foreground process. The toolkit does not click controls or steal focus.
- `type` and `clear` require an explicit `--confirm` flag; `clear` sends Ctrl+A and Delete to the currently focused control.
- Text entry and verification use clipboard text temporarily and restore the prior text clipboard value when one was available. Non-text clipboard formats are not preserved.
- The verify operation uses a sentinel to avoid treating a failed copy as a successful text match.

## User responsibility

GUI automation can still change documents or application state. Review the configured executable paths, keep important work saved, and run `type`, `verify`, and `clear` only after manually focusing the intended application and placing the caret in the intended control. Confirm the target before using `clear`.

## Out of scope

The project does not bypass application permissions, UAC, security prompts, authentication, endpoint protection, or operating-system safeguards.
