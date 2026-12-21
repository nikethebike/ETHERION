from typing import Protocol

from .vad_types import VADEvent
from .voice_types import AudioBuffer, Transcript


class AudioInput(Protocol):
    async def capture(self, max_duration_seconds: int) -> AudioBuffer:
        """Capture audio from the selected input device."""
        ...


class VoiceActivityDetector(Protocol):
    def process_frame(self, frame: bytes) -> tuple[VADEvent, ...]:
        """Process one audio frame and return VAD events."""
        ...

    def reset(self) -> None:
        """Reset the detector state."""
        ...

    def flush(self) -> tuple[VADEvent, ...]:
        """Finish processing and return any pending events."""
        ...


class SpeechRecognizer(Protocol):
    async def transcribe(self, audio: AudioBuffer) -> Transcript:
        """Convert audio into text."""
        ...


class SpeechSynthesizer(Protocol):
    async def synthesize(self, text: str) -> AudioBuffer:
        """Convert text into speech audio."""
        ...


class AudioOutput(Protocol):
    async def play(self, audio: AudioBuffer) -> None:
        """Play audio through the selected output device."""
        ...

    async def stop(self) -> None:
        """Stop current audio playback."""
        ...
