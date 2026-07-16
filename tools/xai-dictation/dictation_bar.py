#!/usr/bin/env python3
"""Windows xTalk — free-floating alien-head button."""

from __future__ import annotations

import logging
import os
import sys
import tempfile
import threading
import time
import tkinter as tk
from pathlib import Path

# Repo root + tool dir on sys.path
_ROOT = Path(__file__).resolve().parents[2]
_TOOL = Path(__file__).resolve().parent
for p in (_ROOT, _TOOL):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from audio_capture import MAX_SECONDS, AudioRecorder  # noqa: E402
from button_glow import BAR_HEIGHT, BAR_WIDTH, AlienButtonCanvas  # noqa: E402
from config import (  # noqa: E402
    get_active_provider_id,
    load_prefs,
    resolve_api_key_for_provider,
    save_prefs,
    set_start_with_windows,
)
from providers import get_provider  # noqa: E402
from sounds import bleep_done, bleep_target_changed  # noqa: E402
from live_type import plan_live_append, stable_commit_text  # noqa: E402
from stt_profile import (  # noqa: E402
    SMART_TURN_TIMEOUT_MS,
    endpointing_ms,
    keyterms_for_profile,
    live_commit_ms,
    normalize_profile,
    profile_label,
    smart_turn_threshold,
)
from text_format import normalize_dictation_text, strip_punctuation  # noqa: E402
from win_inject import (  # noqa: E402
    FocusTarget,
    ForegroundTracker,
    append_text,
    copy_to_clipboard_only,
    get_cursor_pos,
    inject_text,
    is_hwnd_in_root,
    is_windows,
    left_button_down,
    restore_focus,
    root_hwnd,
    set_cursor_pos,
    window_from_point,
)

LOG_DIR = Path(tempfile.gettempdir()) / "xtalk"
LOG_DIR.mkdir(parents=True, exist_ok=True)
LOG_PATH = LOG_DIR / "dictation.log"

logging.basicConfig(
    filename=str(LOG_PATH),
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
log = logging.getLogger("xtalk")



if sys.platform == "win32":
    import ctypes

    try:
        # Per-monitor DPI awareness — sharper on big / scaled displays
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass

    def _apply_win32_overlay_style(tk_hwnd: int) -> int:
        GWL_EXSTYLE = -20
        WS_EX_LAYERED = 0x00080000
        WS_EX_TOPMOST = 0x00000008
        WS_EX_TOOLWINDOW = 0x00000080
        WS_EX_NOACTIVATE = 0x08000000
        user32 = ctypes.windll.user32
        hwnd = user32.GetParent(tk_hwnd) or tk_hwnd
        style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        # NOACTIVATE: clicks work but do not steal focus from the text box.
        user32.SetWindowLongW(
            hwnd,
            GWL_EXSTYLE,
            style | WS_EX_LAYERED | WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE,
        )
        return int(hwnd)

    def _no_activate(hwnd: int) -> None:
        """Prevent status tips from stealing focus / breaking paste target."""
        GWL_EXSTYLE = -20
        WS_EX_NOACTIVATE = 0x08000000
        WS_EX_TOOLWINDOW = 0x00000080
        user32 = ctypes.windll.user32
        style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW)

else:

    def _apply_win32_overlay_style(_tk_hwnd: int) -> int:
        return 0

    def _no_activate(_hwnd: int) -> None:
        pass


def _import_stt():
    from src.xai_stt import transcribe_xai_stt

    return transcribe_xai_stt


def _import_stream_stt():
    from src.xai_stt_stream import StreamingSTTSession

    return StreamingSTTSession


