import math
import statistics
import struct
from collections import deque

from .vad_config import VADConfig
from .vad_types import VADState, VADEvent, VADEventType
from .voice_types import AudioBuffer


class EnergyVAD:
    """Streaming energy-based voice activity detector."""

    def __init__(self, config: VADConfig | None = None) -> None:
        self.config = config or VADConfig()

        self._frame_samples = (
            16_000 * self.config.frame_duration_ms // 1000
        )
        self._frame_bytes = self._frame_samples * 2

        self._pre_roll: deque[bytes] = deque(
            maxlen=self.config.frames_for_pre_roll
        )

        self._segment: list[bytes] = []
        self._state = VADState.IDLE

        self._noise_floor_dbfs = self.config.noise_floor_initial_dbfs
        self._speech_candidate_frames = 0
        self._silence_frames = 0
        self._calibration_levels: list[float] = []
        self._calibration_frames: deque[bytes] = deque(
            maxlen=self.config.frames_for_calibration
        )
        self._calibrated = False

    @property
    def calibrated(self) -> bool:
        return self._calibrated

    @property
    def state(self) -> VADState:
        return self._state

    @property
    def noise_floor_dbfs(self) -> float:
        return self._noise_floor_dbfs

    def process_frame(self, frame: bytes) -> tuple[VADEvent, ...]:
        """Process one PCM frame and return detected speech events."""

        self._validate_frame(frame)
        level_dbfs = self._calculate_level(frame)

        if not self._calibrated:
            self._calibration_levels.append(level_dbfs)
            self._calibration_frames.append(frame)

            if len(self._calibration_levels) < self.config.frames_for_calibration:
                return ()

            self._noise_floor_dbfs = statistics.median(
                self._calibration_levels
            )
            self._calibrated = True

            buffered_frames = tuple(self._calibration_frames)
            self._calibration_levels.clear()
            self._calibration_frames.clear()

            events = []

            for buffered_frame in buffered_frames:
                events.extend(
                    self._process_calibrated_frame(buffered_frame)
                )

            return tuple(events)

        return self._process_calibrated_frame(frame)

    def _process_calibrated_frame(
        self,
        frame: bytes,
    ) -> tuple[VADEvent, ...]:
        """Process a frame after noise calibration."""

        level_dbfs = self._calculate_level(frame)

        start_threshold = (
            self._noise_floor_dbfs
            + self.config.speech_threshold_margin_db
        )
        continuation_threshold = (
            self._noise_floor_dbfs
            + self.config.continuation_threshold_margin_db
        )

        if self._state is VADState.IDLE:
            return self._process_idle(
                frame, level_dbfs, start_threshold
            )

        if self._state is VADState.SPEECH_CANDIDATE:
            return self._process_candidate(
                frame, level_dbfs, start_threshold
            )

        if self._state in (
            VADState.SPEAKING,
            VADState.SILENCE_CANDIDATE,
        ):
            return self._process_speech(
                frame, level_dbfs, continuation_threshold
            )

        raise RuntimeError(f"Unknown VAD state: {self._state}")

    def _process_idle(
        self,
        frame: bytes,
        level_dbfs: float,
        threshold: float,
    ) -> tuple[VADEvent, ...]:

        self._pre_roll.append(frame)

        if level_dbfs >= threshold:
            self._state = VADState.SPEECH_CANDIDATE
            self._speech_candidate_frames = 1
            return ()

        self._adapt_noise_floor(level_dbfs)
        return ()

    def _process_candidate(
        self,
        frame: bytes,
        level_dbfs: float,
        threshold: float,
    ) -> tuple[VADEvent, ...]:

        self._pre_roll.append(frame)

        if level_dbfs >= threshold:
            self._speech_candidate_frames += 1
        else:
            self._speech_candidate_frames = 0
            self._state = VADState.IDLE
            self._adapt_noise_floor(level_dbfs)
            return ()

        required_frames = max(
            self.config.frames_for_speech_start,
            self.config.frames_for_min_speech,
        )

        if self._speech_candidate_frames < required_frames:
            return ()

        self._segment = list(self._pre_roll)
        self._silence_frames = 0
        self._speech_candidate_frames = 0
        self._state = VADState.SPEAKING

        return (
            VADEvent(event_type=VADEventType.SPEECH_STARTED),
        )

    def _process_speech(
        self,
        frame: bytes,
        level_dbfs: float,
        threshold: float,
    ) -> tuple[VADEvent, ...]:

        self._segment.append(frame)

        # Prevent unbounded audio segment growth.
        if len(self._segment) >= self.config.frames_for_max_segment:
            audio = AudioBuffer(data=b"".join(self._segment))
            self._reset_detection_state()

            return (
                VADEvent(
                    event_type=VADEventType.SPEECH_ENDED,
                    audio=audio,
                ),
            )

        if level_dbfs >= threshold:
            self._silence_frames = 0
            self._state = VADState.SPEAKING
            return ()

        self._silence_frames += 1
        self._state = VADState.SILENCE_CANDIDATE

        if self._silence_frames < self.config.frames_for_silence:
            return ()

        audio = AudioBuffer(data=b"".join(self._segment))

        self._reset_detection_state()

        return (
            VADEvent(
                event_type=VADEventType.SPEECH_ENDED,
                audio=audio,
            ),
        )

    def _calculate_level(self, frame: bytes) -> float:
        samples = struct.unpack(
            f"<{self._frame_samples}h",
            frame,
        )

        mean_square = math.fsum(
            sample * sample for sample in samples
        ) / self._frame_samples

        if mean_square <= 0:
            return -100.0

        rms = math.sqrt(mean_square)
        dbfs = 20.0 * math.log10(rms / 32768.0)

        return max(-100.0, dbfs)

    def _adapt_noise_floor(self, level_dbfs: float) -> None:
        rate = self.config.noise_adaptation_rate

        self._noise_floor_dbfs += rate * (
            level_dbfs - self._noise_floor_dbfs
        )

        self._noise_floor_dbfs = max(
            -100.0,
            min(-10.0, self._noise_floor_dbfs),
        )

    def _validate_frame(self, frame: bytes) -> None:
        if not isinstance(frame, bytes):
            raise ValueError("Frame must be bytes")

        if len(frame) != self._frame_bytes:
            raise ValueError(
                f"Invalid frame size: expected {self._frame_bytes} "
                f"bytes, got {len(frame)}"
            )

    def _reset_detection_state(self) -> None:
        self._state = VADState.IDLE
        self._segment.clear()
        self._pre_roll.clear()
        self._speech_candidate_frames = 0
        self._silence_frames = 0

    def _reset_calibration(self) -> None:
        """Clear calibration data and prepare for a new audio stream."""
        self._calibration_levels.clear()
        self._calibration_frames.clear()
        self._calibrated = False

    def reset(self) -> None:
        """Reset detector and restart noise calibration."""
        self._reset_detection_state()
        self._noise_floor_dbfs = self.config.noise_floor_initial_dbfs
        self._reset_calibration()

    def flush(self) -> tuple[VADEvent, ...]:
        """Finish the current stream and prepare for a new one."""
        events: tuple[VADEvent, ...] = ()

        if self._state in (
            VADState.SPEAKING,
            VADState.SILENCE_CANDIDATE,
        ):
            audio = AudioBuffer(data=b"".join(self._segment))
            events = (
                VADEvent(
                    event_type=VADEventType.SPEECH_ENDED,
                    audio=audio,
                ),
            )

        self._reset_detection_state()
        self._reset_calibration()

        return events
