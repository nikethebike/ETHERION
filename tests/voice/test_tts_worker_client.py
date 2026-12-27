from __future__ import annotations

import asyncio
import json
import os
import sys
from unittest.mock import patch
import tempfile
import unittest
from pathlib import Path

from services.voice.src.tts_worker_client import (
    QwenTTSWorkerClient,
    TTSWorkerConfig,
    TTSWorkerError,
    TTSWorkerProtocolError,
    TTSWorkerStartError,
)


class BundledWorkerTests(unittest.TestCase):
    @patch.dict(os.environ, {}, clear=True)
    def test_default_worker_is_inside_repository(self):
        config = TTSWorkerConfig.from_environment()
        service = Path(__file__).resolve().parents[2] / "services" / "tts"
        self.assertEqual(config.worker_script, service / "worker.py")
        self.assertTrue(config.worker_script.is_file())
        self.assertTrue(config.python_executable.is_relative_to(service / ".venv"))

    @patch.dict(os.environ, {"ETHERION_TTS_WORKER": "custom.py", "ETHERION_TTS_PYTHON": "python"})
    def test_environment_overrides_bundled_paths(self):
        config = TTSWorkerConfig.from_environment()
        self.assertEqual(config.worker_script, Path.cwd() / "custom.py")
        self.assertEqual(config.python_executable, Path.cwd() / "python")


FAKE_WORKER_TEMPLATE = r'''
import json
import os
import sys

sys.stdin.reconfigure(encoding="utf-8")
sys.stdout.reconfigure(encoding="utf-8")

MODE = __MODE__
AUDIO_PATH = __AUDIO_PATH__
LOG_PATH = __LOG_PATH__
START_PATH = __START_PATH__

with open(START_PATH, "a", encoding="utf-8") as startup_log:
    startup_log.write("started\n")

request_count = 0

for line in sys.stdin:
    try:
        request = json.loads(line)
    except Exception:
        break

    request_count += 1
    command = request.get("command")
    request_id = request.get("request_id")

    if MODE == "exit":
        break

    if MODE == "malformed":
        print("this is not json", flush=True)
        break

    if MODE == "wrong_version":
        response = {
            "protocol_version": 999,
            "request_id": request_id,
            "success": True,
            "data": {},
        }
        print(json.dumps(response), flush=True)
        continue

    if MODE == "wrong_request_id":
        response = {
            "protocol_version": 1,
            "request_id": "wrong-id",
            "success": True,
            "data": {},
        }
        print(json.dumps(response), flush=True)
        continue

    if MODE == "error":
        response = {
            "protocol_version": 1,
            "request_id": request_id,
            "success": False,
            "error": "Fake worker error",
        }
        print(json.dumps(response), flush=True)
        continue

    if command == "status":
        data = {
            "worker_ready": True,
            "model_loaded": False,
            "pid": os.getpid(),
            "request_count": request_count,
        }

        response = {
            "protocol_version": 1,
            "request_id": request_id,
            "success": True,
            "data": data,
        }
        print(json.dumps(response), flush=True)

        if MODE == "exit_after_status":
            break

    elif command == "stream":
        packets = [{"pcm": "AQI="}, {"pcm": "AwQ="}, {"done": True}]
        if MODE == "invalid_chunk":
            packets = [{"pcm": "invalid!"}]
        for data in packets:
            print(json.dumps({"protocol_version": 1, "request_id": request_id,
                              "success": True, "data": data}), flush=True)

    elif command == "synthesize":
        with open(LOG_PATH, "a", encoding="utf-8") as log:
            log.write(json.dumps({
                "text": request.get("text"),
                "profile_id": request.get("profile_id"),
            }) + "\n")

        if MODE == "slow_synthesis":
            import time
            time.sleep(20)

        response = {
            "protocol_version": 1,
            "request_id": request_id,
            "success": True,
            "data": {
                "profile_id": request.get("profile_id"),
                "audio_path": AUDIO_PATH,
            },
        }
        print(json.dumps(response), flush=True)

    elif command == "shutdown":
        response = {
            "protocol_version": 1,
            "request_id": request_id,
            "success": True,
            "data": {"shutdown": True},
        }
        print(json.dumps(response), flush=True)
        break

    else:
        response = {
            "protocol_version": 1,
            "request_id": request_id,
            "success": False,
            "error": "Unknown command",
        }
        print(json.dumps(response), flush=True)
'''


class TTSWorkerClientTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)

        self.worker_script = self.root / "fake_worker.py"
        self.audio_path = self.root / "fake_audio.wav"
        self.log_path = self.root / "requests.jsonl"
        self.start_path = self.root / "starts.log"

        self.audio_path.write_bytes(b"fake audio")
        self.log_path.write_text("", encoding="utf-8")

        self.client: QwenTTSWorkerClient | None = None

    async def asyncTearDown(self) -> None:
        if self.client is not None:
            await self.client.close()

        self.temp_dir.cleanup()

    def create_client(self, mode: str = "normal") -> QwenTTSWorkerClient:
        script = (
            FAKE_WORKER_TEMPLATE
            .replace("__MODE__", repr(mode))
            .replace("__AUDIO_PATH__", repr(str(self.audio_path.resolve())))
            .replace("__LOG_PATH__", repr(str(self.log_path.resolve())))
            .replace("__START_PATH__", repr(str(self.start_path.resolve())))
        )

        self.worker_script.write_text(script, encoding="utf-8")

        config = TTSWorkerConfig(
            python_executable=Path(sys.executable),
            worker_script=self.worker_script,
            startup_timeout_seconds=5.0,
            request_timeout_seconds=5.0,
            shutdown_timeout_seconds=2.0,
        )

        self.client = QwenTTSWorkerClient(config)
        return self.client

    async def test_stream_packets_then_status(self):
        client = self.create_client()
        chunks = []

        async def emit(chunk):
            chunks.append(chunk)

        await client.stream("test", "voice", emit)
        self.assertEqual(chunks, [bytes([1, 2]), bytes([3, 4])])
        self.assertEqual((await client.status())["request_count"], 2)

    async def test_stream_callback_failure_discards_unread_packets(self):
        client = self.create_client()

        async def emit(chunk):
            raise RuntimeError("device unavailable")

        with self.assertRaisesRegex(RuntimeError, "device unavailable"):
            await client.stream("test", "voice", emit)
        self.assertFalse(client.is_running)
        self.assertEqual((await client.status())["request_count"], 1)

    async def test_invalid_packet_terminates_stream(self):
        client = self.create_client("invalid_chunk")
        with self.assertRaises(TTSWorkerProtocolError):
            await client.stream("test", "voice", asyncio.sleep)
        self.assertFalse(client.is_running)

    async def test_cancelled_request_does_not_poison_next_turn(self):
        client = self.create_client("slow_synthesis")
        original = await client.status()
        pending = asyncio.create_task(client.synthesize("Test", "test"))
        async with asyncio.timeout(3):
            while not self.log_path.stat().st_size:
                await asyncio.sleep(0.01)
        pending.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await pending
        self.assertFalse(client.is_running)
        self.assertNotEqual(original["pid"], (await client.status())["pid"])

    async def test_status_returns_worker_data(self) -> None:
        client = self.create_client()

        result = await client.status()

        self.assertTrue(result["worker_ready"])
        self.assertFalse(result["model_loaded"])
        self.assertIsInstance(result["pid"], int)

    async def test_synthesize_returns_absolute_audio_path(self) -> None:
        client = self.create_client()

        result = await client.synthesize(
            "Привет, ETHERION.",
            "etherion_male_02",
        )

        self.assertEqual(result, self.audio_path.resolve())
        self.assertTrue(result.is_absolute())

        logged = json.loads(
            self.log_path.read_text(encoding="utf-8").strip()
        )
        self.assertEqual(logged["text"], "Привет, ETHERION.")
        self.assertEqual(logged["profile_id"], "etherion_male_02")

    async def test_worker_is_reused_for_multiple_requests(self) -> None:
        client = self.create_client()

        first = await client.status()
        second = await client.status()

        self.assertEqual(first["pid"], second["pid"])
        self.assertEqual(first["request_count"], 1)
        self.assertEqual(second["request_count"], 2)
        self.assertTrue(client.is_running)

    async def test_worker_error_raises_tts_worker_error(self) -> None:
        client = self.create_client("error")

        with self.assertRaisesRegex(TTSWorkerError, "Fake worker error"):
            await client.status()

    async def test_malformed_json_raises_protocol_error(self) -> None:
        client = self.create_client("malformed")

        with self.assertRaisesRegex(TTSWorkerProtocolError, "invalid JSON"):
            await client.status()

    async def test_wrong_protocol_version_raises_protocol_error(self) -> None:
        client = self.create_client("wrong_version")

        with self.assertRaisesRegex(
            TTSWorkerProtocolError,
            "protocol version mismatch",
        ):
            await client.status()

    async def test_wrong_request_id_raises_protocol_error(self) -> None:
        client = self.create_client("wrong_request_id")

        with self.assertRaisesRegex(
            TTSWorkerProtocolError,
            "request_id mismatch",
        ):
            await client.status()

    async def test_close_stops_worker(self) -> None:
        client = self.create_client()

        await client.start()
        self.assertTrue(client.is_running)

        await client.close()

        self.assertFalse(client.is_running)
        self.assertIsNone(client._process)

    async def test_close_after_worker_exit_does_not_restart_it(self) -> None:
        client = self.create_client("exit_after_status")

        result = await client.status()
        original_pid = result["pid"]

        process = client._process
        self.assertIsNotNone(process)

        for _ in range(50):
            if process.returncode is not None:
                break
            await asyncio.sleep(0.02)

        self.assertIsNotNone(process.returncode)

        await client.close()

        self.assertIsNone(client._process)

        starts = self.start_path.read_text(encoding="utf-8").splitlines()
        self.assertEqual(
            len(starts),
            1,
            "Worker was unexpectedly started more than once.",
        )

    async def test_empty_text_is_rejected(self) -> None:
        client = self.create_client()

        with self.assertRaises(ValueError):
            await client.synthesize("", "etherion_male_02")

    async def test_text_over_limit_is_rejected(self) -> None:
        client = self.create_client()

        with self.assertRaises(ValueError):
            await client.synthesize("а" * 5001, "etherion_male_02")

    async def test_empty_profile_id_is_rejected(self) -> None:
        client = self.create_client()

        with self.assertRaises(ValueError):
            await client.synthesize("Привет", "")

    async def test_missing_worker_script_raises_start_error(self) -> None:
        missing_script = self.root / "missing_worker.py"

        config = TTSWorkerConfig(
            python_executable=Path(sys.executable),
            worker_script=missing_script,
        )
        self.client = QwenTTSWorkerClient(config)

        with self.assertRaises(TTSWorkerStartError):
            await self.client.start()


if __name__ == "__main__":
    unittest.main()
