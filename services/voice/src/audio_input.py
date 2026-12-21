import asyncio
import threading
from collections.abc import Callable
from typing import Any

import sounddevice as sd

from .config import VoiceConfig
from .voice_types import AudioBuffer


class AudioCaptureError(RuntimeError):
    """Base error for audio capture failures."""


class AudioInputDeviceError(AudioCaptureError):
    """The input device could not be opened or used."""


class AudioCaptureTimeout(AudioCaptureError):
    """The audio stream did not complete in time."""


class SoundDeviceAudioInput:
    """Capture mono 16-bit PCM audio using PortAudio."""

    def __init__(
        self,
        config: VoiceConfig | None = None,
        device_id: int | str | None = None,
        stream_factory: Callable[..., Any] | None = None,
    ) -> None:
        self._config = config or VoiceConfig()
        self._device_id = device_id
        self._stream_factory = stream_factory or sd.RawInputStream

    async def capture(self, max_duration_seconds: int) -> AudioBuffer:
        self._validate_duration(max_duration_seconds)
        return await asyncio.to_thread(
            self._capture_sync,
            max_duration_seconds,
        )

    def _validate_duration(self, duration: int) -> None:
        if isinstance(duration, bool) or not isinstance(duration, int):
            raise ValueError("max_duration_seconds must be an integer")

        if duration <= 0:
            raise ValueError("max_duration_seconds must be positive")

        if duration > self._config.max_recording_seconds:
            raise ValueError(
                "max_duration_seconds exceeds the configured recording limit"
            )

    def _capture_sync(self, duration: int) -> AudioBuffer:
        target_bytes = self._config.bytes_per_second * duration
        chunk_frames = (
            self._config.sample_rate_hz
            * self._config.chunk_duration_ms
            // 1000
        )

        audio_data = bytearray()
        completed = threading.Event()
        callback_error: list[AudioCaptureError] = []

        def callback(
            indata: bytes,
            frames: int,
            time_info: Any,
            status: Any,
        ) -> Any:
            try:
                if getattr(status, "input_overflow", False):
                    raise AudioCaptureError(
                        "Microphone input buffer overflowed"
                    )

                expected_bytes = (
                    frames
                    * self._config.channels
                    * self._config.sample_width_bytes
                )

                if len(indata) != expected_bytes:
                    raise AudioCaptureError(
                        "Audio callback returned an invalid buffer size"
                    )

                remaining = target_bytes - len(audio_data)

                if remaining > 0:
                    audio_data.extend(indata[:remaining])

                if len(audio_data) >= target_bytes:
                    completed.set()
                    return sd.CallbackStop

                return None

            except AudioCaptureError as exc:
                callback_error.append(exc)
                completed.set()
                return sd.CallbackAbort

            except Exception as exc:
                callback_error.append(
                    AudioCaptureError(
                        f"Unexpected audio callback error: {exc}"
                    )
                )
                completed.set()
                return sd.CallbackAbort

        try:
            with self._stream_factory(
                samplerate=self._config.sample_rate_hz,
                channels=self._config.channels,
                dtype="int16",
                blocksize=chunk_frames,
                device=self._device_id,
                callback=callback,
            ) as stream:
                finished = completed.wait(timeout=duration + 2)

                if not finished:
                    stream.stop()
                    raise AudioCaptureTimeout(
                        "Audio capture did not complete before timeout"
                    )

        except AudioCaptureError:
            raise

        except Exception as exc:
            if callback_error:
                raise callback_error[0] from exc

            raise AudioInputDeviceError(
                f"Could not capture audio: {exc}"
            ) from exc

        if callback_error:
            raise callback_error[0]

        if len(audio_data) != target_bytes:
            raise AudioCaptureError(
                "Audio capture completed with an unexpected data length"
            )

        return AudioBuffer(data=bytes(audio_data))
