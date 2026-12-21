
from dataclasses import dataclass
import math


@dataclass(frozen=True, slots=True)
class AudioBuffer:
    data: bytes
    sample_rate_hz: int = 16_000
    channels: int = 1
    sample_width_bytes: int = 2

    def __post_init__(self) -> None:
        self.validate()

    def validate(self) -> None:
        if not isinstance(self.data, bytes):
            raise ValueError("Audio data must be bytes")

        if not self.data:
            raise ValueError("Audio data cannot be empty")

        for name, value in (
            ("sample_rate_hz", self.sample_rate_hz),
            ("channels", self.channels),
            ("sample_width_bytes", self.sample_width_bytes),
        ):
            if isinstance(value, bool) or not isinstance(value, int):
                raise ValueError(f"{name} must be an integer")

            if value <= 0:
                raise ValueError(f"{name} must be positive")

        if self.sample_rate_hz != 16_000:
            raise ValueError("Audio must use 16000 Hz")

        if self.channels != 1:
            raise ValueError("Audio must be mono")

        if self.sample_width_bytes != 2:
            raise ValueError("Audio must use 16-bit PCM")

        if len(self.data) % self.sample_width_bytes != 0:
            raise ValueError("Audio data contains an incomplete sample")

    @property
    def duration_seconds(self) -> float:
        bytes_per_second = (
            self.sample_rate_hz
            * self.channels
            * self.sample_width_bytes
        )

        return len(self.data) / bytes_per_second


@dataclass(frozen=True, slots=True)
class Transcript:
    text: str
    language: str | None = None
    confidence: float | None = None
    is_final: bool = True

    def __post_init__(self) -> None:
        self.validate()

    def validate(self) -> None:
        if not isinstance(self.text, str):
            raise ValueError("Transcript text must be a string")

        if not self.text.strip():
            raise ValueError("Transcript text cannot be empty")

        if self.language is not None:
            if not isinstance(self.language, str) or not self.language.strip():
                raise ValueError("language must be a non-empty string")

        if self.confidence is not None:
            if isinstance(self.confidence, bool):
                raise ValueError("confidence must be a finite number")

            if not isinstance(self.confidence, (int, float)):
                raise ValueError("confidence must be a finite number")

            if not math.isfinite(self.confidence):
                raise ValueError("confidence must be a finite number")

            if not 0.0 <= self.confidence <= 1.0:
                raise ValueError("confidence must be between 0 and 1")

        if not isinstance(self.is_final, bool):
            raise ValueError("is_final must be a boolean")
