"""Win32 focus restore + text injection (works in Electron/Cursor chat boxes)."""

from __future__ import annotations

import ctypes
import sys
import threading
import time
from ctypes import wintypes
from dataclasses import dataclass

if sys.platform != "win32":
    user32 = None
    kernel32 = None
else:
    user32 = ctypes.windll.user32  # type: ignore[attr-defined]
    kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]

POLL_INTERVAL_SEC = 0.12

INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004
VK_CONTROL = 0x11
VK_V = 0x56
VK_RETURN = 0x0D
VK_BACK = 0x08
GA_ROOT = 2
ASFW_ANY = -1
SW_RESTORE = 9


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
    ]


class _HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]


class _MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
    ]


class _INPUT(ctypes.Structure):
    class _I(ctypes.Union):
        _fields_ = [
            ("mi", _MOUSEINPUT),
            ("ki", _KEYBDINPUT),
            ("hi", _HARDWAREINPUT),
        ]

    _anonymous_ = ("u",)
    _fields_ = [("type", wintypes.DWORD), ("u", _I)]


class _GUITHREADINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("hwndActive", wintypes.HWND),
        ("hwndFocus", wintypes.HWND),
        ("hwndCapture", wintypes.HWND),
        ("hwndMenuOwner", wintypes.HWND),
        ("hwndMoveSize", wintypes.HWND),
        ("hwndCaret", wintypes.HWND),
        ("rcCaret", wintypes.RECT),
    ]


@dataclass
class FocusTarget:
    root: int = 0
    focus: int = 0


def is_windows() -> bool:
    return sys.platform == "win32"


def get_foreground_hwnd() -> int:
    if not is_windows() or user32 is None:
        return 0
    return int(user32.GetForegroundWindow() or 0)


def root_hwnd(hwnd: int) -> int:
    if not is_windows() or user32 is None or not hwnd:
        return hwnd
    root = int(user32.GetAncestor(int(hwnd), GA_ROOT) or 0)
    return root or int(hwnd)


def get_focus_hwnd_for_window(hwnd: int) -> int:
    """Return the focused control HWND inside hwnd's thread (caret target)."""
    if not is_windows() or user32 is None or not hwnd:
        return 0
    tid = int(user32.GetWindowThreadProcessId(int(hwnd), None) or 0)
    info = _GUITHREADINFO()
    info.cbSize = ctypes.sizeof(_GUITHREADINFO)
    if not user32.GetGUIThreadInfo(tid, ctypes.byref(info)):
        return 0
    return int(info.hwndFocus or 0)


def _key_vk(vk: int, key_up: bool = False) -> _INPUT:
    inp = _INPUT()
    inp.type = INPUT_KEYBOARD
    inp.ki.wVk = vk
    inp.ki.dwFlags = KEYEVENTF_KEYUP if key_up else 0
    return inp


def _key_unicode(ch: str, key_up: bool = False) -> _INPUT:
    inp = _INPUT()
    inp.type = INPUT_KEYBOARD
    inp.ki.wVk = 0
    inp.ki.wScan = ord(ch)
    flags = KEYEVENTF_UNICODE
    if key_up:
        flags |= KEYEVENTF_KEYUP
    inp.ki.dwFlags = flags
    return inp


def send_ctrl_v() -> None:
    if not is_windows() or user32 is None:
        return
    inputs = (
        _key_vk(VK_CONTROL),
        _key_vk(VK_V),
        _key_vk(VK_V, True),
        _key_vk(VK_CONTROL, True),
    )
    arr = (_INPUT * len(inputs))(*inputs)
    user32.SendInput(len(inputs), ctypes.byref(arr), ctypes.sizeof(_INPUT))


def send_backspaces(count: int) -> None:
    """Delete ``count`` characters before the caret (BMP / typical STT text)."""
    if not is_windows() or user32 is None or count <= 0:
        return
    batch: list[_INPUT] = []
    for _ in range(int(count)):
        batch.extend([_key_vk(VK_BACK), _key_vk(VK_BACK, True)])
        if len(batch) >= 64:
            arr = (_INPUT * len(batch))(*batch)
            user32.SendInput(len(batch), ctypes.byref(arr), ctypes.sizeof(_INPUT))
            batch.clear()
            time.sleep(0.004)
    if batch:
        arr = (_INPUT * len(batch))(*batch)
        user32.SendInput(len(batch), ctypes.byref(arr), ctypes.sizeof(_INPUT))


