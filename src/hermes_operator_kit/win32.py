"""Narrow Win32 helpers. GUI input requires an already-focused allow-listed app."""

from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import time
from ctypes import wintypes
from dataclasses import dataclass

import psutil

from .registry import AppSpec

WM_CLOSE = 0x0010
CF_UNICODETEXT = 13
GMEM_MOVEABLE = 0x0002
VK_CONTROL = 0x11
VK_V = 0x56
VK_A = 0x41
VK_C = 0x43
VK_DELETE = 0x2E
KEYEVENTF_KEYUP = 0x0002


@dataclass(frozen=True, slots=True)
class WindowInfo:
    hwnd: int
    pid: int
    visible: bool
    iconic: bool
    title: str


def _user32():
    if sys.platform != "win32":
        raise OSError("Hermes Operator Kit GUI actions are supported on Windows only.")
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.EnumWindows.argtypes = [ctypes.c_void_p, wintypes.LPARAM]
    user32.EnumWindows.restype = wintypes.BOOL
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.GetWindowThreadProcessId.restype = wintypes.DWORD
    user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    user32.GetWindowTextLengthW.restype = ctypes.c_int
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetWindowTextW.restype = ctypes.c_int
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.IsWindowVisible.restype = wintypes.BOOL
    user32.IsIconic.argtypes = [wintypes.HWND]
    user32.IsIconic.restype = wintypes.BOOL
    user32.GetForegroundWindow.argtypes = []
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.PostMessageW.restype = wintypes.BOOL
    user32.keybd_event.argtypes = [wintypes.BYTE, wintypes.BYTE, wintypes.DWORD, ctypes.c_size_t]
    user32.keybd_event.restype = None
    return user32


def _kernel32():
    if sys.platform != "win32":
        raise OSError("Hermes Operator Kit GUI actions are supported on Windows only.")
    return ctypes.WinDLL("kernel32", use_last_error=True)


def process_ids(process_name: str) -> list[int]:
    target = process_name.casefold()
    found: list[int] = []
    for process in psutil.process_iter(["pid", "name"]):
        try:
            name = process.info.get("name")
            if name and name.casefold() == target:
                found.append(int(process.info["pid"]))
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return found


def top_level_windows(pid: int) -> list[WindowInfo]:
    user32 = _user32()
    windows: list[WindowInfo] = []
    enum_proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def callback(hwnd: int, _lparam: int) -> bool:
        owner_pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner_pid))
        if owner_pid.value == pid:
            length = user32.GetWindowTextLengthW(hwnd)
            title_buffer = ctypes.create_unicode_buffer(max(1, length + 1))
            user32.GetWindowTextW(hwnd, title_buffer, len(title_buffer))
            windows.append(
                WindowInfo(
                    hwnd=int(hwnd),
                    pid=pid,
                    visible=bool(user32.IsWindowVisible(hwnd)),
                    iconic=bool(user32.IsIconic(hwnd)),
                    title=title_buffer.value,
                )
            )
        return True

    user32.EnumWindows(enum_proc(callback), 0)
    return windows


def app_windows(process_name: str) -> list[WindowInfo]:
    return [
        window
        for pid in process_ids(process_name)
        for window in top_level_windows(pid)
        if window.visible
    ]


def _active_window_for_app(app: AppSpec) -> WindowInfo | None:
    """Return the foreground window only when it belongs to the configured app."""
    user32 = _user32()
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return None

    owner_pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner_pid))
    if owner_pid.value not in process_ids(app.process):
        return None

    length = user32.GetWindowTextLengthW(hwnd)
    title_buffer = ctypes.create_unicode_buffer(max(1, length + 1))
    user32.GetWindowTextW(hwnd, title_buffer, len(title_buffer))
    return WindowInfo(
        hwnd=int(hwnd),
        pid=int(owner_pid.value),
        visible=bool(user32.IsWindowVisible(hwnd)),
        iconic=bool(user32.IsIconic(hwnd)),
        title=title_buffer.value,
    )


def launch_app(app: AppSpec, timeout: float = 10.0) -> tuple[bool, int | None, str]:
    """Launch one allow-listed executable without a shell or extra arguments."""
    existing_pids = process_ids(app.process)
    if existing_pids:
        return False, existing_pids[0], "ALREADY_RUNNING"

    if not os.path.isfile(app.executable):
        return False, None, "EXECUTABLE_NOT_FOUND"

    try:
        process = subprocess.Popen([app.executable], shell=False, close_fds=True)
    except OSError:
        return False, None, "LAUNCH_FAILED"

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        windows = app_windows(app.process)
        if windows:
            return True, windows[0].pid, "LAUNCHED"
        if process.poll() is not None:
            return False, process.pid, "PROCESS_EXITED_WITHOUT_WINDOW"
        time.sleep(0.2)
    return False, process.pid, "WINDOW_TIMEOUT"


def close_app(app: AppSpec, timeout: float = 8.0) -> tuple[bool, int | None, str]:
    """Request graceful close via WM_CLOSE. Never click dialogs or terminate processes."""
    user32 = _user32()
    windows = app_windows(app.process)
    if not windows:
        return False, None, "NOT_RUNNING"

    pids = sorted({window.pid for window in windows})
    posted = 0
    for window in windows:
        if user32.PostMessageW(window.hwnd, WM_CLOSE, 0, 0):
            posted += 1
    if posted == 0:
        return False, pids[0], "WM_CLOSE_FAILED"

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not app_windows(app.process):
            return True, pids[0], "CLOSED"
        time.sleep(0.2)
    return False, pids[0], "STILL_OPEN_CHECK_APP_DIALOG"


