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
        # Long VAD segments can exceed the exported Zipformer encoder window.
        # Cut at the quietest 100 ms interval and keep one transcript per command.
        rate = audio.sample_rate_hz
        parts = []
        while len(samples):
            end = len(samples)
            if end > 12 * rate:
                window = rate // 10
                region = samples[7 * rate:11 * rate].reshape(-1, window)
                quiet = int(np.argmin(np.mean(region ** 2, axis=1)))
                end = 7 * rate + quiet * window + window // 2
            stream = self._recognizer.create_stream()
            stream.accept_waveform(rate, samples[:end])
            self._recognizer.decode_stream(stream)
            parts.append(stream.result.text.strip())
            samples = samples[end:]
        text = " ".join(filter(None, parts))
        if not text:
            raise NoSpeech
        return Transcript(text=text, language="ru")