class DictationApp:
    def __init__(self) -> None:
        self._stream_session = None
        self._recorder = AudioRecorder(on_pcm16=self._on_pcm16)
        self._tracker = ForegroundTracker(on_target_changed=self._on_target_changed)
        self._target = FocusTarget()
        self._record_started_at: float | None = None
        self._countdown_job: str | None = None
        self._error_reset_job: str | None = None
        self._finishing = False
        self._tray = None
        self._tray_icon = None
        self._visible = True
        self._status: tk.Toplevel | None = None
        self._typed_session = ""  # all chars typed live this take
        self._utterance_typed = ""  # current stream utterance already typed
        self._utterance_finalized = False  # last partial was speech/chunk final
        self._live_append_job: str | None = None
        self._live_append_pending = ""
        self._live_stable_job: str | None = None
        self._live_pending_core = ""
        self._live_pending_locked = False
        self._lbutton_was_down = False
        self._ignore_clicks_until = 0.0
        prefs = load_prefs()
        self._accent_profile = normalize_profile(str(prefs.get("accent_profile") or "scottish"))
        self._live_commit_ms = int(prefs.get("live_commit_ms") or live_commit_ms(self._accent_profile))
        # Default OFF (classic paste-at-end) — matches first-version reliability.
        self._live_typing = bool(prefs.get("live_typing", False))

        self.root = tk.Tk()
        self.root.title("xTalk")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        # Place near top-center so it's easy to find on big screens
        self.root.update_idletasks()
        sw = self.root.winfo_screenwidth()
        self.root.geometry(f"{BAR_WIDTH}x{BAR_HEIGHT}+{(sw - BAR_WIDTH) // 2}+80")
        self.root.protocol("WM_DELETE_WINDOW", self._on_close_click)

        self._ui = AlienButtonCanvas(
            self.root,
            on_click=self._toggle_recording,
            on_drag_start=self._on_drag_start,
            on_settings=self._on_settings,
            on_close=self._on_close_click,
        )
        self._ui.set_state("idle")

        self.root.update_idletasks()
        child = int(self.root.winfo_id())
        top = _apply_win32_overlay_style(child) or child
        self._tracker.set_own_hwnd(child)
        self._tracker.set_own_hwnd(top)
        self._tracker.set_own_hwnd(root_hwnd(child))
        self._tracker.start()
        log.info("Started. own hwnds tracked. log=%s", LOG_PATH)

    def _on_drag_start(self) -> None:
        # Always refresh from sticky tracker (survives our overlay taking focus).
        target = self._tracker.last_target
        if target.root:
            self._target = target
            log.info("Pre-capture target root=%s focus=%s", target.root, target.focus)

    def _on_target_changed(self, target: FocusTarget, root_changed: bool = False) -> None:
        """Remember new text box; only interrupt if STT is actively recording."""
        def handle() -> None:
            prev = self._target
            self._target = target
            recording = bool(self._recorder.is_recording)
            log.info(
                "Target changed %s/%s -> %s/%s (recording=%s root_changed=%s)",
                prev.root,
                prev.focus,
                target.root,
                target.focus,
                recording,
                root_changed,
            )
            # Quiet while idle — only interrupt + bleep when dictation is active.
            if recording and not self._finishing and root_changed:
                self._pause_recording_for_retarget()

        try:
            self.root.after(0, handle)
        except Exception:
            handle()

    def _on_pcm16(self, pcm: bytes) -> None:
        session = self._stream_session
        if session is not None:
            try:
                session.feed_pcm16(pcm)
            except Exception:
                log.exception("feed_pcm16 failed")

    def _on_stream_partial(self, text: str, locked: bool) -> None:
        # Hold-back buffer: wait for stable text (helps Scottish accent rewrites).
        core = strip_punctuation(text)

        def apply() -> None:
            if not core or self._finishing:
                return
            # Classic mode: never type mid-stream (paste once at finish).
            if not self._live_typing:
                return
            # xAI guidance: interim (is_final=false) may change — do not type yet.
            # Only commit chunk/utterance finals (locked) so we don't invent random words.
            if not locked:
                return
            self._live_append_pending = core
            self._live_pending_core = core
            self._live_pending_locked = True
            self._flush_live_pending(force=True)

        try:
            self.root.after(0, apply)
        except Exception:
            apply()

    def _schedule_live_stable_commit(self) -> None:
        if self._live_stable_job is not None:
            try:
                self.root.after_cancel(self._live_stable_job)
            except Exception:
                pass
            self._live_stable_job = None
        delay = max(200, int(self._live_commit_ms))

        def fire() -> None:
            self._live_stable_job = None
            if self._finishing:
                return
            self._flush_live_pending(force=False)

        self._live_stable_job = self.root.after(delay, fire)

    def _flush_live_pending(self, *, force: bool) -> None:
        core = self._live_pending_core
        locked = bool(self._live_pending_locked or force)
        if not core:
            return
        commit = stable_commit_text(core, locked=locked)
        if not commit:
            return
        self._append_live_core(commit, locked=locked)

    def _append_live_core(self, core: str, *, locked: bool = False) -> None:
        """
        Append-only live typing into the caret box.
        Extends by suffix; ignores interim STT rewrites; new utterance only after a final.
        Never backspaces (avoids wiping prior chat / repeating full phrases).
        """
        prev_utt = self._utterance_typed
        prev_final = self._utterance_finalized
        delta, new_utt, action = plan_live_append(
            prev_utterance=prev_utt,
            typed_session=self._typed_session,
            core=core,
            utterance_finalized=prev_final,
        )
        if action == "new_utt":
            self._utterance_finalized = False
        if action == "ignore_revise":
            # Keep typed utterance; only mark final so a true new sentence can follow.
            if locked:
                self._utterance_finalized = True
        elif locked and action in ("first", "extend", "noop", "ignore_shrink"):
            if self._utterance_typed or action == "first":
                self._utterance_finalized = True
        elif locked and action == "new_utt":
            self._utterance_finalized = True

        if not delta:
            return
        target = self._target if self._target.root else self._tracker.last_target
        if not (target.root or target.focus) or not is_windows():
            return
        if append_text(target, delta):
            self._utterance_typed = new_utt
            self._typed_session += delta
            log.info("Live append %s +%d -> session %d", action, len(delta), len(self._typed_session))

    def _click_in_target_ends_dictation(self) -> bool:
        """Rising-edge left-click inside the sticky text box → finish (not cancel)."""
        if not is_windows() or self._finishing:
            return False
        if time.monotonic() < self._ignore_clicks_until:
            # Still seed button state so the mic-click release doesn't fire later.
            self._lbutton_was_down = left_button_down()
            return False
        down = left_button_down()
        was = self._lbutton_was_down
        self._lbutton_was_down = down
        if not (down and not was):
            return False
        x, y = get_cursor_pos()
        hwnd = window_from_point(x, y)
        if not hwnd or self._tracker.is_own(hwnd):
            return False
        target = self._target if self._target.root else self._tracker.last_target
        if not target.root:
            return False
        if is_hwnd_in_root(hwnd, target.root):
            log.info("Click in target box — finishing dictation")
            return True
        return False

    def _pause_recording_for_retarget(self) -> None:
        """Stop mic without STT when the user clicks a different text box."""
        if self._countdown_job:
            self.root.after_cancel(self._countdown_job)
            self._countdown_job = None
        self._finishing = True
        if self._live_append_job:
            self.root.after_cancel(self._live_append_job)
            self._live_append_job = None
        self._stream_session = None
        self._typed_session = ""
        self._utterance_typed = ""
        self._utterance_finalized = False
        wav = self._recorder.stop()
        if wav is not None:
            try:
                wav.unlink(missing_ok=True)
            except OSError:
                pass
        self._finishing = False
        self._ui.set_state("idle")
        bleep_done()  # stop / pause cue
        self._show_status("Paused — new text box (click mic to dictate there)", seconds=3.5)
        log.info("Recording paused due to text-box switch")

    def _on_settings(self) -> None:
        menu = tk.Menu(self.root, tearoff=0, bg="#161822", fg="#e8e8f0", activebackground="#00b4ff")
        menu.add_command(label="Change API key…", command=self._change_api_key)
        prefs = load_prefs()
        start_on = bool(prefs.get("start_with_windows", True))
        menu.add_command(
            label=("✓ Start with Windows" if start_on else "Start with Windows"),
            command=self._toggle_startup,
        )
        live_on = bool(self._live_typing)
        menu.add_command(
            label=("✓ Live typing into box" if live_on else "Live typing into box"),
            command=self._toggle_live_typing,
        )
        scottish_on = normalize_profile(self._accent_profile) == "scottish"
        menu.add_command(
            label=("✓ Scottish accent mode" if scottish_on else "Scottish accent mode"),
            command=self._toggle_scottish_mode,
        )
        menu.add_separator()
        menu.add_command(label="Open log", command=self._open_log)
        menu.add_command(label="Hide to tray", command=self._hide_to_tray)
        menu.add_command(
            label="Show tip",
            command=lambda: self._show_status(
                (
                    f"Live ON — types locked xAI finals only ({profile_label(self._accent_profile)})"
                    if self._live_typing
                    else f"Live OFF — classic paste at end ({profile_label(self._accent_profile)})"
                )
            ),
        )
        menu.add_separator()
        menu.add_command(label="Quit", command=self._quit)
        try:
            menu.tk_popup(self.root.winfo_rootx() + 12, self.root.winfo_rooty() + BAR_HEIGHT)
        finally:
            menu.grab_release()

    def _toggle_live_typing(self) -> None:
        prefs = load_prefs()
        nxt = not bool(self._live_typing)
        prefs["live_typing"] = nxt
        save_prefs(prefs)
        self._live_typing = nxt
        if nxt:
            self._show_status(
                "Live typing ON — waits for correct xAI text (finals), no end paste if already typed",
                seconds=4.0,
            )
        else:
            self._show_status(
                "Live typing OFF — classic mode: speak, then paste once at the end",
                seconds=4.0,
            )

    def _toggle_scottish_mode(self) -> None:
        prefs = load_prefs()
        now = normalize_profile(self._accent_profile)
        nxt = "default" if now == "scottish" else "scottish"
        prefs["accent_profile"] = nxt
        prefs["live_commit_ms"] = live_commit_ms(nxt)
        save_prefs(prefs)
        self._accent_profile = nxt
        self._live_commit_ms = live_commit_ms(nxt)
        self._show_status(
            f"{profile_label(nxt)} on — slower live typing for better accuracy",
            seconds=3.0,
        )
    def _change_api_key(self) -> None:
        from setup_wizard import run_setup_wizard

        ok = run_setup_wizard(parent=self.root, force=True)
        if ok:
            self._show_status("API key updated", seconds=2.5)
        else:
            self._show_status("Key setup cancelled", seconds=2.0)

    def _toggle_startup(self) -> None:
        prefs = load_prefs()
        new_val = not bool(prefs.get("start_with_windows", True))
        try:
            # Prefer installed xtalk.exe so Startup never launches a second pythonw copy.
            installed = Path(os.environ.get("LOCALAPPDATA") or "") / "xTalk" / "xtalk.exe"
            target = installed if installed.is_file() else None
            set_start_with_windows(new_val, target_exe=target)
            self._show_status(
                "Will start with Windows" if new_val else "Removed from Startup",
                seconds=2.5,
            )
        except Exception as exc:
            self._show_status(f"Startup toggle failed: {exc}", error=True)

    def _open_log(self) -> None:
        try:
            import os

            os.startfile(str(LOG_PATH))  # noqa: S606 — local log only
        except Exception as exc:
            self._show_status(f"Log: {LOG_PATH}", error=True)
            log.exception("Open log failed: %s", exc)

    def _show_status(
        self,
        message: str,
        *,
        seconds: float = 3.0,
        error: bool = False,
        below_gap: int = 56,
    ) -> None:
        log.info("status: %s", message)
        self._tray_notify(message)
        try:
            if self._status is not None:
                self._status.destroy()
        except Exception:
            pass
        tip = tk.Toplevel(self.root)
        tip.overrideredirect(True)
        tip.attributes("-topmost", True)
        tip.configure(bg="#111118")
        tip.update_idletasks()
        try:
            tip_hwnd = int(tip.winfo_id())
            _no_activate(tip_hwnd)
            self._tracker.set_own_hwnd(tip_hwnd)
            parent = tip.winfo_id()
            if parent:
                self._tracker.set_own_hwnd(int(parent))
        except Exception:
            pass
        x = self.root.winfo_x()
        y = self.root.winfo_y() + BAR_HEIGHT + max(8, int(below_gap))
        tip.geometry(f"+{x}+{y}")
        color = "#ff5577" if error else "#7ec8ff"
        lbl = tk.Label(
            tip,
            text=message,
            fg=color,
            bg="#111118",
            font=("Segoe UI", 10),
            padx=12,
            pady=8,
            wraplength=320,
            justify="left",
        )
        lbl.pack()
        self._status = tip
        tip.after(int(seconds * 1000), tip.destroy)

    def _toggle_recording(self) -> None:
        if self._finishing:
            return
        # Keep caret in the remembered text box; never leave the mouse elsewhere.
        saved_mouse = get_cursor_pos()
        target = self._tracker.last_target
        if target.root:
            self._target = target
            if is_windows():
                self.root.after(10, lambda t=target, m=saved_mouse: self._refocus_keep_mouse(t, m))
        if self._recorder.is_recording:
            self._finish_recording()
        else:
            self._start_recording()

    def _refocus_keep_mouse(self, target: FocusTarget, mouse: tuple[int, int]) -> None:
        try:
            restore_focus(target, keep_mouse=True, wake_caret=False)
        finally:
            set_cursor_pos(*mouse)

    def _start_recording(self) -> None:
        # Always prefer sticky tracker target (fixes root=0 after UI upgrade).
        tracked = self._tracker.last_target
        if tracked.root:
            self._target = tracked
        self._record_started_at = time.monotonic()
        self._finishing = False
        self._live_preview = ""
        self._live_tip_text = ""
        self._typed_session = ""
        self._utterance_typed = ""
        self._utterance_finalized = False
        self._live_append_pending = ""
        self._live_pending_core = ""
        self._live_pending_locked = False
        if self._live_stable_job:
            self.root.after_cancel(self._live_stable_job)
            self._live_stable_job = None
        if self._live_append_job:
            self.root.after_cancel(self._live_append_job)
            self._live_append_job = None
        self._lbutton_was_down = left_button_down()
        # Ignore the mic click / release so it doesn't instantly end listening.
        self._ignore_clicks_until = time.monotonic() + 0.55
        self._stream_session = None
        log.info(
            "Recording start. target root=%s focus=%s accent=%s live_typing=%s",
            self._target.root,
            self._target.focus,
            self._accent_profile,
            self._live_typing,
        )

        # Live ON: open streaming STT (type only locked finals).
        # Live OFF (classic): record WAV only → file STT → paste once at end.
        if self._live_typing:
            try:
                pid = get_active_provider_id()
                provider = get_provider(pid)
                if not provider.enabled or provider.id != "xai":
                    raise RuntimeError(f"{provider.label} is not available yet.")
                api_key = resolve_api_key_for_provider(pid, env_var=provider.env_var)
                if not api_key:
                    raise RuntimeError("No API key configured. Open gear → Change API key…")
                StreamingSTTSession = _import_stream_stt()
                profile = self._accent_profile
                session = StreamingSTTSession(
                    api_key,
                    on_partial=self._on_stream_partial,
                    language="en",
                    endpointing_ms=endpointing_ms(profile),
                    keyterms=keyterms_for_profile(profile),
                    smart_turn=smart_turn_threshold(profile),
                    smart_turn_timeout_ms=SMART_TURN_TIMEOUT_MS if smart_turn_threshold(profile) else None,
                )
                session.start()
                self._stream_session = session
                log.info("Streaming STT ready profile=%s (finals-only live type)", profile)
            except Exception as exc:
                log.exception("Streaming STT unavailable — will fall back to file STT after stop")
                self._stream_session = None
                self._show_status(f"Live stream off ({exc}); will paste at end…", seconds=2.5)
        else:
            # Still require a key so finish can file-STT.
            try:
                pid = get_active_provider_id()
                provider = get_provider(pid)
                if not provider.enabled or provider.id != "xai":
                    raise RuntimeError(f"{provider.label} is not available yet.")
                api_key = resolve_api_key_for_provider(pid, env_var=provider.env_var)
                if not api_key:
                    raise RuntimeError("No API key configured. Open gear → Change API key…")
            except Exception as exc:
                self._show_status(f"STT not ready: {exc}", error=True)
                self._ui.set_state("error")
                return

        try:
            self._recorder.start()
        except Exception as exc:
            log.exception("Mic start failed")
            self._stream_session = None
            self._show_status(f"Mic error: {exc}", error=True)
            self._ui.set_state("error")
            return
        self._ui.set_state("recording", countdown_ratio=1.0)
        # Clear any leftover bar preview from a prior build.
        self._ui.set_preview("")
        bleep_target_changed()  # start cue
        label = profile_label(self._accent_profile)
        if self._live_typing:
            self._show_status(
                f"Live ON ({label}) — waits for locked xAI text, then click the box when done",
                seconds=3.5,
                below_gap=120,
            )
        else:
            self._show_status(
                f"Classic ({label}) — speak, then click the box; text pastes once at the end",
                seconds=3.5,
                below_gap=120,
            )
        self._schedule_countdown()

    def _schedule_countdown(self) -> None:
        if self._countdown_job:
            self.root.after_cancel(self._countdown_job)

        def tick() -> None:
            if self._finishing:
                return
            # Click inside the destination box ends the utterance (finalize).
            if self._recorder.is_recording and self._click_in_target_ends_dictation():
                self._finish_recording()
                return
            elapsed = time.monotonic() - (self._record_started_at or time.monotonic())
            remaining = max(0.0, MAX_SECONDS - elapsed)
            ratio = remaining / MAX_SECONDS
            still = self._recorder.is_recording
            if still:
                self._ui.set_state("recording", countdown_ratio=ratio)
                # Never paint live transcript onto the floating bar (was duplicating the tip).
            # Finish when wall clock hits max OR mic stream already stopped itself.
            if remaining <= 0 or not still:
                self._finish_recording()
                return
            self._countdown_job = self.root.after(50, tick)

        tick()

    def _finish_recording(self) -> None:
        if self._finishing:
            return
        self._finishing = True
        if self._countdown_job:
            self.root.after_cancel(self._countdown_job)
            self._countdown_job = None
        if self._live_stable_job:
            self.root.after_cancel(self._live_stable_job)
            self._live_stable_job = None
        if self._live_append_job:
            self.root.after_cancel(self._live_append_job)
            self._live_append_job = None
        # Commit any held-back words before we stop the stream (live mode only).
        if self._live_typing:
            try:
                self._flush_live_pending(force=True)
            except Exception:
                log.exception("flush live pending failed")

        session = self._stream_session
        wav_path = self._recorder.stop()
        peak = self._recorder.last_peak
        dur = self._recorder.last_duration
        typed_live = (self._typed_session or "").strip() if self._live_typing else ""
        log.info(
            "Recording stop. duration=%.2fs peak=%.4f wav=%s stream=%s typed_live=%d live_typing=%s",
            dur,
            peak,
            wav_path,
            bool(session),
            len(typed_live),
            self._live_typing,
        )
        bleep_done()  # stop cue

        if wav_path is None and session is None and not typed_live:
            self._ui.set_state("error")
            self._show_status(
                f"No speech heard (dur {dur:.1f}s). Check mic, then click again.",
                error=True,
                seconds=4.0,
            )
            self._finishing = False
            self.root.after(1500, lambda: self._ui.set_state("idle"))
            return

        # Live ON + already typed locked finals — do NOT run a second STT / paste.
        if self._live_typing and len(typed_live) >= 8:
            self._stream_session = None
            self._show_status("Done", seconds=2.0, below_gap=72)
            self._ui.set_state("idle")
            threading.Thread(
                target=self._cleanup_after_live_only,
                args=(wav_path, session),
                daemon=True,
            ).start()
            return

        self._ui.set_state("transcribing")
        provider = get_provider(get_active_provider_id())
        self._show_status(f"Transcribing with {provider.label}…", seconds=8.0, below_gap=72)
        threading.Thread(
            target=self._transcribe_and_paste,
            args=(wav_path, session),
            daemon=True,
        ).start()

    def _append_finish_space(self) -> None:
        """One trailing space after a finished take so the next dictation doesn't bunch."""
        if not is_windows():
            return
        target = self._target if self._target.root else self._tracker.last_target
        if not (target.root or target.focus):
            return
        try:
            if append_text(target, " "):
                log.info("Appended trailing space after finished take")
        except Exception:
            log.exception("trailing space append failed")

    def _cleanup_after_live_only(self, wav_path: Path | None, session) -> None:  # noqa: ANN001
        """Close stream + delete wav; never re-transcribe or re-type."""
        try:
            if session is not None:
                try:
                    # Drop stream — do not wait for / bill a second transcript.
                    if hasattr(session, "abandon"):
                        session.abandon()
                    else:
                        session.finish(timeout=3.0)
                except Exception:
                    log.exception("live-only stream close failed (ignored)")
            if wav_path is not None:
                try:
                    wav_path.unlink(missing_ok=True)
                except OSError:
                    pass
        finally:

            def done() -> None:
                self._append_finish_space()
                self._finishing = False
                self._stream_session = None
                self._typed_session = ""
                self._utterance_typed = ""
                self._utterance_finalized = False
                self._live_pending_core = ""
                self._live_pending_locked = False
                self._ui.set_state("idle")
                log.info("Live-only finish — skipped file/stream re-STT")

            try:
                self.root.after(0, done)
            except Exception:
                done()

    def _transcribe_and_paste(self, wav_path: Path | None, session) -> None:  # noqa: ANN001
        text = ""
        stream_text = ""
        file_text = ""
        err: str | None = None
        source = "none"
        typed_at_start = (self._typed_session or "").strip()
        # Safety: if live typed while this thread started, still skip conversion.
        if len(typed_at_start) >= 8:
            self._cleanup_after_live_only(wav_path, session)
            return
        try:
            if session is not None:
                try:
                    # Allow flush after full 50s capture (+ network).
                    stream_text = session.finish(timeout=70.0)
                    text = stream_text
                    source = "stream"
                    log.info("Stream STT ok: %r", text[:200] if text else "")
                except Exception as exc:
                    log.exception("Stream STT finish failed — trying file STT")
                    err = str(exc)
                    text = ""
                finally:
                    self._stream_session = None

            # Only run file STT when live typing did not already fill the box.
            if wav_path is not None and len((self._typed_session or "").strip()) < 8:
                try:
                    pid = get_active_provider_id()
                    provider = get_provider(pid)
                    if provider.enabled and provider.id == "xai":
                        api_key = resolve_api_key_for_provider(pid, env_var=provider.env_var)
                        if api_key:
                            transcribe = _import_stt()
                            file_text = transcribe(
                                wav_path,
                                api_key=api_key,
                                formatted=False,
                                language="en",
                                keyterms=keyterms_for_profile(self._accent_profile),
                            )
                            log.info("File STT ok: %r", file_text[:200] if file_text else "")
                except Exception as exc:
                    log.exception("File STT failed")
                    if not text.strip():
                        err = str(exc)

            # Prefer the longer complete transcript (file usually has full take).
            if file_text.strip() and len(file_text.strip()) >= len((text or "").strip()):
                text = file_text
                source = "file"
            elif not text.strip() and file_text.strip():
                text = file_text
                source = "file"
            elif not text.strip() and err:
                raise RuntimeError(err)
        except Exception as exc:
            err = str(exc)
            log.exception("STT failed")
        finally:
            if wav_path is not None:
                try:
                    wav_path.unlink(missing_ok=True)
                except OSError:
                    pass

        paste_text = normalize_dictation_text(text) if text else ""

        def done() -> None:
            self._finishing = False
            self._stream_session = None
            if self._live_append_job:
                try:
                    self.root.after_cancel(self._live_append_job)
                except Exception:
                    pass
                self._live_append_job = None
            if err and not paste_text.strip() and not self._typed_session.strip():
                self._ui.set_state("error")
                self._show_status(f"STT error: {err}", error=True, seconds=5.0)
                self.root.after(2000, lambda: self._ui.set_state("idle"))
                return
            if not paste_text.strip() and not self._typed_session.strip():
                self._ui.set_state("error")
                self._show_status("Empty transcription", error=True)
                self.root.after(1500, lambda: self._ui.set_state("idle"))
                return

            target = self._target if self._target.root else self._tracker.last_target
            injected = False
            typed = self._typed_session
            # Live already typed into the box — finish must NOT paste again.
            delta = ""
            mode = "noop"
            if typed.strip():
                mode = "live_only_keep"
                delta = ""
            elif paste_text.strip():
                delta = paste_text
                mode = "full_inject"

            if (target.root or target.focus) and is_windows():
                if mode == "full_inject" and delta:
                    injected = inject_text(target, delta)
                elif mode == "live_only_keep":
                    injected = True  # already in the box from live typing
                elif delta:
                    injected = append_text(target, delta)
                    if injected:
                        self._typed_session += delta
                if injected:
                    self._append_finish_space()
            self._typed_session = ""
            self._utterance_typed = ""
            self._utterance_finalized = False
            if injected:
                if mode == "live_only_keep":
                    self._show_status("Done", seconds=2.0, below_gap=72)
                else:
                    self._show_status("Done — inserted", seconds=2.0, below_gap=72)
            else:
                # Clipboard path: leave one trailing space for the next paste too.
                clip = (paste_text or typed or "").rstrip() + " "
                copy_to_clipboard_only(clip)
                self._show_status(
                    f"Copied — press Ctrl+V:{(paste_text or typed)[:60]}",
                    seconds=5.0,
                    below_gap=72,
                )
            self._target = FocusTarget(root=target.root, focus=target.focus)
            self._ui.set_state("idle")

        self.root.after(0, done)

    def _tray_notify(self, message: str) -> None:
        if self._tray_icon is not None:
            try:
                self._tray_icon.title = f"xTalk — {message[:80]}"
            except Exception:
                pass

    def _on_close_click(self) -> None:
        """X button used to hide the bar — that looked like a crash. Keep it visible."""
        log.info("Close clicked — keeping bar visible (use gear → Hide to tray / Quit)")
        self._show_from_tray()
        self._show_status(
            "Still here — gear → Hide to tray, or Quit to exit",
            seconds=4.0,
            below_gap=72,
        )

    def _hide_to_tray(self) -> None:
        log.info("Hiding to tray (gear/menu)")
        self.root.withdraw()
        self._visible = False
        self._tray_notify("xTalk hidden — tray icon → Show")

    def _show_from_tray(self) -> None:
        log.info("Showing bar from tray/close")
        try:
            self.root.deiconify()
            self.root.lift()
            self.root.attributes("-topmost", True)
            # Re-centre near top so it is easy to find after a vanish scare.
            self.root.update_idletasks()
            sw = self.root.winfo_screenwidth()
            self.root.geometry(f"{BAR_WIDTH}x{BAR_HEIGHT}+{(sw - BAR_WIDTH) // 2}+80")
        except Exception:
            log.exception("show_from_tray failed")
        self._visible = True

    def _quit(self) -> None:
        log.info("Quit requested")
        self._tracker.stop()
        if self._tray is not None:
            try:
                self._tray.stop()
            except Exception:
                pass
        self.root.quit()
        self.root.destroy()

    def _start_tray(self) -> None:
        try:
            import pystray
            from PIL import Image, ImageDraw

            def icon_image() -> Image.Image:
                img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
                d = ImageDraw.Draw(img)
                d.ellipse((4, 4, 60, 60), fill="#0a0a0f", outline="#000", width=2)
                d.ellipse((20, 24, 30, 36), fill="#1a1a2e")
                d.ellipse((34, 24, 44, 36), fill="#1a1a2e")
                return img

            menu = pystray.Menu(
                pystray.MenuItem("Show", lambda: self.root.after(0, self._show_from_tray), default=True),
                pystray.MenuItem("Hide", lambda: self.root.after(0, self._hide_to_tray)),
                pystray.MenuItem("Quit", lambda: self.root.after(0, self._quit)),
            )
            self._tray_icon = pystray.Icon("xtalk", icon_image(), "xTalk", menu)
            self._tray = self._tray_icon
            threading.Thread(target=self._tray_icon.run, daemon=True).start()
        except Exception:
            log.exception("Tray icon failed")

    def run(self) -> None:
        self._start_tray()
        self.root.mainloop()


