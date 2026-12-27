from __future__ import annotations

import asyncio
import wave
from pathlib import Path

from .tts_worker_client import QwenTTSWorkerClient
from .voice_types import AudioBuffer


DEFAULT_PROFILE_ID = "etherion_clone_02"


class TTSSynthesisError(RuntimeError):
    """Raised when generated audio cannot be converted into AudioBuffer."""


class QwenSpeechSynthesizer:
    """Adapt the Qwen TTS worker to the SpeechSynthesizer contract."""

    def __init__(
        self,
        client: QwenTTSWorkerClient,
        profile_id: str = DEFAULT_PROFILE_ID,
        *,
        stream_audio: bool = False,
    ) -> None:
        if not isinstance(profile_id, str) or not profile_id.strip():
            raise ValueError("profile_id must not be empty")

        self._client = client
        self._profile_id = profile_id
        self._stream_audio = stream_audio

    @property
    def profile_id(self) -> str:
        return self._profile_id

    async def synthesize_into(self, text, emit) -> None:
        if not self._stream_audio:
            await emit(await self.synthesize(text))
            return

        async def send(pcm):
            await emit(AudioBuffer(data=pcm))

        await self._client.stream(text, self._profile_id, send)

    async def synthesize(self, text: str) -> AudioBuffer:
        audio_path = await self._client.synthesize(
            text=text,
            profile_id=self._profile_id,
        )

        return await asyncio.to_thread(
            self.read_audio,
            audio_path,
        )

    @staticmethod
    def read_audio(audio_path: Path) -> AudioBuffer:
        try:
            with wave.open(str(audio_path), "rb") as wav:
                channels = wav.getnchannels()
                sample_width = wav.getsampwidth()
                sample_rate = wav.getframerate()
                frame_count = wav.getnframes()
                compression = wav.getcomptype()

                if compression != "NONE":
                    raise TTSSynthesisError(
                        "Generated WAV must use uncompressed PCM."
                    )

                if channels != 1:
                    raise TTSSynthesisError(
                        f"Expected mono audio, got {channels} channels."
                    )

                if sample_width != 2:
                    raise TTSSynthesisError(
                        f"Expected 16-bit PCM, got {sample_width * 8}-bit."
                    )

                if sample_rate != 16_000:
                    raise TTSSynthesisError(
                        f"Expected 16000 Hz, got {sample_rate} Hz."
                    )

                if frame_count <= 0:
                    raise TTSSynthesisError(
                        "Generated WAV contains no audio frames."
                    )

                audio_data = wav.readframes(frame_count)

                expected_size = frame_count * channels * sample_width

                if len(audio_data) != expected_size:
                    raise TTSSynthesisError(
                        "Generated WAV contains incomplete audio data."
                    )

                return AudioBuffer(
                    data=audio_data,
                    sample_rate_hz=sample_rate,
                    channels=channels,
                    sample_width_bytes=sample_width,
                )

        except TTSSynthesisError:
            raise
        except (wave.Error, EOFError, OSError) as exc:
            raise TTSSynthesisError(
                f"Could not read generated WAV: {exc}"
            ) from exc
