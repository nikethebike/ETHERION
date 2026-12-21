import unittest

from services.voice.src.vad_config import VADConfig


class VADConfigTests(unittest.TestCase):

    def test_default_values(self):
        config = VADConfig()

        self.assertEqual(config.frame_duration_ms, 20)
        self.assertEqual(config.pre_roll_ms, 200)
        self.assertEqual(config.speech_start_ms, 60)
        self.assertEqual(config.min_speech_ms, 100)
        self.assertEqual(config.silence_duration_ms, 600)
        self.assertEqual(config.calibration_ms, 500)
        self.assertEqual(config.max_segment_ms, 30_000)

    def test_frame_counts(self):
        config = VADConfig()

        self.assertEqual(config.frames_for_pre_roll, 10)
        self.assertEqual(config.frames_for_speech_start, 3)
        self.assertEqual(config.frames_for_min_speech, 5)
        self.assertEqual(config.frames_for_silence, 30)
        self.assertEqual(config.frames_for_calibration, 25)
        self.assertEqual(config.frames_for_max_segment, 1500)

    def test_frame_counts_round_up(self):
        config = VADConfig(
            frame_duration_ms=30,
            pre_roll_ms=100,
            speech_start_ms=61,
        )

        self.assertEqual(config.frames_for_pre_roll, 4)
        self.assertEqual(config.frames_for_speech_start, 3)

    def test_invalid_integer_fields(self):
        fields = (
            "frame_duration_ms",
            "pre_roll_ms",
            "speech_start_ms",
            "min_speech_ms",
            "silence_duration_ms",
            "calibration_ms",
            "max_segment_ms",
        )

        for field in fields:
            with self.subTest(field=field):
                with self.assertRaises(ValueError):
                    VADConfig(**{field: 0})

                with self.assertRaises(ValueError):
                    VADConfig(**{field: True})

    def test_invalid_float_values(self):
        fields = (
            "noise_floor_initial_dbfs",
            "speech_threshold_margin_db",
            "continuation_threshold_margin_db",
            "noise_adaptation_rate",
        )

        for field in fields:
            for value in (float("nan"), float("inf"), float("-inf"), True):
                with self.subTest(field=field, value=value):
                    with self.assertRaises(ValueError):
                        VADConfig(**{field: value})

    def test_noise_floor_bounds(self):
        for value in (-100.1, -9.9):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    VADConfig(noise_floor_initial_dbfs=value)

        VADConfig(noise_floor_initial_dbfs=-100.0)
        VADConfig(noise_floor_initial_dbfs=-10.0)

    def test_continuation_margin_must_be_lower(self):
        with self.assertRaises(ValueError):
            VADConfig(
                speech_threshold_margin_db=10.0,
                continuation_threshold_margin_db=10.0,
            )

    def test_config_is_immutable(self):
        config = VADConfig()

        with self.assertRaises(AttributeError):
            config.frame_duration_ms = 40

    def test_max_segment_must_exceed_pre_roll(self):
        with self.assertRaises(ValueError):
            VADConfig(
                pre_roll_ms=2000,
                max_segment_ms=1000,
            )

        VADConfig(
            pre_roll_ms=200,
            max_segment_ms=1000,
        )


if __name__ == "__main__":
    unittest.main()
