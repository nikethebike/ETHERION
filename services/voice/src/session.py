
from enum import Enum


class VoiceSessionState(str, Enum):
    IDLE = "idle"
    CAPTURING = "capturing"
    PROCESSING = "processing"
    TRANSCRIBING = "transcribing"
    WAITING_FOR_CORE = "waiting_for_core"
    SYNTHESIZING = "synthesizing"
    PLAYING = "playing"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    FAILED = "failed"


_TERMINAL_STATES = {
    VoiceSessionState.COMPLETED,
    VoiceSessionState.CANCELLED,
    VoiceSessionState.FAILED,
}

_INTERRUPTION_STATES = {
    VoiceSessionState.CANCELLED,
    VoiceSessionState.FAILED,
}

_ALLOWED_TRANSITIONS = {
    VoiceSessionState.IDLE: {VoiceSessionState.CAPTURING},
    VoiceSessionState.CAPTURING: {VoiceSessionState.PROCESSING},
    VoiceSessionState.PROCESSING: {VoiceSessionState.TRANSCRIBING},
    VoiceSessionState.TRANSCRIBING: {VoiceSessionState.WAITING_FOR_CORE},
    VoiceSessionState.WAITING_FOR_CORE: {VoiceSessionState.SYNTHESIZING},
    VoiceSessionState.SYNTHESIZING: {VoiceSessionState.PLAYING},
    VoiceSessionState.PLAYING: {VoiceSessionState.COMPLETED},
}


class VoiceSession:
    __slots__ = ("_state", "_error", "_history")

    def __init__(self) -> None:
        self._state = VoiceSessionState.IDLE
        self._error: str | None = None
        self._history = [VoiceSessionState.IDLE]

    @property
    def state(self) -> VoiceSessionState:
        return self._state

    @property
    def error(self) -> str | None:
        return self._error

    @property
    def history(self) -> tuple[VoiceSessionState, ...]:
        return tuple(self._history)

    @property
    def is_terminal(self) -> bool:
        return self._state in _TERMINAL_STATES

    def _transition_to(self, new_state: VoiceSessionState) -> None:
        if not isinstance(new_state, VoiceSessionState):
            raise ValueError("new_state must be a VoiceSessionState")

        if self.is_terminal:
            raise ValueError("Cannot transition from a terminal voice session")

        allowed = _ALLOWED_TRANSITIONS.get(self._state, set())

        if new_state in _INTERRUPTION_STATES:
            allowed = allowed | _INTERRUPTION_STATES

        if new_state not in allowed:
            raise ValueError(
                f"Invalid voice session transition: "
                f"{self._state.value} -> {new_state.value}"
            )

        self._state = new_state
        self._history.append(new_state)

    def transition_to(self, new_state: VoiceSessionState) -> None:
        if new_state == VoiceSessionState.FAILED:
            raise ValueError("Use fail() to set the FAILED state")

        self._transition_to(new_state)

    def cancel(self) -> None:
        self._transition_to(VoiceSessionState.CANCELLED)

    def fail(self, reason: str) -> None:
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("Failure reason must be a non-empty string")

        self._transition_to(VoiceSessionState.FAILED)
        self._error = reason.strip()
