
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class VoiceConfig:
    sample_rate_hz: int = 16_000
    channels: int = 1
    sample_width_bytes: int = 2
    chunk_duration_ms: int = 20
    max_recording_seconds: int = 120
    audio_queue_max_chunks: int = 50

    def __post_init__(self) -> None:
        self.validate()

    def validate(self) -> None:
        integer_fields = (
            "sample_rate_hz",
            "channels",
            "sample_width_bytes",
            "chunk_duration_ms",
            "max_recording_seconds",
            "audio_queue_max_chunks",
        )

        for field in integer_fields:
            value = getattr(self, field)

            if isinstance(value, bool) or not isinstance(value, int):
                raise ValueError(f"{field} must be an integer")

            if value <= 0:
                raise ValueError(f"{field} must be positive")

        if self.sample_rate_hz != 16_000:
            raise ValueError("Only 16000 Hz audio is supported")

        if self.channels != 1:
            raise ValueError("Only mono audio is supported")

        if self.sample_width_bytes != 2:
            raise ValueError("Only signed 16-bit PCM is supported")

        if not 10 <= self.chunk_duration_ms <= 100:
            raise ValueError("chunk_duration_ms must be between 10 and 100")

        if self.max_recording_seconds > 600:
            raise ValueError("max_recording_seconds cannot exceed 600")

        if self.audio_queue_max_chunks > 10_000:
            raise ValueError("audio_queue_max_chunks cannot exceed 10000")

    @property
    def bytes_per_second(self) -> int:
        return (
            self.sample_rate_hz
            * self.channels
            * self.sample_width_bytes
        )

    @property
    def max_recording_bytes(self) -> int:
        return self.bytes_per_second * self.max_recording_seconds

    @property
    def chunk_size_bytes(self) -> int:
        return (
            self.bytes_per_second
            * self.chunk_duration_ms
            // 1000
        )
