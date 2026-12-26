import asyncio
import threading
import unittest

from services.voice.src.audio_output import SoundDeviceAudioOutput
from services.voice.src.voice_types import AudioBuffer


class BlockingOpenStream:
    def __init__(self, **kwargs):
        self.started = False
        self.closed = False
        self.aborted = False

    def start(self):
        self.started = True

    def write(self, data):
        pass

    def stop(self, ignore_errors=True):
        pass

    def abort(self, ignore_errors=True):
        self.aborted = True

    def close(self, ignore_errors=True):
        self.closed = True


class AudioOutputRaceTests(unittest.IsolatedAsyncioTestCase):

    async def test_stop_during_device_open_prevents_playback(self):
        open_started = threading.Event()
        release_open = threading.Event()
        streams = []

        def factory(**kwargs):
            open_started.set()
            release_open.wait(timeout=2)

            stream = BlockingOpenStream(**kwargs)
            streams.append(stream)
            return stream

        output = SoundDeviceAudioOutput(stream_factory=factory)
        audio = AudioBuffer(data=b"\x01\x00" * 1600)

        playback = asyncio.create_task(output.play(audio))

        try:
            opened = await asyncio.to_thread(open_started.wait, 2)
            self.assertTrue(opened, "Device opening did not start")

            queued = asyncio.create_task(output.play(audio))
            await asyncio.sleep(0)
            await output.stop()

            release_open.set()
            await asyncio.wait_for(asyncio.gather(playback, queued), timeout=2)

            self.assertEqual(len(streams), 1)
            self.assertFalse(streams[0].started)
            self.assertTrue(streams[0].closed)
            await output.play(audio)
            self.assertEqual(len(streams), 2)
            self.assertTrue(streams[1].started)

        finally:
            release_open.set()

            if not playback.done():
                playback.cancel()
                await asyncio.gather(playback, return_exceptions=True)


if __name__ == "__main__":
    unittest.main()