def type_unicode_text(text: str) -> None:
    """Type text via SendInput UNICODE — works in Electron/Cursor chat inputs."""
    if not is_windows() or user32 is None or not text:
        return
    batch: list[_INPUT] = []
    for ch in text:
        if ch == "\r":
            continue
        if ch == "\n":
            batch.extend([_key_vk(VK_RETURN), _key_vk(VK_RETURN, True)])
        else:
            batch.extend([_key_unicode(ch), _key_unicode(ch, True)])
        # Flush periodically so Electron keeps up.
        if len(batch) >= 64:
            arr = (_INPUT * len(batch))(*batch)
            user32.SendInput(len(batch), ctypes.byref(arr), ctypes.sizeof(_INPUT))
            batch.clear()
            time.sleep(0.005)
    if batch:
        arr = (_INPUT * len(batch))(*batch)
        user32.SendInput(len(batch), ctypes.byref(arr), ctypes.sizeof(_INPUT))


def append_text(target: FocusTarget, text: str) -> bool:
    """Type more characters at the caret — never backspaces (safe live dictation)."""
    if not text or not is_windows():
        return False
    if not (target.root or target.focus):
        return False
    if not focus_for_typing(target):
        return False
    try:
        type_unicode_text(text)
        return True
    except Exception:
        return False


def replace_injected_text(
    target: FocusTarget,
    previous: str,
    new: str,
    *,
    wake_caret: bool = False,
) -> bool:
    """
    Replace text we previously typed into the target box.
    Backspaces ``previous``, then types ``new``. Never moves the mouse.
    """
    del wake_caret  # call-site compat; live path must not move the pointer
    if previous == new:
        return True
    if not is_windows():
        return False
    if not (target.root or target.focus):
        return False
    if not focus_for_typing(target):
        return False
    time.sleep(0.01)
    try:
        if previous:
            send_backspaces(len(previous))
            time.sleep(0.008)
        if new:
            type_unicode_text(new)
            time.sleep(0.008)
        return True
    except Exception:
        return False


def _clipboard_set_text_win32(text: str) -> bool:
    """Put Unicode text on the Windows clipboard via Win32 APIs."""
    if not is_windows() or user32 is None or kernel32 is None:
        return False
    CF_UNICODETEXT = 13
    GMEM_MOVEABLE = 0x0002
    data = text.encode("utf-16-le") + b"\x00\x00"
    if not user32.OpenClipboard(None):
        return False
    try:
        user32.EmptyClipboard()
        h = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(data))
        if not h:
            return False
        ptr = kernel32.GlobalLock(h)
        if not ptr:
            kernel32.GlobalFree(h)
            return False
        ctypes.memmove(ptr, data, len(data))
        kernel32.GlobalUnlock(h)
        if not user32.SetClipboardData(CF_UNICODETEXT, h):
            kernel32.GlobalFree(h)
            return False
        return True
    finally:
        user32.CloseClipboard()


def get_cursor_pos() -> tuple[int, int]:
    if not is_windows() or user32 is None:
        return (0, 0)
    pt = wintypes.POINT()
    if user32.GetCursorPos(ctypes.byref(pt)):
        return (int(pt.x), int(pt.y))
    return (0, 0)


def set_cursor_pos(x: int, y: int) -> None:
    if not is_windows() or user32 is None:
        return
    user32.SetCursorPos(int(x), int(y))


def window_from_point(x: int, y: int) -> int:
    if not is_windows() or user32 is None:
        return 0
    pt = wintypes.POINT(int(x), int(y))
    return int(user32.WindowFromPoint(pt) or 0)


def is_hwnd_in_root(hwnd: int, root: int) -> bool:
    """True if hwnd is root or a descendant of root."""
    if not hwnd or not root:
        return False
    if int(hwnd) == int(root) or root_hwnd(hwnd) == int(root):
        return True
    if not is_windows() or user32 is None:
        return False
    child = int(hwnd)
    for _ in range(32):
        if not child:
            return False
        if child == int(root):
            return True
        child = int(user32.GetParent(child) or 0)
    return False


