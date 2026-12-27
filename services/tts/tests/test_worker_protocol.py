import unittest

from worker_protocol import (
    PROTOCOL_VERSION,
    WorkerProtocolError,
    encode_message,
    make_response,
    parse_message,
)


class WorkerProtocolTests(unittest.TestCase):

    def test_status_command(self):
        message = parse_message('{"command":"status"}')
        self.assertEqual(message["command"], "status")

    def test_stream_requires_speech_and_profile(self):
        parse_message('{"command":"stream","text":"Hello","profile_id":"voice"}')
        for message in ('{"command":"stream","text":"Hello"}',
                        '{"command":"stream","profile_id":"voice"}'):
            with self.assertRaises(WorkerProtocolError):
                parse_message(message)

    def test_prepare_requires_a_profile_without_text(self):
        message = parse_message('{"command":"prepare","profile_id":"voice"}')
        self.assertEqual(message["profile_id"], "voice")
        with self.assertRaises(WorkerProtocolError):
            parse_message('{"command":"prepare"}')

    def test_shutdown_command(self):
        message = parse_message('{"command":"shutdown"}')
        self.assertEqual(message["command"], "shutdown")

    def test_synthesize_command(self):
        message = parse_message(
            '{"command":"synthesize","text":"Привет","profile_id":"etherion_male_02"}'
        )
        self.assertEqual(message["text"], "Привет")
        self.assertEqual(message["profile_id"], "etherion_male_02")

    def test_empty_message_is_rejected(self):
        with self.assertRaises(WorkerProtocolError):
            parse_message("")

    def test_invalid_json_is_rejected(self):
        with self.assertRaises(WorkerProtocolError):
            parse_message("{invalid")

    def test_non_object_json_is_rejected(self):
        with self.assertRaises(WorkerProtocolError):
            parse_message('["status"]')

    def test_unknown_command_is_rejected(self):
        with self.assertRaises(WorkerProtocolError):
            parse_message('{"command":"restart"}')

    def test_empty_synthesis_text_is_rejected(self):
        with self.assertRaises(WorkerProtocolError):
            parse_message(
                '{"command":"synthesize","text":" ","profile_id":"etherion_male_02"}'
            )

    def test_missing_profile_is_rejected(self):
        with self.assertRaises(WorkerProtocolError):
            parse_message(
                '{"command":"synthesize","text":"Привет"}'
            )

    def test_long_synthesis_text_is_rejected(self):
        with self.assertRaises(WorkerProtocolError):
            parse_message(
                '{"command":"synthesize","text":"' + ('А' * 5001)
                + '","profile_id":"etherion_male_02"}'
            )

    def test_success_response(self):
        response = make_response(
            "req-1",
            success=True,
            data={"loaded": True},
        )
        self.assertEqual(response["protocol_version"], PROTOCOL_VERSION)
        self.assertEqual(response["request_id"], "req-1")
        self.assertTrue(response["success"])
        self.assertEqual(response["data"]["loaded"], True)

    def test_error_response(self):
        response = make_response(
            "req-2",
            success=False,
            error="Generation failed.",
        )
        self.assertFalse(response["success"])
        self.assertEqual(response["error"], "Generation failed.")

    def test_message_encoding(self):
        encoded = encode_message({"text": "Привет"})
        self.assertIn("Привет", encoded)
        self.assertEqual(parse_message('{"command":"status"}')["command"], "status")


if __name__ == "__main__":
    unittest.main(verbosity=2)
