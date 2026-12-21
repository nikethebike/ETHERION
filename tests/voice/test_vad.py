
import math
import struct
import unittest

from services.voice.src.vad import EnergyVAD
from services.voice.src.vad_config import VADConfig
from services.voice.src.vad_types import VADState, VADEventType


SAMPLE_RATE = 16_000
FRAME_DURATION_MS = 20
SAMPLES_PER_FRAME = SAMPLE_RATE * FRAME_DURATION_MS // 1000


def make_frame(amplitude: int = 0, frequency: float = 220.0) -> bytes:
    """Generate a 20 ms signed 16-bit PCM frame."""

    samples = []

    for index in range(SAMPLES_PER_FRAME):
        sample = int(
            amplitude
            * math.sin(
                2.0 * math.pi * frequency * index / SAMPLE_RATE
            )
        )
        samples.append(sample)

    return struct.pack(f"<{SAMPLES_PER_FRAME}h", *samples)


class EnergyVADTests(unittest.TestCase):

    def setUp(self) -> None:
        self.vad = EnergyVAD()

        self.silence = make_frame(0)
        self.speech = make_frame(8_000)

        # Calibrate the detector before running speech tests.
        for _ in range(self.vad.config.frames_for_calibration):
            self.vad.process_frame(self.silence)

    def test_silence_does_not_trigger_events(self) -> None:
        for _ in range(100):
            events = self.vad.process_frame(self.silence)
            self.assertEqual(events, ())

        self.assertEqual(self.vad.state, VADState.IDLE)

    def test_single_noise_frame_does_not_trigger_speech(self) -> None:
        events = self.vad.process_frame(make_frame(12_000))

        self.assertEqual(events, ())
        self.assertEqual(self.vad.state, VADState.SPEECH_CANDIDATE)

        self.vad.process_frame(self.silence)

        self.assertEqual(self.vad.state, VADState.IDLE)

    def test_pre_roll_is_preserved_in_speech_segment(self) -> None:
        for _ in range(5):
            self.vad.process_frame(self.silence)

        start_events = ()
        for _ in range(5):
            start_events += self.vad.process_frame(self.speech)

        self.assertEqual(len(start_events), 1)
        self.assertEqual(
            start_events[0].event_type,
            VADEventType.SPEECH_STARTED,
        )

        end_events = ()
        for _ in range(self.vad.config.frames_for_silence):
            end_events += self.vad.process_frame(self.silence)

        self.assertEqual(len(end_events), 1)
        audio = end_events[0].audio

        self.assertIsNotNone(audio)
        expected_frames = (
            self.vad.config.frames_for_pre_roll
            + self.vad.config.frames_for_silence
        )
        self.assertEqual(
            audio.duration_seconds,
            expected_frames * self.vad.config.frame_duration_ms / 1000,
        )

    def test_sustained_speech_triggers_start_event(self) -> None:
        events = ()

        for _ in range(5):
            events += self.vad.process_frame(self.speech)

        self.assertEqual(len(events), 1)
        self.assertEqual(
            events[0].event_type,
            VADEventType.SPEECH_STARTED,
        )
        self.assertIsNone(events[0].audio)
        self.assertEqual(self.vad.state, VADState.SPEAKING)

    def test_brief_silence_does_not_end_speech(self) -> None:
        for _ in range(5):
            self.vad.process_frame(self.speech)

        self.assertEqual(self.vad.state, VADState.SPEAKING)

        pause_frames = self.vad.config.frames_for_silence - 2
        pause_events = ()

        for _ in range(pause_frames):
            pause_events += self.vad.process_frame(self.silence)

        self.assertEqual(pause_events, ())
        self.assertEqual(self.vad.state, VADState.SILENCE_CANDIDATE)

        resumed_events = self.vad.process_frame(self.speech)

        self.assertEqual(resumed_events, ())
        self.assertEqual(self.vad.state, VADState.SPEAKING)

        self.assertEqual(self.vad._silence_frames, 0)
    def test_silence_ends_speech_and_returns_audio(self) -> None:
        start_events = ()

        for _ in range(5):
            start_events += self.vad.process_frame(self.speech)

        self.assertEqual(len(start_events), 1)

        end_events = ()

        for _ in range(self.vad.config.frames_for_silence):
            end_events += self.vad.process_frame(self.silence)

        self.assertEqual(len(end_events), 1)
        self.assertEqual(
            end_events[0].event_type,
            VADEventType.SPEECH_ENDED,
        )

        audio = end_events[0].audio

        self.assertIsNotNone(audio)
        self.assertGreater(audio.duration_seconds, 0.0)
        self.assertEqual(audio.sample_rate_hz, SAMPLE_RATE)
        self.assertEqual(audio.channels, 1)
        self.assertEqual(audio.sample_width_bytes, 2)

        self.assertEqual(self.vad.state, VADState.IDLE)

    def test_detector_can_start_new_segment_after_speech_ends(self) -> None:
        for _ in range(5):
            self.vad.process_frame(self.speech)

        end_events = ()
        for _ in range(self.vad.config.frames_for_silence):
            end_events += self.vad.process_frame(self.silence)

        self.assertEqual(len(end_events), 1)
        self.assertEqual(self.vad.state, VADState.IDLE)

        start_events = ()
        for _ in range(5):
            start_events += self.vad.process_frame(self.speech)

        self.assertEqual(len(start_events), 1)
        self.assertEqual(
            start_events[0].event_type,
            VADEventType.SPEECH_STARTED,
        )
        self.assertEqual(self.vad.state, VADState.SPEAKING)

    def test_flush_finishes_active_speech(self) -> None:
        for _ in range(5):
            self.vad.process_frame(self.speech)

        events = self.vad.flush()

        self.assertEqual(len(events), 1)
        self.assertEqual(
            events[0].event_type,
            VADEventType.SPEECH_ENDED,
        )
        self.assertIsNotNone(events[0].audio)
        self.assertEqual(self.vad.state, VADState.IDLE)

    def test_flush_during_silence_candidate_finishes_segment(self) -> None:
        for _ in range(5):
            self.vad.process_frame(self.speech)

        for _ in range(3):
            events = self.vad.process_frame(self.silence)
            self.assertEqual(events, ())

        self.assertEqual(self.vad.state, VADState.SILENCE_CANDIDATE)

        events = self.vad.flush()

        self.assertEqual(len(events), 1)
        self.assertEqual(
            events[0].event_type,
            VADEventType.SPEECH_ENDED,
        )
        self.assertIsNotNone(events[0].audio)
        self.assertEqual(self.vad.state, VADState.IDLE)
    def test_flush_during_speech_candidate_does_not_emit_events(self) -> None:
        for _ in range(2):
            self.vad.process_frame(self.speech)

        self.assertEqual(self.vad.state, VADState.SPEECH_CANDIDATE)

        events = self.vad.flush()

        self.assertEqual(events, ())
        self.assertEqual(self.vad.state, VADState.IDLE)

    def test_invalid_frame_size_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            self.vad.process_frame(b"\x00\x00")

    def test_non_bytes_frame_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            self.vad.process_frame(bytearray(640))

    def test_reset_during_active_speech_clears_segment(self) -> None:
        for _ in range(5):
            self.vad.process_frame(self.speech)

        self.assertEqual(self.vad.state, VADState.SPEAKING)

        self.vad.reset()

        self.assertEqual(self.vad.state, VADState.IDLE)
        self.assertEqual(self.vad.flush(), ())

    def test_reset_clears_detector_state(self) -> None:
        for _ in range(5):
            self.vad.process_frame(self.speech)

        self.vad.reset()

        self.assertEqual(self.vad.state, VADState.IDLE)
        self.assertEqual(
            self.vad.noise_floor_dbfs,
            self.vad.config.noise_floor_initial_dbfs,
        )

    def test_steady_background_noise_does_not_trigger_speech(self) -> None:
        vad = EnergyVAD()
        background_noise = make_frame(300)

        events = ()

        for _ in range(100):
            events += vad.process_frame(background_noise)

        self.assertEqual(events, ())
        self.assertEqual(vad.state, VADState.IDLE)

    def test_speech_during_initial_calibration_is_preserved(self):
        vad = EnergyVAD()

        silence = make_frame(amplitude=0)
        speech = make_frame(amplitude=8_000)
        events = []

        quiet_frames = vad.config.frames_for_calibration - 5

        for _ in range(quiet_frames):
            events.extend(vad.process_frame(silence))

        for _ in range(5):
            events.extend(vad.process_frame(speech))

        self.assertTrue(
            any(
                event.event_type is VADEventType.SPEECH_STARTED
                for event in events
            )
        )

    def test_max_segment_duration_is_enforced(self) -> None:
        config = VADConfig(max_segment_ms=1000)
        vad = EnergyVAD(config)

        silence = make_frame(0)
        speech = make_frame(8_000)

        for _ in range(config.frames_for_calibration):
            vad.process_frame(silence)

        events = ()

        # Start speech detection.
        for _ in range(
            max(
                config.frames_for_speech_start,
                config.frames_for_min_speech,
            )
        ):
            events += vad.process_frame(speech)

        self.assertEqual(len(events), 1)
        self.assertEqual(
            events[0].event_type,
            VADEventType.SPEECH_STARTED,
        )

        # Fill the segment until its maximum duration.
        end_events = ()

        remaining_frames = (
            config.frames_for_max_segment
            - len(vad._segment)
        )

        for _ in range(remaining_frames):
            end_events += vad.process_frame(speech)

        self.assertEqual(len(end_events), 1)
        self.assertEqual(
            end_events[0].event_type,
            VADEventType.SPEECH_ENDED,
        )
        self.assertIsNotNone(end_events[0].audio)
        self.assertLessEqual(
            end_events[0].audio.duration_seconds,
            config.max_segment_ms / 1000,
        )
        self.assertEqual(vad.state, VADState.IDLE)

    def test_continuous_speech_starts_new_segment_after_max_duration(self) -> None:
        config = VADConfig(max_segment_ms=1000)
        vad = EnergyVAD(config)

        silence = make_frame(0)
        speech = make_frame(8_000)

        for _ in range(config.frames_for_calibration):
            vad.process_frame(silence)

        confirmation_frames = max(
            config.frames_for_speech_start,
            config.frames_for_min_speech,
        )

        start_events = ()

        for _ in range(confirmation_frames):
            start_events += vad.process_frame(speech)

        self.assertTrue(
            any(
                event.event_type is VADEventType.SPEECH_STARTED
                for event in start_events
            )
        )

        end_events = ()

        remaining_frames = (
            config.frames_for_max_segment - len(vad._segment)
        )

        for _ in range(remaining_frames):
            end_events += vad.process_frame(speech)

        self.assertEqual(len(end_events), 1)
        self.assertEqual(
            end_events[0].event_type,
            VADEventType.SPEECH_ENDED,
        )
        self.assertEqual(vad.state, VADState.IDLE)

        next_start_events = ()

        for _ in range(confirmation_frames):
            next_start_events += vad.process_frame(speech)

        self.assertTrue(
            any(
                event.event_type is VADEventType.SPEECH_STARTED
                for event in next_start_events
            )
        )
        self.assertEqual(vad.state, VADState.SPEAKING)

        second_segment = vad.flush()

        self.assertEqual(len(second_segment), 1)
        self.assertEqual(
            second_segment[0].event_type,
            VADEventType.SPEECH_ENDED,
        )
        self.assertIsNotNone(second_segment[0].audio)
        self.assertLess(
            second_segment[0].audio.duration_seconds,
            config.max_segment_ms / 1000,
        )
    def test_loud_background_noise_during_initial_calibration(self):
        vad = EnergyVAD()

        silence = make_frame(amplitude=0)
        noise = make_frame(amplitude=5_000)
        events = []

        for _ in range(vad.config.frames_for_calibration - 1):
            events.extend(vad.process_frame(silence))

        events.extend(vad.process_frame(noise))

        self.assertFalse(
            any(
                event.event_type is VADEventType.SPEECH_STARTED
                for event in events
            )
        )

    def test_sustained_speech_during_calibration_can_become_noise_floor(self):
        vad = EnergyVAD()

        speech = make_frame(amplitude=8_000)
        silence = make_frame(amplitude=0)
        events = []

        speech_frames = int(vad.config.frames_for_calibration * 0.8)

        for _ in range(speech_frames):
            events.extend(vad.process_frame(speech))

        for _ in range(vad.config.frames_for_calibration - speech_frames):
            events.extend(vad.process_frame(silence))

        self.assertTrue(vad._calibrated)
        self.assertGreater(
            vad.noise_floor_dbfs,
            vad.config.noise_floor_initial_dbfs,
        )
        self.assertFalse(
            any(
                event.event_type is VADEventType.SPEECH_STARTED
                for event in events
            )
        )

        speech_events = ()

        for _ in range(
            max(
                vad.config.frames_for_speech_start,
                vad.config.frames_for_min_speech,
            )
        ):
            speech_events += vad.process_frame(speech)

        self.assertTrue(
            any(
                event.event_type is VADEventType.SPEECH_STARTED
                for event in speech_events
            )
        )
    def test_flush_clears_incomplete_calibration(self):
        vad = EnergyVAD()

        for _ in range(10):
            vad.process_frame(make_frame(0))

        self.assertFalse(vad._calibrated)
        self.assertEqual(len(vad._calibration_frames), 10)

        events = vad.flush()

        self.assertEqual(events, ())
        self.assertFalse(vad._calibrated)
        self.assertEqual(len(vad._calibration_frames), 0)
        self.assertEqual(len(vad._calibration_levels), 0)

    def test_flush_restarts_calibration_for_new_stream(self):
        vad = EnergyVAD()

        for _ in range(10):
            vad.process_frame(make_frame(0))

        vad.flush()

        for _ in range(vad.config.frames_for_calibration - 1):
            vad.process_frame(make_frame(0))

        self.assertFalse(vad._calibrated)

        vad.process_frame(make_frame(0))

        self.assertTrue(vad._calibrated)

    def test_gradually_increasing_background_noise_is_adapted(self) -> None:
        vad = EnergyVAD(
            VADConfig(
                calibration_ms=100,
                noise_adaptation_rate=0.2,
            )
        )

        for _ in range(vad.config.frames_for_calibration):
            vad.process_frame(make_frame(amplitude=300))

        initial_noise_floor = vad.noise_floor_dbfs

        for amplitude in (400, 500, 600, 700, 800, 900, 1000):
            events = ()

            for _ in range(10):
                events += vad.process_frame(
                    make_frame(amplitude=amplitude)
                )

            self.assertEqual(events, ())
            self.assertEqual(vad.state, VADState.IDLE)

        self.assertGreater(
            vad.noise_floor_dbfs,
            initial_noise_floor,
        )


if __name__ == "__main__":
    unittest.main()
