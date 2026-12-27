"""Local Russian transcription for complete VAD segments."""

import asyncio
from pathlib import Path

from .setup_asr import FILES, MODEL_DIR
from .voice_types import AudioBuffer, Transcript


class NoSpeech(ValueError):
    """The decoder emitted no words for this segment."""


class RussianRecognizer:
    def __init__(self, directory: Path = MODEL_DIR) -> None:
        files = [directory / name for name in FILES]
        if not all(path.is_file() for path in files):
            raise FileNotFoundError("Run python -m services.voice.src.setup_asr first")
        import sherpa_onnx

        self._recognizer = sherpa_onnx.OfflineRecognizer.from_transducer(
            *(str(path) for path in files), provider="cpu", num_threads=2
        )

    async def transcribe(self, audio: AudioBuffer) -> Transcript:
        return await asyncio.to_thread(self._decode, audio)

    def _decode(self, audio: AudioBuffer) -> Transcript:
        import numpy as np

        samples = np.frombuffer(audio.data, dtype="<i2").astype(np.float32) / 32768
        stream = self._recognizer.create_stream()
        stream.accept_waveform(audio.sample_rate_hz, samples)
        self._recognizer.decode_stream(stream)
        text = stream.result.text.strip()
        if not text:
            raise NoSpeech
        return Transcript(text=text, language="ru")
