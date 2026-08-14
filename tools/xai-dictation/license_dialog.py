"""Trial paywall and license-entry dialogs for xTalk."""

from __future__ import annotations

import tkinter as tk
import webbrowser
from tkinter import messagebox

from src.xtalk_license import BUY_URL, save_license, trial_days_remaining, verify_license_key


def show_paywall_dialog(parent: tk.Misc) -> bool:
    """
    Show trial-ended paywall. Returns True if user unlocked (valid license entered).
    Buy opens Stripe in browser; Enter license opens entry sub-dialog.
    """
    dlg = tk.Toplevel(parent)
    dlg.title("xTalk — trial ended")
    dlg.configure(bg="#111118")
    dlg.resizable(False, False)
    dlg.transient(parent)
    dlg.grab_set()

    unlocked = False

    tk.Label(
        dlg,
        text="Your 7-day trial has ended.",
        fg="#f2f2f5",
        bg="#111118",
        font=("Segoe UI", 12, "bold"),
        padx=20,
        pady=(18, 6),
    ).pack()

    tk.Label(
        dlg,
        text="Buy xTalk to keep talking to your computer.",
        fg="#b0b0bc",
        bg="#111118",
        font=("Segoe UI", 10),
        padx=20,
        pady=(0, 14),
    ).pack()

    btn_frame = tk.Frame(dlg, bg="#111118", padx=20, pady=8)
    btn_frame.pack()

    def on_buy() -> None:
        webbrowser.open(BUY_URL)

    def on_enter_license() -> None:
        nonlocal unlocked
        key = _prompt_license_key(dlg)
        if key and save_license(key):
            unlocked = True
            dlg.destroy()

    tk.Button(
        btn_frame,
        text="Buy xTalk",
        command=on_buy,
        bg="#f2f2f5",
        fg="#0a0a0c",
        font=("Segoe UI", 10, "bold"),
        padx=16,
        pady=8,
        relief=tk.FLAT,
        cursor="hand2",
    ).pack(side=tk.LEFT, padx=(0, 8))

    tk.Button(
        btn_frame,
        text="Enter license / I already paid",
        command=on_enter_license,
        bg="#1a1a28",
        fg="#7ec8ff",
        font=("Segoe UI", 10),
        padx=14,
        pady=8,
        relief=tk.FLAT,
        cursor="hand2",
    ).pack(side=tk.LEFT)

    dlg.update_idletasks()
    w, h = dlg.winfo_reqwidth(), dlg.winfo_reqheight()
    px = parent.winfo_rootx() + (parent.winfo_width() - w) // 2
    py = parent.winfo_rooty() + parent.winfo_height() + 12
    dlg.geometry(f"+{px}+{py}")

    dlg.wait_window()
    return unlocked


def _prompt_license_key(parent: tk.Misc) -> str | None:
    dlg = tk.Toplevel(parent)
    dlg.title("Enter license key")
    dlg.configure(bg="#111118")
    dlg.resizable(False, False)
    dlg.transient(parent)
    dlg.grab_set()

    result: str | None = None

    tk.Label(
        dlg,
        text="Paste your license key from the thanks page or purchase email.",
        fg="#b0b0bc",
        bg="#111118",
        font=("Segoe UI", 9),
        padx=16,
        pady=(14, 8),
        wraplength=320,
        justify=tk.LEFT,
    ).pack()

    entry = tk.Entry(dlg, font=("Consolas", 11), width=42, bg="#1a1a28", fg="#f2f2f5", insertbackground="#f2f2f5")
    entry.pack(padx=16, pady=4)
    entry.focus_set()

    def on_ok() -> None:
        nonlocal result
        raw = entry.get().strip()
        if not raw:
            messagebox.showwarning("xTalk", "Paste your license key.", parent=dlg)
            return
        if not verify_license_key(raw):
            messagebox.showerror(
                "xTalk",
                "That license key does not look valid. Check the thanks page or email.",
                parent=dlg,
            )
            return
        result = raw
        dlg.destroy()

    tk.Button(
        dlg,
        text="Unlock",
        command=on_ok,
        bg="#f2f2f5",
        fg="#0a0a0c",
        font=("Segoe UI", 10, "bold"),
        padx=20,
        pady=6,
        relief=tk.FLAT,
        cursor="hand2",
    ).pack(pady=(10, 16))

    dlg.wait_window()
    return result


def prompt_enter_license(parent: tk.Misc) -> bool:
    """Settings-menu path — enter license without paywall framing. Returns True if saved."""
    key = _prompt_license_key(parent)
    if not key:
        return False
    return save_license(key)


def trial_status_label() -> str | None:
    """Short label for gear menu, or None when licensed."""
    days = trial_days_remaining()
    if days is None:
        return None
    if days <= 0:
        return "Trial ended — buy to continue"
    return f"Trial: {days} day{'s' if days != 1 else ''} left"
