import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from services.voice.src import acknowledgements as wake
from services.voice.src import stream_reply
from services.voice.src.tts_synthesizer import QwenSpeechSynthesizer
from services.voice.src.voice_types import AudioBuffer


class AcknowledgementTests(unittest.IsolatedAsyncioTestCase):
    async def test_cache_reuse_and_reference_change(self):
        synth = QwenSpeechSynthesizer(AsyncMock())
        clip = AudioBuffer(bytes(640))
        synth.synthesize = AsyncMock(return_value=clip)
        with tempfile.TemporaryDirectory() as root, patch.object(wake, "DATA_DIR", Path(root)):
            ref = Path(root) / "voices/cloned/etherion_clone_test.wav"
            ref.parent.mkdir(parents=True)
            ref.write_bytes(b"first")
            expected = [clip] * len(wake.PHRASES)
            self.assertEqual(await wake.prepare_acknowledgements(synth), expected)
            self.assertEqual(await wake.prepare_acknowledgements(synth), expected)
            self.assertEqual(synth.synthesize.await_count, len(expected))
            ref.write_bytes(b"other")
            await wake.prepare_acknowledgements(synth)
            self.assertEqual(synth.synthesize.await_count, 2 * len(expected))

    async def test_wake_cycle_and_direct_question(self):
        clips = [AudioBuffer(bytes(size)) for size in (2, 4, 6, 8)]

        async def listen(source, recognizer, respond, **kwargs):
            for _ in range(5):
                await respond("")
            await respond("который час")

        with (
            patch.object(stream_reply, "RussianRecognizer"),
            patch.object(stream_reply, "QwenTTSWorkerClient"),
            patch.object(stream_reply, "prepare_acknowledgements", return_value=clips),
            patch.object(stream_reply, "SoundDeviceAudioOutput", return_value=AsyncMock()) as output,
            patch.object(stream_reply, "Dialogue", return_value=AsyncMock()) as dialogue,
            patch.object(stream_reply, "listen", listen),
        ):
            await stream_reply.speak(None, "http://localhost", "model", "voice", microphone=True)
            played = [call.args[0] for call in output.return_value.play.await_args_list]
            self.assertEqual(played, clips + [clips[0]])
            dialogue.return_value.reply.assert_awaited_once_with("который час")
