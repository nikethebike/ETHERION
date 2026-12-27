import asyncio
import threading
import unittest

from services.voice.src.audio_output import (
    AudioOutputDeviceError,
    AudioPlaybackError,
    SoundDeviceAudioOutput,
)
from services.voice.src.voice_types import AudioBuffer


class FakeOutputStream:
    def __init__(self, **kwargs):
        self.kwargs = kwargs
        self.started = False
        self.closed = False
        self.drained = False
        self.aborted = False
        self.written_data = None

    def start(self):
        self.started = True

    def write(self, data):
        if self.aborted:
            raise RuntimeError("Stream aborted")

        self.written_data = data

    def stop(self, ignore_errors=True):
        self.drained = not self.closed

    def abort(self, ignore_errors=True):
        self.aborted = True

    def close(self, ignore_errors=True):
        self.closed = True


class BlockingOutputStream(FakeOutputStream):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.write_started = threading.Event()
        self.release_write = threading.Event()

    def write(self, data):
        self.write_started.set()
        self.release_write.wait(timeout=2)

        if self.aborted:
            raise RuntimeError("Stream aborted")

        self.written_data = data

    def abort(self, ignore_errors=True):
        super().abort(ignore_errors=ignore_errors)
        self.release_write.set()


class AudioOutputTests(unittest.IsolatedAsyncioTestCase):

    async def test_reference_tracks_writes_including_partial_last_frame(self):
        chunks = []
        stream = FakeOutputStream()
        output = SoundDeviceAudioOutput(stream_factory=lambda **kwargs: stream, reference=chunks.append)
        audio = AudioBuffer(bytes(1280) + b"ab")
        await output.play(audio)
        self.assertEqual(list(map(len, chunks)), [640, 640, 2])
        self.assertEqual(b"".join(chunks), audio.data)

    async def test_plays_pcm_audio(self):
        streams = []

        def factory(**kwargs):
            stream = FakeOutputStream(**kwargs)
            streams.append(stream)
            return stream

        output = SoundDeviceAudioOutput(
            device_id=2,
            stream_factory=factory,
        )
        audio = AudioBuffer(data=b"\x01\x00" * 1600)

        await output.play(audio)

        self.assertEqual(len(streams), 1)
        self.assertTrue(streams[0].started)
        self.assertTrue(streams[0].closed)
        self.assertTrue(streams[0].drained)
        self.assertEqual(streams[0].written_data, audio.data)
        self.assertEqual(streams[0].kwargs["samplerate"], 16000)
        self.assertEqual(streams[0].kwargs["channels"], 1)
        self.assertEqual(streams[0].kwargs["dtype"], "int16")
        self.assertEqual(streams[0].kwargs["device"], 2)

    async def test_rejects_invalid_audio_type(self):
        output = SoundDeviceAudioOutput(
            stream_factory=FakeOutputStream,
        )

        with self.assertRaises(ValueError):
            await output.play(b"invalid")

    async def test_reports_device_open_error(self):
        def failing_factory(**kwargs):
            raise RuntimeError("Device unavailable")

        output = SoundDeviceAudioOutput(
            stream_factory=failing_factory,
        )

        with self.assertRaises(AudioOutputDeviceError):
            await output.play(AudioBuffer(data=b"\x01\x00"))

    async def test_reports_playback_error(self):
        class FailingStream(FakeOutputStream):
            def write(self, data):
                raise RuntimeError("Playback failed")

        output = SoundDeviceAudioOutput(
            stream_factory=FailingStream,
        )

        with self.assertRaises(AudioPlaybackError):
            await output.play(AudioBuffer(data=b"\x01\x00"))

    async def test_stop_aborts_active_playback(self):
        streams = []

        def factory(**kwargs):
            stream = BlockingOutputStream(**kwargs)
            streams.append(stream)
            return stream

        output = SoundDeviceAudioOutput(stream_factory=factory)
        audio = AudioBuffer(data=b"\x01\x00" * 1600)

        playback = asyncio.create_task(output.play(audio))

        for _ in range(100):
            if streams and streams[0].write_started.is_set():
                break
            await asyncio.sleep(0.01)

        self.assertTrue(streams)
        self.assertTrue(streams[0].write_started.is_set())

        await output.stop()
        await asyncio.wait_for(playback, timeout=2)

        self.assertTrue(streams[0].aborted)
        self.assertFalse(streams[0].drained)
        self.assertTrue(streams[0].closed)

    async def test_reports_stream_start_error(self):
        class FailingStartStream(FakeOutputStream):
            def start(self):
                raise RuntimeError("Start failed")

        output = SoundDeviceAudioOutput(
            stream_factory=FailingStartStream,
        )

        with self.assertRaises(AudioOutputDeviceError):
            await output.play(AudioBuffer(data=b"\\x01\\x00"))

    async def test_reports_stream_close_error(self):
        class FailingCloseStream(FakeOutputStream):
            def close(self, ignore_errors=True):
                raise RuntimeError("Close failed")

        output = SoundDeviceAudioOutput(
            stream_factory=FailingCloseStream,
        )

        with self.assertRaises(AudioPlaybackError):
            await output.play(AudioBuffer(data=b"\\x01\\x00"))

    async def test_cancelling_queued_call_keeps_current_playback(self):
        stream = BlockingOutputStream()
        output = SoundDeviceAudioOutput(stream_factory=lambda **kw: stream)
        audio = AudioBuffer(data=b"ab" * 160)
        active = asyncio.create_task(output.play(audio))
        self.assertTrue(await asyncio.to_thread(stream.write_started.wait, 2))
        queued = asyncio.create_task(output.play(audio))
        await asyncio.sleep(0)
        queued.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await queued
        self.assertFalse(stream.aborted)
        active.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await asyncio.wait_for(active, 2)
        self.assertTrue(stream.aborted)
        self.assertTrue(stream.closed)

    async def test_drain_error_still_closes_stream(self):
        class BrokenDrain(FakeOutputStream):
            def stop(self, ignore_errors=True):
                raise OSError("drain failed")

        stream = BrokenDrain()
        output = SoundDeviceAudioOutput(stream_factory=lambda **kw: stream)
        with self.assertRaisesRegex(AudioPlaybackError, "drain failed"):
            await output.play(AudioBuffer(data=b"ab" * 160))
        self.assertTrue(stream.closed)

    async def test_queue_uses_one_device_and_drains_once(self):
        writes = []
        class Device(FakeOutputStream):
            def write(self, data):
                writes.append(data)

            def stop(self, ignore_errors=True):
                writes.append("drain")

        queue = asyncio.Queue()
        for data in (b"ab", b"cd"):
            queue.put_nowait(AudioBuffer(data=data))
        queue.put_nowait(None)
        output = SoundDeviceAudioOutput(stream_factory=Device)
        await asyncio.wait_for(output.play_queue(queue), 2)
        self.assertEqual(writes, [b"ab", b"cd", "drain"])

    async def test_stop_while_waiting_for_more_pcm(self):
        device = FakeOutputStream()
        output = SoundDeviceAudioOutput(stream_factory=lambda **kw: device)
        queue = asyncio.Queue()
        queue.put_nowait(AudioBuffer(data=b"ab"))
        task = asyncio.create_task(output.play_queue(queue))
        async with asyncio.timeout(2):
            while device.written_data is None:
                await asyncio.sleep(0.01)
            await output.stop()
            await task
        self.assertTrue(device.aborted)
        self.assertTrue(device.closed)

    async def test_stop_without_active_playback_is_safe(self):
        output = SoundDeviceAudioOutput(
            stream_factory=FakeOutputStream,
        )

        await output.stop()
        await output.stop()


if __name__ == "__main__":
    unittest.main()