def left_button_down() -> bool:
    if not is_windows() or user32 is None:
        return False
    return bool(user32.GetAsyncKeyState(0x01) & 0x8000)  # VK_LBUTTON


def focus_for_typing(target: FocusTarget) -> bool:
    """
    Give the target keyboard focus for SendInput typing — never moves the mouse,
    never synthetic-clicks the caret (that was causing pointer jumps).
    """
    if not is_windows() or user32 is None or kernel32 is None:
        return False
    if not target.root and not target.focus:
        return False

    root = root_hwnd(target.root or target.focus)
    focus = int(target.focus or 0)
    # Already focused in the right window — do nothing (no flicker).
    fg = get_foreground_hwnd()
    if fg and root_hwnd(fg) == root:
        cur = get_focus_hwnd_for_window(fg)
        if focus and cur == focus:
            return True
        if not focus:
            return True

    try:
        user32.AllowSetForegroundWindow(ASFW_ANY)
    except Exception:
        pass

    our_tid = kernel32.GetCurrentThreadId()
    their_tid = user32.GetWindowThreadProcessId(root, None)
    attached = False
    if their_tid and their_tid != our_tid:
        attached = bool(user32.AttachThreadInput(our_tid, their_tid, True))
    try:
        # Avoid ShowWindow / BringWindowToTop on every live update — they fight the user.
        user32.SetForegroundWindow(root)
        if focus:
            user32.SetFocus(focus)
        else:
            guessed = get_focus_hwnd_for_window(root)
            if guessed:
                user32.SetFocus(guessed)
        return root_hwnd(get_foreground_hwnd()) == root
    finally:
        if attached:
            user32.AttachThreadInput(our_tid, their_tid, False)


