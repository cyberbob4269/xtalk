"""Win+H-style bar using Grok Imagine art + blue pulse overlays when recording."""

from __future__ import annotations

import math
import sys
import tkinter as tk
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageTk

from audio_capture import MAX_SECONDS


def _assets_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS) / "assets"  # type: ignore[attr-defined]
    return Path(__file__).resolve().parent / "assets"


ART_PATH = _assets_dir() / "xai_stt_bar.png"

# Display size — wide pill matching the Grok art aspect (~3.7:1)
BAR_WIDTH = 360
BAR_HEIGHT = 96
SS = 2  # supersample overlays

# Hit regions (logical px) — thirds matching settings | alien | close
_SETTINGS_BOX = (8, 12, 90, BAR_HEIGHT - 12)
_CLOSE_BOX = (BAR_WIDTH - 90, 12, BAR_WIDTH - 8, BAR_HEIGHT - 12)
_MIC_HIT = (95, 4, BAR_WIDTH - 95, BAR_HEIGHT - 4)
_MIC_CX = BAR_WIDTH // 2
_MIC_CY = BAR_HEIGHT // 2


def _load_art() -> Image.Image:
    if ART_PATH.is_file():
        im = Image.open(ART_PATH).convert("RGBA")
        return im.resize((BAR_WIDTH * SS, BAR_HEIGHT * SS), Image.Resampling.LANCZOS)
    # Fallback solid pill if art missing
    im = Image.new("RGBA", (BAR_WIDTH * SS, BAR_HEIGHT * SS), (14, 16, 24, 255))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle(
        (2, 2, BAR_WIDTH * SS - 2, BAR_HEIGHT * SS - 2),
        radius=BAR_HEIGHT * SS // 2,
        fill=(18, 20, 28, 255),
        outline=(0, 180, 255, 180),
        width=3,
    )
    return im


