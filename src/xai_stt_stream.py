"""Live xAI Speech-to-Text over WebSocket (interim results for the dictation bar)."""

from __future__ import annotations

import asyncio
import json
import logging
import queue
import threading
from typing import Callable, Sequence
from urllib.parse import urlencode

log = logging.getLogger("xtalk.stt_stream")

XAI_STT_WS = "wss://api.x.ai/v1/stt"
# 100 ms of PCM16 mono @ 16 kHz
PCM_CHUNK_BYTES = 3200

OnPartial = Callable[[str, bool], None]  # (text, is_final-ish display update)


def build_stt_ws_url(
    *,
    sample_rate: int = 16000,
    interim_results: bool = True,
    language: str = "en",
    endpointing_ms: int = 400,
    keyterms: Sequence[str] | None = None,
    smart_turn: float | None = None,
    smart_turn_timeout_ms: int | None = None,
) -> str:
    """
    Build the streaming STT WebSocket URL (pure function — unit-tested).

    Scottish / careful pacing uses longer endpointing + Smart Turn so mid-sentence
    pauses do not cut the utterance early.
    """
    params: list[tuple[str, str]] = [
        ("sample_rate", str(sample_rate)),
        ("encoding", "pcm"),
        ("interim_results", "true" if interim_results else "false"),
        ("language", language or "en"),
        ("endpointing", str(max(0, min(5000, int(endpointing_ms))))),
    ]
    if smart_turn is not None:
        params.append(("smart_turn", str(float(smart_turn))))
        timeout = smart_turn_timeout_ms if smart_turn_timeout_ms is not None else 4000
        params.append(("smart_turn_timeout", str(max(1, min(5000, int(timeout))))))
    for term in keyterms or ():
        t = (term or "").strip()
        if t:
            params.append(("keyterm", t[:50]))
    return f"{XAI_STT_WS}?{urlencode(params)}"


