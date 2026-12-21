
import unittest

from services.voice.src.session import (
    VoiceSession,
    VoiceSessionState,
)


def advance_to(session: VoiceSession, target: VoiceSessionState) -> None:
    paths = {
        VoiceSessionState.CAPTURING: [
            VoiceSessionState.CAPTURING,
        ],
        VoiceSessionState.PROCESSING: [
            VoiceSessionState.CAPTURING,
            VoiceSessionState.PROCESSING,
        ],
        VoiceSessionState.TRANSCRIBING: [
            VoiceSessionState.CAPTURING,
            VoiceSessionState.PROCESSING,
            VoiceSessionState.TRANSCRIBING,
        ],
        VoiceSessionState.WAITING_FOR_CORE: [
            VoiceSessionState.CAPTURING,
            VoiceSessionState.PROCESSING,
            VoiceSessionState.TRANSCRIBING,
            VoiceSessionState.WAITING_FOR_CORE,
        ],
        VoiceSessionState.SYNTHESIZING: [
            VoiceSessionState.CAPTURING,
            VoiceSessionState.PROCESSING,
            VoiceSessionState.TRANSCRIBING,
            VoiceSessionState.WAITING_FOR_CORE,
            VoiceSessionState.SYNTHESIZING,
        ],
        VoiceSessionState.PLAYING: [
            VoiceSessionState.CAPTURING,
            VoiceSessionState.PROCESSING,
            VoiceSessionState.TRANSCRIBING,
            VoiceSessionState.WAITING_FOR_CORE,
            VoiceSessionState.SYNTHESIZING,
            VoiceSessionState.PLAYING,
        ],
    }

    for state in paths.get(target, []):
        session.transition_to(state)


class TestVoiceSession(unittest.TestCase):

    def test_initial_state(self):
        session = VoiceSession()

        self.assertEqual(session.state, VoiceSessionState.IDLE)
        self.assertFalse(session.is_terminal)
        self.assertIsNone(session.error)
        self.assertEqual(session.history, (VoiceSessionState.IDLE,))

    def test_complete_lifecycle(self):
        session = VoiceSession()

        expected_states = [
            VoiceSessionState.CAPTURING,
            VoiceSessionState.PROCESSING,
            VoiceSessionState.TRANSCRIBING,
            VoiceSessionState.WAITING_FOR_CORE,
            VoiceSessionState.SYNTHESIZING,
            VoiceSessionState.PLAYING,
            VoiceSessionState.COMPLETED,
        ]

        for state in expected_states:
            session.transition_to(state)

        self.assertEqual(session.state, VoiceSessionState.COMPLETED)
        self.assertTrue(session.is_terminal)
        self.assertEqual(
            session.history,
            (VoiceSessionState.IDLE, *expected_states),
        )

    def test_rejects_invalid_transition(self):
        session = VoiceSession()

        with self.assertRaises(ValueError):
            session.transition_to(VoiceSessionState.PROCESSING)

        self.assertEqual(session.state, VoiceSessionState.IDLE)
        self.assertEqual(len(session.history), 1)

    def test_rejects_non_enum_state(self):
        session = VoiceSession()

        with self.assertRaises(ValueError):
            session.transition_to("capturing")

    def test_rejects_direct_failed_transition(self):
        session = VoiceSession()

        with self.assertRaises(ValueError):
            session.transition_to(VoiceSessionState.FAILED)

        self.assertEqual(session.state, VoiceSessionState.IDLE)
        self.assertIsNone(session.error)

    def test_cancel_session(self):
        session = VoiceSession()
        session.transition_to(VoiceSessionState.CAPTURING)
        session.cancel()

        self.assertEqual(session.state, VoiceSessionState.CANCELLED)
        self.assertTrue(session.is_terminal)
        self.assertEqual(session.history[-1], VoiceSessionState.CANCELLED)

    def test_cancel_from_any_non_terminal_state(self):
        states = [
            VoiceSessionState.IDLE,
            VoiceSessionState.CAPTURING,
            VoiceSessionState.PROCESSING,
            VoiceSessionState.TRANSCRIBING,
            VoiceSessionState.WAITING_FOR_CORE,
            VoiceSessionState.SYNTHESIZING,
            VoiceSessionState.PLAYING,
        ]

        for state in states:
            with self.subTest(state=state):
                session = VoiceSession()
                advance_to(session, state)
                session.cancel()

                self.assertEqual(session.state, VoiceSessionState.CANCELLED)
                self.assertTrue(session.is_terminal)
                self.assertEqual(session.history[-1], VoiceSessionState.CANCELLED)

    def test_fail_session(self):
        session = VoiceSession()
        session.fail("Microphone unavailable")

        self.assertEqual(session.state, VoiceSessionState.FAILED)
        self.assertEqual(session.error, "Microphone unavailable")
        self.assertTrue(session.is_terminal)

    def test_failure_reason_is_trimmed(self):
        session = VoiceSession()
        session.fail("  ASR failure  ")

        self.assertEqual(session.error, "ASR failure")

    def test_rejects_empty_failure_reason(self):
        session = VoiceSession()

        for reason in ("", " ", "\n\t"):
            with self.subTest(reason=reason):
                with self.assertRaises(ValueError):
                    session.fail(reason)

        self.assertEqual(session.state, VoiceSessionState.IDLE)

    def test_rejects_non_string_failure_reason(self):
        session = VoiceSession()

        with self.assertRaises(ValueError):
            session.fail(None)

    def test_cannot_cancel_terminal_session(self):
        completed = VoiceSession()
        advance_to(completed, VoiceSessionState.PLAYING)
        completed.transition_to(VoiceSessionState.COMPLETED)

        cancelled = VoiceSession()
        cancelled.cancel()

        failed = VoiceSession()
        failed.fail("Test failure")

        for session in (completed, cancelled, failed):
            with self.subTest(state=session.state):
                with self.assertRaises(ValueError):
                    session.cancel()

    def test_cannot_fail_terminal_session(self):
        completed = VoiceSession()
        advance_to(completed, VoiceSessionState.PLAYING)
        completed.transition_to(VoiceSessionState.COMPLETED)

        cancelled = VoiceSession()
        cancelled.cancel()

        failed = VoiceSession()
        failed.fail("Initial failure")

        for session in (completed, cancelled, failed):
            with self.subTest(state=session.state):
                with self.assertRaises(ValueError):
                    session.fail("Another error")

    def test_terminal_state_rejects_transitions(self):
        sessions = []

        completed = VoiceSession()
        advance_to(completed, VoiceSessionState.PLAYING)
        completed.transition_to(VoiceSessionState.COMPLETED)
        sessions.append(completed)

        cancelled = VoiceSession()
        cancelled.cancel()
        sessions.append(cancelled)

        failed = VoiceSession()
        failed.fail("Test failure")
        sessions.append(failed)

        for session in sessions:
            with self.subTest(state=session.state):
                with self.assertRaises(ValueError):
                    session.transition_to(VoiceSessionState.IDLE)

    def test_sessions_have_independent_histories(self):
        first = VoiceSession()
        second = VoiceSession()

        first.transition_to(VoiceSessionState.CAPTURING)

        self.assertEqual(len(first.history), 2)
        self.assertEqual(len(second.history), 1)

    def test_history_is_immutable(self):
        session = VoiceSession()
        history = session.history

        with self.assertRaises(AttributeError):
            history.append(VoiceSessionState.CAPTURING)

        self.assertEqual(session.history, (VoiceSessionState.IDLE,))


if __name__ == "__main__":
    unittest.main()
