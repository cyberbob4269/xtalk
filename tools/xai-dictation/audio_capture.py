"""Microphone capture to 16 kHz mono WAV for xAI STT."""

from __future__ import annotations

import os
import tempfile
import threading
import time
import wave
from pathlib import Path

import numpy as np

SAMPLE_RATE = 16000
CHANNELS = 1
MAX_SECONDS = 50.0
MIN_SECONDS = 0.25
# USB mics can be quiet; keep this low so real speech still passes.
SILENCE_PEAK_THRESHOLD = 0.002


def temp_wav_path() -> Path:
    base = Path(tempfile.gettempdir()) / "xtalk"
    base.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(suffix=".wav", dir=str(base))
    os.close(fd)
    return Path(name)


class AudioRecorder:
    """Records mono 16 kHz audio up to MAX_SECONDS."""

    def __init__(self, on_pcm16=None) -> None:  # noqa: ANN001
        """
        on_pcm16: optional callback(bytes) receiving int16 LE PCM as it arrives
        (for live WebSocket STT). Called from the PortAudio callback thread.
        """
        self._lock = threading.Lock()
        self._frames: list[np.ndarray] = []
        self._stream = None
        self._recording = False
        self._started_at: float | None = None
        self._last_peak = 0.0
        self._last_duration = 0.0
        self._on_pcm16 = on_pcm16
        self._pcm_buf = bytearray()

    @property
    def is_recording(self) -> bool:
        with self._lock:
            return self._recording

    @property
    def last_peak(self) -> float:
        return self._last_peak

    @property
    def last_duration(self) -> float:
        return self._last_duration

    def start(self) -> None:
        import sounddevice as sd

        with self._lock:
            if self._recording:
                return
            self._frames = []
            self._pcm_buf = bytearray()
            self._recording = True
            self._started_at = time.monotonic()
            self._last_peak = 0.0
            self._last_duration = 0.0

        def callback(indata, _frames, _time, status) -> None:  # noqa: ANN001
            del status
            chunks: list[bytes] = []
            with self._lock:
                if not self._recording:
                    return
                self._frames.append(indata.copy())
                elapsed = time.monotonic() - (self._started_at or time.monotonic())
                if elapsed >= MAX_SECONDS:
                    self._recording = False
                if self._on_pcm16 is not None:
                    mono = indata[:, 0] if indata.ndim > 1 else indata.reshape(-1)
                    int16 = (np.clip(mono, -1.0, 1.0) * 32767.0).astype(np.int16)
                    self._pcm_buf.extend(int16.tobytes())
                    while len(self._pcm_buf) >= 3200:
                        chunks.append(bytes(self._pcm_buf[:3200]))
                        del self._pcm_buf[:3200]
            if chunks and self._on_pcm16 is not None:
                for piece in chunks:
                    try:
                        self._on_pcm16(piece)
                    except Exception:
                        pass

        self._stream = sd.InputStream(
            samplerate=SAMPLE_RATE,
            channels=CHANNELS,
            dtype="float32",
            callback=callback,
        )
        self._stream.start()

    def stop(self) -> Path | None:
        flush_pcm: bytes | None = None
        with self._lock:
            self._recording = False
            if self._pcm_buf and self._on_pcm16 is not None:
                flush_pcm = bytes(self._pcm_buf)
                self._pcm_buf = bytearray()
        if flush_pcm and self._on_pcm16 is not None:
            try:
                self._on_pcm16(flush_pcm)
            except Exception:
                pass
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception:
                pass
            self._stream = None

        with self._lock:
            if not self._frames:
                self._last_duration = 0.0
                self._last_peak = 0.0
                return None
            audio = np.concatenate(self._frames, axis=0)

        duration = float(len(audio) / SAMPLE_RATE)
        peak = float(np.max(np.abs(audio))) if len(audio) else 0.0
        self._last_duration = duration
        self._last_peak = peak

        if duration < MIN_SECONDS or peak < SILENCE_PEAK_THRESHOLD:
            return None

        pcm = np.clip(audio[:, 0] if audio.ndim > 1 else audio, -1.0, 1.0)
        int16 = (pcm * 32767.0).astype(np.int16)
        out = temp_wav_path()
        with wave.open(str(out), "wb") as wf:
            wf.setnchannels(CHANNELS)
            wf.setsampwidth(2)
            wf.setframerate(SAMPLE_RATE)
            wf.writeframes(int16.tobytes())
        return out
