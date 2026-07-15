"""Glossy black first-run / Change API key wizard for xTalk."""

from __future__ import annotations

import sys
import threading
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import ttk

_TOOL = Path(__file__).resolve().parent
if str(_TOOL) not in sys.path:
    sys.path.insert(0, str(_TOOL))
_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from config import (  # noqa: E402
    get_active_provider_id,
    load_prefs,
    resolve_api_key_for_provider,
    save_prefs,
    set_active_provider_id,
    set_start_with_windows,
    set_user_env,
)
from providers import get_provider, list_providers, validate_key  # noqa: E402

# Glossy black palette (X-adjacent)
BG = "#0a0a0c"
BG_PANEL = "#121216"
BG_INPUT = "#1a1a20"
FG = "#f0f0f5"
FG_MUTED = "#8a8a9a"
ACCENT = "#3d9eff"
ACCENT_DIM = "#1a4a7a"
OK = "#3ecf8e"
ERR = "#ff5a7a"
BORDER = "#2a2a35"


def _apply_dark_titlebar(widget: tk.Misc) -> None:
    """Match Windows title bar to dark content (DWM immersive dark mode)."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        widget.update_idletasks()
        hwnd = int(widget.winfo_id())
        parent = ctypes.windll.user32.GetParent(hwnd)
        if parent:
            hwnd = int(parent)
        value = ctypes.c_int(1)
        # 20 = Win10 20H1+; 19 = earlier builds
        for attr in (20, 19):
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd, attr, ctypes.byref(value), ctypes.sizeof(value)
            )
    except Exception:
        pass


class GlossySetupWizard:
    """BYOK setup. Standalone uses a real Tk() root so the window cannot vanish."""

    def __init__(self, master: tk.Misc | None = None, *, force: bool = False) -> None:
        self._created_root = master is None
        self._force = force
        self.result_ok = False
        self._busy = False

        if master is None:
            self.root = tk.Tk()
            self.win: tk.Misc = self.root
        else:
            self.root = master.winfo_toplevel()
            self.win = tk.Toplevel(master)

        self.win.title("xTalk — Setup")
        self.win.configure(bg=BG)
        try:
            self.win.resizable(True, True)
        except tk.TclError:
            pass
        try:
            self.win.attributes("-topmost", True)
        except tk.TclError:
            pass

        self._build_style()
        self._build_ui()
        self._fit_window()
        self.win.protocol("WM_DELETE_WINDOW", self._on_cancel)
        if not self._created_root:
            try:
                self.win.transient(master)
                self.win.grab_set()
            except tk.TclError:
                pass
        self.win.deiconify()
        self.win.lift()
        _apply_dark_titlebar(self.win)
        self.win.focus_force()
        self.win.after(80, self._force_visible)

    def _fit_window(self) -> None:
        """Grow window to fit content; clamp to ~90% of screen (DPI-safe)."""
        self.win.update_idletasks()
        sw = max(800, int(self.win.winfo_screenwidth()))
        sh = max(600, int(self.win.winfo_screenheight()))
        req_w = int(self.win.winfo_reqwidth())
        req_h = int(self.win.winfo_reqheight())
        w = min(max(req_w + 32, 520), int(sw * 0.92))
        h = min(max(req_h + 48, 560), int(sh * 0.90))
        x = max(0, (sw - w) // 2)
        y = max(20, (sh - h) // 6)
        self.win.geometry(f"{w}x{h}+{x}+{y}")
        try:
            self.win.minsize(min(480, w), min(420, h))
        except tk.TclError:
            pass

    def _force_visible(self) -> None:
        try:
            self.win.deiconify()
            self.win.lift()
            self.win.attributes("-topmost", True)
            _apply_dark_titlebar(self.win)
            self.win.focus_force()
        except tk.TclError:
            pass

    def _build_style(self) -> None:
        style = ttk.Style(self.win)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("Glossy.TFrame", background=BG)
        style.configure(
            "Glossy.TLabel",
            background=BG,
            foreground=FG,
            font=("Segoe UI", 10),
        )
        style.configure(
            "Title.TLabel",
            background=BG,
            foreground=FG,
            font=("Segoe UI Semibold", 16),
        )
        style.configure(
            "Muted.TLabel",
            background=BG,
            foreground=FG_MUTED,
            font=("Segoe UI", 9),
        )
        style.configure(
            "Status.TLabel",
            background=BG,
            foreground=FG_MUTED,
            font=("Segoe UI", 9),
            wraplength=420,
        )
        style.configure(
            "Glossy.TCombobox",
            fieldbackground=BG_INPUT,
            background=BG_INPUT,
            foreground=FG,
            arrowcolor=FG,
            bordercolor=BORDER,
            lightcolor=BORDER,
            darkcolor=BORDER,
            padding=6,
        )
        style.map(
            "Glossy.TCombobox",
            fieldbackground=[("readonly", BG_INPUT)],
            foreground=[("readonly", FG)],
            selectbackground=[("readonly", ACCENT_DIM)],
        )
        style.configure(
            "Glossy.TCheckbutton",
            background=BG,
            foreground=FG,
            font=("Segoe UI", 9),
            focuscolor=BG,
        )
        style.map("Glossy.TCheckbutton", background=[("active", BG)])

    def _build_ui(self) -> None:
        # Footer FIRST so Save/Cancel stay visible under DPI scaling.
        footer = tk.Frame(self.win, bg=BG, padx=24, pady=16)
        footer.pack(side="bottom", fill="x")

        self._save_btn = tk.Button(
            footer,
            text="Save & continue",
            command=self._on_save,
            bg=ACCENT,
            fg="#0a0a0c",
            activebackground="#6bb3ff",
            activeforeground="#0a0a0c",
            relief="flat",
            font=("Segoe UI Semibold", 11),
            padx=18,
            pady=10,
            cursor="hand2",
        )
        self._save_btn.pack(side="right")

        tk.Button(
            footer,
            text="Cancel",
            command=self._on_cancel,
            bg=BG_PANEL,
            fg=FG_MUTED,
            activebackground=BORDER,
            activeforeground=FG,
            relief="flat",
            font=("Segoe UI", 10),
            padx=14,
            pady=10,
            cursor="hand2",
        ).pack(side="right", padx=(0, 10))

        outer = ttk.Frame(self.win, style="Glossy.TFrame", padding=24)
        outer.pack(fill="both", expand=True)

        ttk.Label(outer, text="xTalk", style="Title.TLabel").pack(anchor="w")
        ttk.Label(outer, text="Talk to Your Computer", style="Muted.TLabel").pack(
            anchor="w", pady=(2, 0)
        )
        ttk.Label(
            outer,
            text="Bring your own API key. Keys stay on this PC as Windows User environment variables — never uploaded to us.",
            style="Muted.TLabel",
            wraplength=520,
        ).pack(anchor="w", pady=(6, 18))

        ttk.Label(outer, text="Provider", style="Glossy.TLabel").pack(anchor="w")
        self._provider_labels = {p.label: p.id for p in list_providers()}
        self._provider_var = tk.StringVar()
        active = get_provider(get_active_provider_id())
        self._provider_var.set(active.label)
        combo = ttk.Combobox(
            outer,
            textvariable=self._provider_var,
            values=list(self._provider_labels.keys()),
            state="readonly",
            style="Glossy.TCombobox",
            width=48,
        )
        combo.pack(anchor="w", pady=(4, 4), fill="x")
        combo.bind("<<ComboboxSelected>>", lambda _e: self._on_provider_change())

        self._help = ttk.Label(outer, text="", style="Muted.TLabel", wraplength=520)
        self._help.pack(anchor="w", pady=(0, 12))

        ttk.Label(outer, text="API key", style="Glossy.TLabel").pack(anchor="w")
        key_row = ttk.Frame(outer, style="Glossy.TFrame")
        key_row.pack(fill="x", pady=(4, 4))
        self._show_key = tk.BooleanVar(value=False)
        self._key_var = tk.StringVar()
        self._key_entry = tk.Entry(
            key_row,
            textvariable=self._key_var,
            show="•",
            bg=BG_INPUT,
            fg=FG,
            insertbackground=FG,
            relief="flat",
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=ACCENT,
            font=("Consolas", 11),
        )
        self._key_entry.pack(side="left", fill="x", expand=True, ipady=8, ipadx=8)
        tk.Button(
            key_row,
            text="Show",
            command=self._toggle_show,
            bg=BG_PANEL,
            fg=FG_MUTED,
            activebackground=ACCENT_DIM,
            activeforeground=FG,
            relief="flat",
            padx=10,
            cursor="hand2",
        ).pack(side="left", padx=(8, 0))

        link = tk.Label(
            outer,
            text="Open provider console ↗",
            fg=ACCENT,
            bg=BG,
            cursor="hand2",
            font=("Segoe UI", 9, "underline"),
        )
        link.pack(anchor="w", pady=(4, 12))
        link.bind("<Button-1>", lambda _e: self._open_console())

        prefs = load_prefs()
        self._startup_var = tk.BooleanVar(value=bool(prefs.get("start_with_windows", True)))
        ttk.Checkbutton(
            outer,
            text="Start with Windows",
            variable=self._startup_var,
            style="Glossy.TCheckbutton",
        ).pack(anchor="w", pady=(0, 16))

        self._status = ttk.Label(outer, text="", style="Status.TLabel")
        self._status.pack(anchor="w", pady=(0, 12))

        self._on_provider_change()
        existing = resolve_api_key_for_provider(self._current_provider_id())
        if existing:
            self._key_var.set(existing)
            self._set_status("Key already saved on this PC. Edit and Save to update.", OK)

    def _current_provider_id(self) -> str:
        return self._provider_labels.get(self._provider_var.get(), "xai")

    def _on_provider_change(self) -> None:
        p = get_provider(self._current_provider_id())
        self._help.configure(text=p.help_blurb)
        if not p.enabled:
            self._save_btn.configure(state="disabled")
            self._set_status(f"{p.label} is not available yet. Choose xAI.", ERR)
        else:
            self._save_btn.configure(state="normal")
            self._set_status("", FG_MUTED)

    def _toggle_show(self) -> None:
        self._show_key.set(not self._show_key.get())
        self._key_entry.configure(show="" if self._show_key.get() else "•")

    def _open_console(self) -> None:
        webbrowser.open(get_provider(self._current_provider_id()).console_url)

    def _set_status(self, text: str, color: str = FG_MUTED) -> None:
        self._status.configure(text=text, foreground=color)

    def _on_cancel(self) -> None:
        self.result_ok = False
        try:
            self.win.grab_release()
        except tk.TclError:
            pass
        self.win.destroy()

    def _on_save(self) -> None:
        if self._busy:
            return
        pid = self._current_provider_id()
        p = get_provider(pid)
        if not p.enabled:
            self._set_status("Choose an available provider.", ERR)
            return
        key = self._key_var.get().strip()
        if not key:
            self._set_status("Paste your API key first.", ERR)
            return
        self._busy = True
        self._save_btn.configure(state="disabled", text="Checking…")
        self._set_status("Validating with provider…", ACCENT)

        def work() -> None:
            ok, msg = validate_key(pid, key)

            def done() -> None:
                self._busy = False
                if not ok:
                    self._save_btn.configure(state="normal", text="Save & continue")
                    self._set_status(msg, ERR)
                    return
                try:
                    set_user_env(p.env_var, key)
                    set_active_provider_id(pid)
                    prefs = load_prefs()
                    prefs["provider"] = pid
                    save_prefs(prefs)
                    set_start_with_windows(self._startup_var.get())
                except Exception as exc:
                    self._save_btn.configure(state="normal", text="Save & continue")
                    self._set_status(f"Env write failed: {exc}", ERR)
                    return
                self.result_ok = True
                self._set_status(msg, OK)
                self.win.after(400, self._finish_ok)

            self.win.after(0, done)

        threading.Thread(target=work, daemon=True).start()

    def _finish_ok(self) -> None:
        try:
            self.win.grab_release()
        except tk.TclError:
            pass
        self.win.destroy()

    def mainloop(self) -> None:
        self.root.mainloop()


def run_setup_wizard(*, parent: tk.Misc | None = None, force: bool = False) -> bool:
    """Show wizard; return True if key saved successfully."""
    wiz = GlossySetupWizard(parent, force=force)
    if parent is None:
        wiz.mainloop()
    else:
        parent.wait_window(wiz.win)
    return bool(wiz.result_ok)


def ensure_key_or_setup(parent: tk.Misc | None = None) -> bool:
    if resolve_api_key_for_provider():
        return True
    return run_setup_wizard(parent=parent, force=True)


if __name__ == "__main__":
    ok = run_setup_wizard(force=True)
    raise SystemExit(0 if ok else 1)