def _send_ctrl_key(key: int) -> None:
    user32 = _user32()
    user32.keybd_event(VK_CONTROL, 0, 0, 0)
    user32.keybd_event(key, 0, 0, 0)
    user32.keybd_event(key, 0, KEYEVENTF_KEYUP, 0)
    user32.keybd_event(VK_CONTROL, 0, KEYEVENTF_KEYUP, 0)
    time.sleep(0.15)


def _send_delete() -> None:
    user32 = _user32()
    user32.keybd_event(VK_DELETE, 0, 0, 0)
    user32.keybd_event(VK_DELETE, 0, KEYEVENTF_KEYUP, 0)
    time.sleep(0.15)


def set_clipboard_text(text: str) -> bool:
    user32 = _user32()
    kernel32 = _kernel32()
    user32.OpenClipboard.argtypes = [wintypes.HWND]
    user32.OpenClipboard.restype = wintypes.BOOL
    user32.EmptyClipboard.argtypes = []
    user32.EmptyClipboard.restype = wintypes.BOOL
    user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
    user32.SetClipboardData.restype = wintypes.HANDLE
    user32.CloseClipboard.argtypes = []
    user32.CloseClipboard.restype = wintypes.BOOL
    kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
    kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalLock.restype = ctypes.c_void_p
    kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalUnlock.restype = wintypes.BOOL
    kernel32.GlobalFree.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalFree.restype = wintypes.HGLOBAL

    if not user32.OpenClipboard(None):
        return False
    handle = None
    try:
        if not user32.EmptyClipboard():
            return False
        data = text.encode("utf-16-le") + b"\x00\x00"
        handle = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(data))
        if not handle:
            return False
        pointer = kernel32.GlobalLock(handle)
        if not pointer:
            kernel32.GlobalFree(handle)
            handle = None
            return False
        ctypes.memmove(pointer, data, len(data))
        kernel32.GlobalUnlock(handle)
        if user32.SetClipboardData(CF_UNICODETEXT, handle):
            handle = None
            return True
        return False
    finally:
        if handle:
            kernel32.GlobalFree(handle)
        user32.CloseClipboard()


def get_clipboard_text() -> str | None:
    user32 = _user32()
    kernel32 = _kernel32()
    user32.OpenClipboard.argtypes = [wintypes.HWND]
    user32.OpenClipboard.restype = wintypes.BOOL
    user32.GetClipboardData.argtypes = [wintypes.UINT]
    user32.GetClipboardData.restype = wintypes.HANDLE
    user32.CloseClipboard.argtypes = []
    user32.CloseClipboard.restype = wintypes.BOOL
    kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalLock.restype = ctypes.c_void_p
    kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalUnlock.restype = wintypes.BOOL

    if not user32.OpenClipboard(None):
        return None
    try:
        handle = user32.GetClipboardData(CF_UNICODETEXT)
        if not handle:
            return None
        pointer = kernel32.GlobalLock(handle)
        if not pointer:
            return None
        try:
            return ctypes.wstring_at(pointer)
        finally:
            kernel32.GlobalUnlock(handle)
    finally:
        user32.CloseClipboard()


def type_text(app: AppSpec, text: str, *, confirmed: bool = False) -> tuple[bool, str]:
    if not confirmed:
        return False, "CONFIRMATION_REQUIRED"
    if _active_window_for_app(app) is None:
        return False, "TARGET_APP_MUST_ALREADY_BE_FOREGROUND"
    previous_clipboard = get_clipboard_text()
    if not set_clipboard_text(text):
        return False, "CLIPBOARD_UNAVAILABLE"
    _send_ctrl_key(VK_V)
    if previous_clipboard is not None:
        set_clipboard_text(previous_clipboard)
    return True, "PASTED"


def clear_text(app: AppSpec, *, confirmed: bool = False) -> tuple[bool, str]:
    if not confirmed:
        return False, "CONFIRMATION_REQUIRED"
    if _active_window_for_app(app) is None:
        return False, "TARGET_APP_MUST_ALREADY_BE_FOREGROUND"
    _send_ctrl_key(VK_A)
    _send_delete()
    return True, "CLEARED"


def verify_text(app: AppSpec, expected: str) -> tuple[bool, str | None, str]:
    if _active_window_for_app(app) is None:
        return False, None, "TARGET_APP_MUST_ALREADY_BE_FOREGROUND"

    previous_clipboard = get_clipboard_text()
    sentinel = "HERMES_OPERATOR_KIT_VERIFY_SENTINEL"
    if not set_clipboard_text(sentinel):
        return False, None, "CLIPBOARD_UNAVAILABLE"

    _send_ctrl_key(VK_A)
    _send_ctrl_key(VK_C)
    actual = get_clipboard_text()
    if previous_clipboard is not None:
        set_clipboard_text(previous_clipboard)

    if actual == sentinel:
        return False, actual, "COPY_DID_NOT_REPLACE_SENTINEL"
    return actual == expected, actual, "MATCH" if actual == expected else "MISMATCH"