class AlienButtonCanvas:
    """Grok-art floating bar: settings | alien mic | close + recording pulse."""

    def __init__(
        self,
        master: tk.Misc,
        on_click,
        on_drag_start,
        on_settings=None,
        on_close=None,
    ) -> None:  # noqa: ANN001
        self.master = master
        self.on_click = on_click
        self.on_drag_start = on_drag_start
        self.on_settings = on_settings
        self.on_close = on_close
        self.state = "idle"
        self._pulse_phase = 0.0
        self._countdown_ratio = 1.0
        self._preview = ""
        self._anim_job: str | None = None
        self._drag_origin: tuple[int, int] | None = None
        self._press_region = "bar"

        self._art = _load_art()
        self._art_idle = self._art.copy()
        # Slightly brighter plate for active states
        self._art_hot = ImageEnhance.Brightness(self._art).enhance(1.08)

        self.canvas = tk.Canvas(
            master,
            width=BAR_WIDTH,
            height=BAR_HEIGHT,
            highlightthickness=0,
            bg="#010101",
            cursor="hand2",
        )
        self.canvas.pack()
        self.canvas.bind("<Button-1>", self._handle_press)
        self.canvas.bind("<ButtonRelease-1>", self._handle_release)
        self.canvas.bind("<B1-Motion>", self._handle_drag)

        self._photo: ImageTk.PhotoImage | None = None
        self.redraw()

    def set_state(self, state: str, countdown_ratio: float = 1.0) -> None:
        self.state = state
        self._countdown_ratio = max(0.0, min(1.0, countdown_ratio))
        if state == "idle":
            self._preview = ""
        if state == "recording":
            self._start_pulse()
        else:
            self._stop_pulse()
        self.redraw()

    def set_preview(self, text: str) -> None:
        """Show live / final transcript strip on the bar (recording or transcribing)."""
        self._preview = (text or "").strip()
        self.redraw()

    def _start_pulse(self) -> None:
        if self._anim_job is not None:
            return
        self._pulse_phase = 0.0
        self._tick_pulse()

    def _stop_pulse(self) -> None:
        if self._anim_job is not None:
            self.canvas.after_cancel(self._anim_job)
            self._anim_job = None

    def _tick_pulse(self) -> None:
        self._pulse_phase += 0.12
        self.redraw()
        self._anim_job = self.canvas.after(16, self._tick_pulse)

    def _hit_test(self, x: int, y: int) -> str:
        sx0, sy0, sx1, sy1 = _SETTINGS_BOX
        if sx0 <= x <= sx1 and sy0 <= y <= sy1:
            return "settings"
        cx0, cy0, cx1, cy1 = _CLOSE_BOX
        if cx0 <= x <= cx1 and cy0 <= y <= cy1:
            return "close"
        mx0, my0, mx1, my1 = _MIC_HIT
        if mx0 <= x <= mx1 and my0 <= y <= my1:
            return "mic"
        return "bar"

    def _handle_press(self, event) -> None:  # noqa: ANN001
        self._drag_origin = (event.x_root, event.y_root)
        self._press_region = self._hit_test(event.x, event.y)
        self.on_drag_start()

    def _handle_release(self, event) -> None:  # noqa: ANN001
        if self._drag_origin is None:
            return
        dx = abs(event.x_root - self._drag_origin[0])
        dy = abs(event.y_root - self._drag_origin[1])
        region = self._press_region
        self._drag_origin = None
        if dx >= 5 or dy >= 5:
            return
        if region == "mic":
            self.on_click()
        elif region == "settings" and self.on_settings:
            self.on_settings()
        elif region == "close" and self.on_close:
            self.on_close()

    def _handle_drag(self, event) -> None:  # noqa: ANN001
        if self._drag_origin is None:
            return
        dx = event.x_root - self._drag_origin[0]
        dy = event.y_root - self._drag_origin[1]
        if abs(dx) >= 3 or abs(dy) >= 3:
            x = self.master.winfo_x() + dx
            y = self.master.winfo_y() + dy
            self.master.geometry(f"+{x}+{y}")
            self._drag_origin = (event.x_root, event.y_root)

    def redraw(self) -> None:
        base = self._art_hot.copy() if self.state in ("recording", "transcribing") else self._art_idle.copy()
        pulse = 0.5 + 0.5 * math.sin(self._pulse_phase)
        cx, cy = _MIC_CX * SS, _MIC_CY * SS

        if self.state == "recording":
            # Outer cyan edge bloom on the whole pill
            edge = Image.new("RGBA", base.size, (0, 0, 0, 0))
            ed = ImageDraw.Draw(edge)
            ed.rounded_rectangle(
                (2, 2, base.size[0] - 2, base.size[1] - 2),
                radius=base.size[1] // 2,
                outline=(0, 220, 255, int(90 + 100 * pulse)),
                width=max(3, 4 * SS),
            )
            edge = edge.filter(ImageFilter.GaussianBlur(radius=2 * SS))
            base = Image.alpha_composite(base, edge)

            # Concentric blue pulses around alien head (eyes / bezel)
            for i, r in enumerate((78 * SS // 2, 62 * SS // 2, 48 * SS // 2)):
                alpha = int((55 + 70 * pulse) * (1.0 - i * 0.2))
                base = _glow_ring(base, cx, cy, r, "#00e5ff", alpha, blur=max(2, 3 * SS - i))

            # Hot core over eyes
            base = _glow_ring(base, cx, cy, 22 * SS, "#00bfff", int(140 * (0.45 + 0.55 * pulse)), blur=4 * SS)

            # Countdown arc
            if self._countdown_ratio < 1.0:
                arc = Image.new("RGBA", base.size, (0, 0, 0, 0))
                ad = ImageDraw.Draw(arc)
                rr = 40 * SS
                start = -90
                end = start + 360 * self._countdown_ratio
                ad.arc((cx - rr, cy - rr, cx + rr, cy + rr), start=start, end=end, fill=(0, 229, 255, 230), width=3 * SS)
                base = Image.alpha_composite(base, arc)

            # Seconds remaining (hidden once live transcript is showing)
            if not self._preview:
                secs = max(1, int(math.ceil(self._countdown_ratio * MAX_SECONDS)))
                label = Image.new("RGBA", base.size, (0, 0, 0, 0))
                ld = ImageDraw.Draw(label)
                text = f"{secs}s"
                ld.text((cx - 12 * SS, base.size[1] - 18 * SS), text, fill=(0, 229, 255, 230))
                base = Image.alpha_composite(base, label)

        elif self.state == "transcribing":
            base = _glow_ring(base, cx, cy, 50 * SS, "#4aa8ff", 100, blur=5 * SS)
        elif self.state == "error":
            base = _glow_ring(base, cx, cy, 50 * SS, "#ff3355", 140, blur=5 * SS)

        display = base.resize((BAR_WIDTH, BAR_HEIGHT), Image.Resampling.LANCZOS)
        self._photo = ImageTk.PhotoImage(display)
        self.canvas.delete("all")
        self.canvas.create_image(0, 0, anchor="nw", image=self._photo)
        if self._preview and self.state in ("recording", "transcribing"):
            self.canvas.create_rectangle(
                10,
                BAR_HEIGHT - 30,
                BAR_WIDTH - 10,
                BAR_HEIGHT - 6,
                fill="#0a0c14",
                outline="#1a3048",
            )
            self.canvas.create_text(
                BAR_WIDTH // 2,
                BAR_HEIGHT - 18,
                text=self._preview,
                fill="#9ad4ff",
                font=("Segoe UI", 9),
                width=BAR_WIDTH - 28,
                justify="center",
            )


def _glow_ring(base: Image.Image, cx: int, cy: int, r: int, color: str, alpha: int, blur: int = 3) -> Image.Image:
    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    h = color.lstrip("#")
    rgb = (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    od.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(*rgb, max(0, min(255, alpha))))
    # Punch hole so it's a ring-ish bloom, not a solid disc
    inner = max(4, r - max(8, r // 3))
    od.ellipse((cx - inner, cy - inner, cx + inner, cy + inner), fill=(0, 0, 0, 0))
    overlay = overlay.filter(ImageFilter.GaussianBlur(radius=blur))
    return Image.alpha_composite(base.convert("RGBA"), overlay)


WINDOW_SIZE = BAR_WIDTH
WINDOW_HEIGHT = BAR_HEIGHT
