from __future__ import annotations

import asyncio
import concurrent.futures
import threading
from collections.abc import Callable
from typing import Any

import sounddevice as sd

from .voice_types import AudioBuffer


class AudioOutputError(RuntimeError):
    """Base error for audio playback failures."""


class AudioOutputDeviceError(AudioOutputError):
    """The output device could not be opened or started."""


class AudioPlaybackError(AudioOutputError):
    """Audio playback failed."""


class _Playback:
    """One stream and its cancellation state, shared with the audio thread."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.cancelled = threading.Event()
        self.stream: Any | None = None
        self.pending: concurrent.futures.Future | None = None

    def abort(self) -> None:
        with self.lock:
            if self.pending is not None:
                self.pending.cancel()
            if self.stream is not None:
                try:
                    self.stream.abort(ignore_errors=False)
                except Exception as exc:
                    raise AudioPlaybackError(f"Could not stop audio playback: {exc}") from exc
                self.stream = None


class SoundDeviceAudioOutput:
    """Play mono PCM audio using PortAudio."""

    def __init__(
        self,
        device_id: int | str | None = None,
        stream_factory: Callable[..., Any] | None = None,
        reference: Callable[[bytes], None] | None = None,
    ) -> None:
        self._reference = reference
        self._device_id = device_id
        self._settings = {}
        self._stream_factory = stream_factory or sd.RawOutputStream
        self._play_lock = asyncio.Lock()
        self._generation = 0
        self._current: _Playback | None = None

    def prepare_route(self, name: str):
        """Check the WASAPI format now. Commit only after Windows verifies the switch."""
        try:
            matches = [
                i for host in sd.query_hostapis() if host["name"] == "Windows WASAPI"
                for i in host["devices"] if sd.query_devices(i)["max_output_channels"]
                and sd.query_devices(i)["name"].casefold() == name.casefold()
            ]
            if len(matches) != 1:
                raise OSError("No unique PortAudio output. Refresh the device list by restarting.")
            settings = sd.WasapiSettings(auto_convert=True)
            sd.check_output_settings(device=matches[0], channels=1, dtype="int16",
                                     samplerate=16000, extra_settings=settings)
        except sd.PortAudioError as error:
            raise OSError("Output cannot play speech") from error

        def commit():
            self._device_id = matches[0]
            self._settings = {"extra_settings": settings}

        return commit

    async def play(self, audio: AudioBuffer) -> None:
        if not isinstance(audio, AudioBuffer):
            raise ValueError("audio must be an AudioBuffer")

        await self._play(audio)

    async def play_queue(self, queue: asyncio.Queue[AudioBuffer | None]) -> None:
        """Keep PortAudio open across PCM packets and sentence boundaries."""
        first = await queue.get()
        if first is not None:
            await self._play(first, queue)

    async def _play(self, audio, queue=None):
        loop = asyncio.get_running_loop()
        generation = self._generation
        async with self._play_lock:
            if generation != self._generation:
                return
            playback = _Playback()
            self._current = playback
            worker = asyncio.create_task(asyncio.to_thread(self._play_sync, audio, playback, queue, loop))
            try:
                # Cancelling to_thread alone leaves the native write running.
                await asyncio.shield(worker)
            except asyncio.CancelledError:
                playback.cancelled.set()
                await asyncio.gather(
                    asyncio.to_thread(playback.abort), worker, return_exceptions=True
                )
                raise
            finally:
                self._current = None

    async def stop(self) -> None:
        """Invalidate queued calls and interrupt only the current stream."""
        self._generation += 1
        playback = self._current
        if playback is not None:
            playback.cancelled.set()
            await asyncio.to_thread(playback.abort)

    def _play_sync(self, audio: AudioBuffer, playback: _Playback, queue, loop) -> None:
        if playback.cancelled.is_set():
            return
        try:
            stream = self._stream_factory(
                samplerate=audio.sample_rate_hz,
                channels=audio.channels,
                dtype="int16",
                device=self._device_id,
                blocksize=0,
                **self._settings,
            )
        except Exception as exc:
            raise AudioOutputDeviceError(f"Could not open audio output device: {exc}") from exc

        error = None
        try:
            with playback.lock:
                if playback.cancelled.is_set():
                    return
                try:
                    stream.start()
                except Exception as exc:
                    raise AudioOutputDeviceError(f"Could not start audio output device: {exc}") from exc
                playback.stream = stream

            while audio is not None and not playback.cancelled.is_set():
                if self._reference is None:
                    stream.write(audio.data)
                else:
                    size = audio.sample_rate_hz // 50 * audio.sample_width_bytes
                    for offset in range(0, len(audio.data), size):
                        if playback.cancelled.is_set():
                            break
                        chunk = audio.data[offset:offset + size]
                        stream.write(chunk)
                        self._reference(chunk)
                if queue is None:
                    break
                with playback.lock:
                    if playback.cancelled.is_set():
                        break
                    playback.pending = asyncio.run_coroutine_threadsafe(queue.get(), loop)
                audio = playback.pending.result()
            # Once the write returns, drain the final PortAudio buffers.
            # Never race a native stop/close against abort.
            with playback.lock:
                if not playback.cancelled.is_set():
                    stream.stop(ignore_errors=False)
                playback.stream = None
        except AudioOutputError as exc:
            error = exc
        except Exception as exc:
            if not playback.cancelled.is_set():
                error = AudioPlaybackError(f"Audio playback failed: {exc}")
        finally:
            with playback.lock:
                playback.stream = None
            try:
                stream.close(ignore_errors=False)
            except Exception as exc:
                if error is None:
                    error = AudioPlaybackError(f"Could not close audio output stream: {exc}")

        if error is not None:
            raise error