def click_at_caret(root: int) -> bool:
    """Click caret to wake Electron inputs — mouse is restored afterward by caller."""
    if not is_windows() or user32 is None or not root:
        return False
    tid = int(user32.GetWindowThreadProcessId(int(root), None) or 0)
    info = _GUITHREADINFO()
    info.cbSize = ctypes.sizeof(_GUITHREADINFO)
    if not user32.GetGUIThreadInfo(tid, ctypes.byref(info)):
        return False
    caret = int(info.hwndCaret or info.hwndFocus or 0)
    if not caret:
        return False
    # Skip empty / bogus caret rects (they map to top-left and yank the pointer).
    if info.rcCaret.right <= info.rcCaret.left and info.rcCaret.bottom <= info.rcCaret.top:
        return False
    pt = wintypes.POINT(info.rcCaret.left + 2, info.rcCaret.top + 2)
    if not user32.ClientToScreen(caret, ctypes.byref(pt)):
        return False
    if pt.x <= 2 and pt.y <= 2:
        return False
    user32.SetCursorPos(pt.x, pt.y)
    MOUSEEVENTF_LEFTDOWN = 0x0002
    MOUSEEVENTF_LEFTUP = 0x0004
    user32.mouse_event(MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
    user32.mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
    time.sleep(0.03)
    return True


def restore_focus(target: FocusTarget, *, keep_mouse: bool = True, wake_caret: bool = False) -> bool:
    """Bring target app forward for typing. Default: do not move/click the mouse."""
    if not is_windows() or user32 is None or kernel32 is None:
        return False
    if not target.root and not target.focus:
        return False

    # Fast path — no mouse work.
    if keep_mouse and not wake_caret:
        return focus_for_typing(target)

    root = root_hwnd(target.root or target.focus)
    focus = int(target.focus or 0)
    saved_mouse = get_cursor_pos() if keep_mouse else (0, 0)

    try:
        user32.AllowSetForegroundWindow(ASFW_ANY)
    except Exception:
        pass

    user32.ShowWindow(root, SW_RESTORE)
    our_tid = kernel32.GetCurrentThreadId()
    their_tid = user32.GetWindowThreadProcessId(root, None)
    attached = False
    if their_tid and their_tid != our_tid:
        attached = bool(user32.AttachThreadInput(our_tid, their_tid, True))
    try:
        user32.BringWindowToTop(root)
        user32.SetForegroundWindow(root)
        if focus:
            user32.SetFocus(focus)
        else:
            guessed = get_focus_hwnd_for_window(root)
            if guessed:
                user32.SetFocus(guessed)
        time.sleep(0.03)
        if wake_caret:
            click_at_caret(root)
            time.sleep(0.02)
        return root_hwnd(get_foreground_hwnd()) == root
    finally:
        if attached:
            user32.AttachThreadInput(our_tid, their_tid, False)
        if keep_mouse:
            set_cursor_pos(*saved_mouse)


class ForegroundTracker:
    """Polls external focus targets, ignoring our overlay. Keeps a sticky last-good target."""

    def __init__(self, on_target_changed=None) -> None:  # noqa: ANN001
        self._own_roots: set[int] = set()
        self._last = FocusTarget()
        self._sticky = FocusTarget()  # never cleared on our own focus
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._on_target_changed = on_target_changed

    def set_own_hwnd(self, hwnd: int) -> None:
        if not hwnd:
            return
        self._own_roots.add(int(hwnd))
        self._own_roots.add(root_hwnd(hwnd))

    def is_own(self, hwnd: int) -> bool:
        if not hwnd:
            return False
        return int(hwnd) in self._own_roots or root_hwnd(hwnd) in self._own_roots

    @property
    def last_external_hwnd(self) -> int:
        with self._lock:
            return self._sticky.root or self._last.root

    @property
    def last_target(self) -> FocusTarget:
        with self._lock:
            src = self._sticky if self._sticky.root else self._last
            return FocusTarget(root=src.root, focus=src.focus)

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._poll_loop, daemon=True, name="hwnd-tracker")
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=1.0)

    def _poll_loop(self) -> None:
        while not self._stop.is_set():
            fg = get_foreground_hwnd()
            if fg and not self.is_own(fg):
                root = root_hwnd(fg)
                focus = get_focus_hwnd_for_window(fg)
                if focus and self.is_own(focus):
                    focus = 0
                target = FocusTarget(root=root, focus=focus or 0)
                changed_notify = False
                root_changed = False
                with self._lock:
                    prev = self._sticky
                    self._last = target
                    if root:
                        root_changed = bool(prev.root) and target.root != prev.root
                        first = not bool(prev.root)
                        # Always keep sticky up to date (including focus within same app)
                        self._sticky = target
                        # Only bleep / pause when locking first time or switching apps/windows
                        changed_notify = first or root_changed
                if changed_notify and self._on_target_changed:
                    try:
                        self._on_target_changed(target, root_changed=root_changed or first)
                    except TypeError:
                        try:
                            self._on_target_changed(target)
                        except Exception:
                            pass
                    except Exception:
                        pass
            time.sleep(POLL_INTERVAL_SEC)


def inject_text(target: FocusTarget, text: str) -> bool:
    """
    Restore focus and insert text.
    Primary: Unicode keystrokes (best for Cursor / Electron).
    Fallback: clipboard + Ctrl+V (clipboard left set — do not wipe immediately).
    """
    if not text:
        return False
    if not is_windows():
        return False

    # Soft focus only — never synthetic caret-click (pointer jump).
    restored = restore_focus(target, keep_mouse=True, wake_caret=False)
    time.sleep(0.03)

    # Method 1 — type characters (most reliable in AI chat boxes).
    try:
        type_unicode_text(text)
        time.sleep(0.03)
        return True
    except Exception:
        pass

    # Method 2 — clipboard paste; leave text on clipboard for manual Ctrl+V.
    _clipboard_set_text_win32(text)
    if restored or restore_focus(target, keep_mouse=True, wake_caret=False):
        time.sleep(0.03)
        send_ctrl_v()
        time.sleep(0.08)
        return True
    return False


def paste_text_to_window(hwnd: int, text: str) -> bool:
    """Back-compat wrapper — inject into root hwnd (focus unknown)."""
    return inject_text(FocusTarget(root=hwnd, focus=0), text)


def copy_to_clipboard_only(text: str) -> None:
    if is_windows():
        _clipboard_set_text_win32(text)
        return
    import tkinter as tk

    root = tk.Tk()
    root.withdraw()
    root.clipboard_clear()
    root.clipboard_append(text)
    root.update()
    root.destroy()
