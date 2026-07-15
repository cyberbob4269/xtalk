"""Simple Windows cue sounds for target-change / pause feedback."""

from __future__ import annotations

import sys
import threading
from pathlib import Path

def _assets_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS) / "assets"  # type: ignore[attr-defined]
    return Path(__file__).resolve().parent / "assets"


_ASSETS = _assets_dir()
_TARGET_WAV = _ASSETS / "bleep_target.wav"
_DONE_WAV = _ASSETS / "bleep_done.wav"


def _play_wav(path: Path) -> None:
    if sys.platform != "win32" or not path.is_file():
        _beep_fallback()
        return

    def run() -> None:
        try:
            import winsound

            winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_NODEFAULT)
        except Exception:
            _beep_fallback()

    threading.Thread(target=run, daemon=True).start()


def _beep_fallback() -> None:
    if sys.platform != "win32":
        return
    try:
        import winsound

        winsound.MessageBeep(winsound.MB_ICONASTERISK)
    except Exception:
        pass


def bleep_target_changed() -> None:
    """Short cue when the remembered text box changes (or recording pauses)."""
    _play_wav(_TARGET_WAV)


def bleep_done() -> None:
    _play_wav(_DONE_WAV)