def _ensure_single_instance() -> bool:
    """Return True if this process owns the instance lock; False if another xTalk is running."""
    if not is_windows():
        return True
    import ctypes

    kernel32 = ctypes.windll.kernel32
    user32 = ctypes.windll.user32
    kernel32.SetLastError(0)
    handle = kernel32.CreateMutexW(None, False, "Local\\Netwrx.xTalk.SingleInstance")
    if not handle:
        return True
    ERROR_ALREADY_EXISTS = 183
    if kernel32.GetLastError() == ERROR_ALREADY_EXISTS:
        log.warning("Another xTalk instance is already running — exiting this launch")
        # Tell the user why nothing appeared (installer "Launch" often hits this).
        user32.MessageBoxW(
            0,
            "xTalk is already running.\n\n"
            "Look for the floating mic bar near the top of the screen, "
            "or the tray icon.\n\n"
            "If you see nothing: open Task Manager, end all xtalk.exe "
            "and any pythonw dictation_bar, then start xTalk again.",
            "xTalk",
            0x00000040,  # MB_ICONINFORMATION
        )
        return False
    global _INSTANCE_MUTEX  # noqa: PLW0603
    _INSTANCE_MUTEX = handle
    return True


_INSTANCE_MUTEX = None


def main() -> None:
    if not is_windows():
        print("xTalk is intended for Windows. UI may still launch for dev testing.")

    if not _ensure_single_instance():
        raise SystemExit(0)


    # First-run / missing key → glossy BYOK wizard (User env), then bar.
    if not resolve_api_key_for_provider():
        from setup_wizard import run_setup_wizard

        log.info("No API key — launching setup wizard")
        if not run_setup_wizard(force=True):
            import ctypes

            ctypes.windll.user32.MessageBoxW(
                0,
                "Setup was cancelled.\n\n"
                "xTalk needs your xAI API key to work.\n"
                "Start xTalk again and paste a key from console.x.ai",
                "xTalk",
                0x00000030,
            )
            raise SystemExit("Setup cancelled — no API key configured.")

    log.info("Launching dictation bar (provider=%s)", get_active_provider_id())
    DictationApp().run()


if __name__ == "__main__":
    main()
