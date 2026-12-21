from dataclasses import dataclass
from enum import Enum

from .voice_types import AudioBuffer


class VADState(Enum):
    IDLE = "idle"
    SPEECH_CANDIDATE = "speech_candidate"
    SPEAKING = "speaking"
    SILENCE_CANDIDATE = "silence_candidate"


class VADEventType(Enum):
    SPEECH_STARTED = "speech_started"
    SPEECH_ENDED = "speech_ended"


@dataclass(frozen=True, slots=True)
class VADEvent:
    event_type: VADEventType
    audio: AudioBuffer | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.event_type, VADEventType):
            raise ValueError("event_type must be a VADEventType")

        if self.event_type is VADEventType.SPEECH_STARTED:
            if self.audio is not None:
                raise ValueError("SPEECH_STARTED event cannot contain audio")

        elif self.event_type is VADEventType.SPEECH_ENDED:
            if not isinstance(self.audio, AudioBuffer):
                raise ValueError("SPEECH_ENDED event must contain AudioBuffer")
