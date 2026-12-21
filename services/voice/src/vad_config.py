import math
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class VADConfig:
    frame_duration_ms: int = 20
    pre_roll_ms: int = 200
    speech_start_ms: int = 60
    min_speech_ms: int = 100
    silence_duration_ms: int = 600
    calibration_ms: int = 500
    max_segment_ms: int = 30_000

    noise_floor_initial_dbfs: float = -60.0
    speech_threshold_margin_db: float = 10.0
    continuation_threshold_margin_db: float = 6.0
    noise_adaptation_rate: float = 0.05

    def __post_init__(self) -> None:
        integer_ranges = {
            "frame_duration_ms": (10, 100),
            "pre_roll_ms": (1, 2000),
            "speech_start_ms": (1, 1000),
            "min_speech_ms": (1, 5000),
            "silence_duration_ms": (1, 5000),
            "calibration_ms": (100, 5000),
            "max_segment_ms": (1000, 120000),
        }

        for field, (minimum, maximum) in integer_ranges.items():
            value = getattr(self, field)

            if isinstance(value, bool) or not isinstance(value, int):
                raise ValueError(f"{field} must be an integer")

            if not minimum <= value <= maximum:
                raise ValueError(
                    f"{field} must be between {minimum} and {maximum}"
                )

        float_ranges = {
            "noise_floor_initial_dbfs": (-100.0, -10.0),
            "speech_threshold_margin_db": (0.0, 40.0),
            "continuation_threshold_margin_db": (0.0, 40.0),
        }

        for field, (minimum, maximum) in float_ranges.items():
            value = getattr(self, field)

            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"{field} must be a finite number")

            if not math.isfinite(value):
                raise ValueError(f"{field} must be finite")

            if field == "noise_floor_initial_dbfs":
                if not minimum <= value <= maximum:
                    raise ValueError(
                        f"{field} must be between {minimum} and {maximum}"
                    )
            elif not minimum < value < maximum:
                raise ValueError(
                    f"{field} must be between {minimum} and {maximum}"
                )

        rate = self.noise_adaptation_rate

        if (
            isinstance(rate, bool)
            or not isinstance(rate, (int, float))
            or not math.isfinite(rate)
            or not 0.0 < rate <= 1.0
        ):
            raise ValueError(
                "noise_adaptation_rate must be greater than 0 "
                "and at most 1"
            )

        if (
            self.continuation_threshold_margin_db
            >= self.speech_threshold_margin_db
        ):
            raise ValueError(
                "continuation_threshold_margin_db must be lower "
                "than speech_threshold_margin_db"
            )

        if self.frames_for_max_segment <= self.frames_for_pre_roll:
            raise ValueError(
                "max_segment_ms must exceed pre_roll_ms "
                "by at least one frame"
            )

    def _frames_for(self, duration_ms: int) -> int:
        return math.ceil(duration_ms / self.frame_duration_ms)

    @property
    def frames_for_pre_roll(self) -> int:
        return self._frames_for(self.pre_roll_ms)

    @property
    def frames_for_speech_start(self) -> int:
        return self._frames_for(self.speech_start_ms)

    @property
    def frames_for_min_speech(self) -> int:
        return self._frames_for(self.min_speech_ms)

    @property
    def frames_for_silence(self) -> int:
        return self._frames_for(self.silence_duration_ms)

    @property
    def frames_for_calibration(self) -> int:
        return self._frames_for(self.calibration_ms)

    @property
    def frames_for_max_segment(self) -> int:
        return self._frames_for(self.max_segment_ms)