class StreamingSTTSession:
    """
    Push-to-talk streaming session.

    Feed int16 LE PCM via ``feed_pcm16``. Call ``finish()`` when the mic stops —
    returns the best full transcript (``transcript.done`` preferred).
    """

    def __init__(
        self,
        api_key: str,
        *,
        sample_rate: int = 16000,
        on_partial: OnPartial | None = None,
        interim_results: bool = True,
        language: str = "en",
        endpointing_ms: int = 400,
        keyterms: Sequence[str] | None = None,
        smart_turn: float | None = None,
        smart_turn_timeout_ms: int | None = None,
    ) -> None:
        self._api_key = (api_key or "").strip()
        if not self._api_key:
            raise RuntimeError("XAI API key is required for streaming STT")
        self._sample_rate = sample_rate
        self._on_partial = on_partial
        self._interim = interim_results
        self._language = language or "en"
        self._endpointing_ms = endpointing_ms
        self._keyterms = tuple(keyterms or ())
        self._smart_turn = smart_turn
        self._smart_turn_timeout_ms = smart_turn_timeout_ms

        self._audio_q: queue.Queue[bytes | None] = queue.Queue()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: threading.Thread | None = None
        self._ready = threading.Event()
        self._done = threading.Event()
        self._error: str | None = None
        self._final_text = ""
        self._live = ""
        self._started = False
        self.ws_url = build_stt_ws_url(
            sample_rate=sample_rate,
            interim_results=interim_results,
            language=self._language,
            endpointing_ms=endpointing_ms,
            keyterms=self._keyterms,
            smart_turn=smart_turn,
            smart_turn_timeout_ms=smart_turn_timeout_ms,
        )

    @property
    def error(self) -> str | None:
        return self._error

    def start(self) -> None:
        if self._started:
            return
        self._started = True
        self._thread = threading.Thread(target=self._thread_main, name="xtalk-stt-ws", daemon=True)
        self._thread.start()
        if not self._ready.wait(timeout=20.0):
            self._error = self._error or "Streaming STT failed to become ready"
            raise RuntimeError(self._error)

    def feed_pcm16(self, pcm: bytes) -> None:
        if not pcm or self._done.is_set() or self._error:
            return
        self._audio_q.put(pcm)

    def abandon(self) -> None:
        """Drop the stream without waiting for a final transcript (live text already typed)."""
        try:
            self._audio_q.put(None)
        except Exception:
            pass
        self._done.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.0)

    def finish(self, timeout: float = 45.0) -> str:
        """Signal end of audio and return final transcript (may be empty)."""
        self._audio_q.put(None)  # sentinel → audio.done
        self._done.wait(timeout=timeout)
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)
        if self._error and not self._final_text and not self._live:
            raise RuntimeError(self._error)
        return (self._final_text or self._live).strip()

    def _emit_partial(self, *, locked: bool = False) -> None:
        if self._on_partial and self._live:
            try:
                self._on_partial(self._live, locked)
            except Exception:
                log.exception("on_partial failed")

    def _thread_main(self) -> None:
        try:
            asyncio.run(self._run())
        except Exception as exc:
            self._error = str(exc)
            log.exception("Streaming STT crashed")
        finally:
            self._ready.set()
            self._done.set()

    async def _run(self) -> None:
        import websockets
        from websockets.exceptions import ConnectionClosed

        url = self.ws_url
        headers = {"Authorization": f"Bearer {self._api_key}"}
        log.info(
            "STT stream connect endpointing=%sms smart_turn=%s keyterms=%d",
            self._endpointing_ms,
            self._smart_turn,
            len(self._keyterms),
        )

        try:
            async with websockets.connect(
                url,
                additional_headers=headers,
                max_size=8 * 1024 * 1024,
                open_timeout=20,
            ) as ws:
                raw = await asyncio.wait_for(ws.recv(), timeout=20)
                msg = json.loads(raw)
                if msg.get("type") != "transcript.created":
                    raise RuntimeError(f"Unexpected STT hello: {msg!r}"[:240])
                self._ready.set()

                sender = asyncio.create_task(self._send_audio(ws))
                try:
                    async for message in ws:
                        if isinstance(message, bytes):
                            continue
                        event = json.loads(message)
                        et = event.get("type")
                        if et == "error":
                            self._error = str(event.get("message") or event)
                            log.error("STT stream error: %s", self._error)
                            break
                        if et == "transcript.partial":
                            self._handle_partial(event)
                        elif et == "transcript.done":
                            text = event.get("text")
                            if isinstance(text, str) and text.strip():
                                self._final_text = text.strip()
                                self._live = self._final_text
                                self._emit_partial(locked=True)
                            break
                finally:
                    sender.cancel()
                    try:
                        await sender
                    except asyncio.CancelledError:
                        pass
        except ConnectionClosed as exc:
            if not self._final_text and not self._live:
                self._error = f"STT connection closed: {exc}"
        except Exception as exc:
            self._error = str(exc)
            raise
        finally:
            self._done.set()

    def _handle_partial(self, event: dict) -> None:
        text = event.get("text")
        if not isinstance(text, str):
            return
        text = text.strip()
        if not text:
            return
        # Latest server text wins for the live bar (interim ~every 500 ms).
        self._live = text
        # Prefer utterance-final (speech_final) as locked when present.
        locked = bool(event.get("speech_final") or event.get("is_final"))
        self._emit_partial(locked=locked)

    async def _send_audio(self, ws) -> None:  # noqa: ANN001
        loop = asyncio.get_running_loop()
        buf = bytearray()
        while True:
            chunk = await loop.run_in_executor(None, self._audio_q.get)
            if chunk is None:
                if buf:
                    await ws.send(bytes(buf))
                    buf.clear()
                # PTT: force finalize, then close audio.
                await ws.send(json.dumps({"type": "finalize"}))
                await ws.send(json.dumps({"type": "audio.done"}))
                return
            buf.extend(chunk)
            while len(buf) >= PCM_CHUNK_BYTES:
                piece = bytes(buf[:PCM_CHUNK_BYTES])
                del buf[:PCM_CHUNK_BYTES]
                await ws.send(piece)
