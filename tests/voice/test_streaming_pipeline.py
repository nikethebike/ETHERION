from __future__ import annotations

import asyncio
import unittest

from services.voice.src.streaming_pipeline import StreamingSpeechPipeline
from services.voice.src.voice_types import AudioBuffer


def make_audio(value: int) -> AudioBuffer:
    return AudioBuffer(data=bytes([value, 0]) * 160)


class FakeSynthesizer:
    def __init__(self) -> None:
        self.sentences: list[str] = []
        self.started = asyncio.Event()
        self.fail_on: str | None = None

    async def synthesize(self, text: str) -> AudioBuffer:
        self.sentences.append(text)
        self.started.set()

        if text == self.fail_on:
            raise RuntimeError("TTS failed")

        return make_audio(len(self.sentences))


class FakeAudioOutput:
    def __init__(self) -> None:
        self.played: list[AudioBuffer] = []
        self.started = asyncio.Event()
        self.release = asyncio.Event()
        self.stopped = False
        self.block_playback = False

    async def play(self, audio: AudioBuffer) -> None:
        self.started.set()

        if self.block_playback:
            await self.release.wait()

        self.played.append(audio)

    async def stop(self) -> None:
        self.stopped = True
        self.release.set()


class StreamingSpeechPipelineTests(unittest.IsolatedAsyncioTestCase):

    async def test_processes_sentences_in_order(self) -> None:
        synthesizer = FakeSynthesizer()
        output = FakeAudioOutput()
        pipeline = StreamingSpeechPipeline(synthesizer, output)

        async def fragments():
            yield "Первое предложение. "
            yield "Второе предложение! "
            yield "Третье предложение?"

        await pipeline.run(fragments())

        self.assertEqual(
            synthesizer.sentences,
            [
                "Первое предложение.",
                "Второе предложение!",
                "Третье предложение?",
            ],
        )

        self.assertEqual(
            output.played,
            [
                make_audio(1),
                make_audio(2),
                make_audio(3),
            ],
        )

    async def test_flushes_final_incomplete_sentence(self) -> None:
        synthesizer = FakeSynthesizer()
        output = FakeAudioOutput()
        pipeline = StreamingSpeechPipeline(synthesizer, output)

        async def fragments():
            yield "Первое предложение. "
            yield "Последняя часть без точки"

        await pipeline.run(fragments())

        self.assertEqual(
            synthesizer.sentences,
            [
                "Первое предложение.",
                "Последняя часть без точки",
            ],
        )

        self.assertEqual(len(output.played), 2)

    async def test_playback_starts_before_generation_finishes(self) -> None:
        synthesizer = FakeSynthesizer()
        output = FakeAudioOutput()
        generation_finished = asyncio.Event()

        async def fragments():
            yield "Первое предложение. "

            await output.started.wait()

            self.assertFalse(generation_finished.is_set())

            yield "Второе предложение."

            generation_finished.set()

        pipeline = StreamingSpeechPipeline(synthesizer, output)

        await asyncio.wait_for(pipeline.run(fragments()), timeout=2)

        self.assertTrue(generation_finished.is_set())
        self.assertEqual(len(output.played), 2)

    async def test_cancellation_stops_audio_output(self) -> None:
        synthesizer = FakeSynthesizer()
        output = FakeAudioOutput()
        output.block_playback = True

        pipeline = StreamingSpeechPipeline(synthesizer, output)

        async def fragments():
            yield "Первое предложение. "

            await output.started.wait()

            await asyncio.Event().wait()

        task = asyncio.create_task(pipeline.run(fragments()))

        await asyncio.wait_for(output.started.wait(), timeout=2)

        task.cancel()

        with self.assertRaises(asyncio.CancelledError):
            await asyncio.wait_for(task, timeout=2)

        self.assertTrue(output.stopped)

    async def test_synthesis_error_stops_pipeline(self) -> None:
        synthesizer = FakeSynthesizer()
        synthesizer.fail_on = "Ошибка синтеза."

        output = FakeAudioOutput()
        pipeline = StreamingSpeechPipeline(synthesizer, output)

        async def fragments():
            yield "Ошибка синтеза. "
            yield "Это предложение не должно обрабатываться."

        with self.assertRaisesRegex(RuntimeError, "TTS failed"):
            await pipeline.run(fragments())

        self.assertTrue(output.stopped)
        self.assertEqual(
            synthesizer.sentences,
            ["Ошибка синтеза."],
        )

    async def test_generation_error_stops_pipeline(self) -> None:
        synthesizer = FakeSynthesizer()
        output = FakeAudioOutput()
        pipeline = StreamingSpeechPipeline(synthesizer, output)

        async def fragments():
            yield "Первое предложение. "
            raise RuntimeError("LLM failed")

        with self.assertRaisesRegex(RuntimeError, "LLM failed"):
            await pipeline.run(fragments())

        self.assertTrue(output.stopped)

    async def test_cancellation_closes_source_when_both_queues_are_full(self):
        output = FakeAudioOutput()
        output.block_playback = True
        pipeline = StreamingSpeechPipeline(FakeSynthesizer(), output, queue_size=1)
        closed = asyncio.Event()
        full = asyncio.Event()

        async def fragments():
            try:
                for i in range(10):
                    if i == 4:
                        full.set()
                    yield f"Sentence {i}. "
            finally:
                closed.set()

        source = fragments()
        run = asyncio.create_task(pipeline.run(source))
        await asyncio.wait_for(full.wait(), 2)
        run.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await asyncio.wait_for(run, 2)
        self.assertTrue(closed.is_set())
        self.assertFalse(output.played)

    async def test_cancel_waits_for_synthesizer_cleanup(self):
        started = asyncio.Event()
        cleaned = asyncio.Event()

        class SlowSynthesizer:
            async def synthesize(self, text):
                started.set()
                try:
                    await asyncio.Event().wait()
                finally:
                    await asyncio.sleep(0)
                    cleaned.set()

        async def fragments():
            yield "Hello! "
            await asyncio.Event().wait()

        pipeline = StreamingSpeechPipeline(SlowSynthesizer(), FakeAudioOutput())
        run = asyncio.create_task(pipeline.run(fragments()))
        await asyncio.wait_for(started.wait(), 2)
        run.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await asyncio.wait_for(run, 2)
        self.assertTrue(cleaned.is_set())

    async def test_early_clause_reaches_playback_before_rest_of_sentence(self):
        output = FakeAudioOutput()
        parts = []

        class PacketSynthesizer:
            async def synthesize_into(self, text, emit):
                parts.append(text)
                await emit(make_audio(1))
                await emit(make_audio(2))

        pipeline = StreamingSpeechPipeline(PacketSynthesizer(), output, split_clauses=True)
        prefix = "Когда солнце опускается за горизонт,"

        async def fragments():
            yield prefix + " "
            await output.started.wait()
            yield "небо меняет цвет."

        await asyncio.wait_for(pipeline.run(fragments()), timeout=3)
        self.assertEqual(parts, [prefix, "небо меняет цвет."])
        self.assertEqual(output.played, [make_audio(i) for i in (1, 2, 1, 2)])

    async def test_invalid_queue_size_is_rejected(self) -> None:
        synthesizer = FakeSynthesizer()
        output = FakeAudioOutput()

        for value in (0, -1, True, 1.5):
            with self.subTest(queue_size=value):
                with self.assertRaises(ValueError):
                    StreamingSpeechPipeline(
                        synthesizer,
                        output,
                        queue_size=value,
                    )


if __name__ == "__main__":
    unittest.main()
