from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator

from etherion_engine import SentenceSplitter

from .contracts import AudioOutput, SpeechSynthesizer
from .voice_types import AudioBuffer


class StreamingSpeechPipeline:
    """Convert streamed text into ordered speech while generation continues."""

    def __init__(
        self,
        synthesizer: SpeechSynthesizer,
        audio_output: AudioOutput,
        queue_size: int = 2,
        *,
        split_clauses: bool = False,
    ) -> None:
        if isinstance(queue_size, bool) or not isinstance(queue_size, int):
            raise ValueError("queue_size must be an integer")

        if queue_size <= 0:
            raise ValueError("queue_size must be positive")

        self._synthesizer = synthesizer
        self._audio_output = audio_output
        self._queue_size = queue_size
        self._split_clauses = split_clauses

    async def run(self, fragments: AsyncIterator[str]) -> None:
        """Stream text fragments through sentence synthesis and playback."""
        sentence_queue: asyncio.Queue[str | None] = asyncio.Queue(
            maxsize=self._queue_size
        )
        audio_queue: asyncio.Queue[AudioBuffer | None] = asyncio.Queue(
            maxsize=self._queue_size
        )

        tasks = [
            asyncio.create_task(
                self._produce_sentences(fragments, sentence_queue),
                name="etherion-speech-producer",
            ),
            asyncio.create_task(
                self._synthesize_sentences(sentence_queue, audio_queue),
                name="etherion-speech-synthesizer",
            ),
            asyncio.create_task(
                self._play_audio(audio_queue),
                name="etherion-speech-player",
            ),
        ]

        combined = asyncio.gather(*tasks)
        try:
            # Cancel each stage once so a second cancellation cannot interrupt
            # cleanup of the subprocess or the native playback thread.
            await asyncio.shield(combined)
        except BaseException:
            for task in tasks:
                task.cancel()
            await self._stop_output_safely()
            await asyncio.gather(combined, *tasks, return_exceptions=True)
            raise
        finally:
            # The producer may be blocked on a full queue with the SSE
            # generator suspended at yield. Release its HTTP connection now.
            close = getattr(fragments, "aclose", None)
            if close is not None:
                await close()

    async def _produce_sentences(
        self,
        fragments: AsyncIterator[str],
        sentence_queue: asyncio.Queue[str | None],
    ) -> None:
        splitter = SentenceSplitter(split_clauses=self._split_clauses)

        async for fragment in fragments:
            for sentence in splitter.feed(fragment):
                await sentence_queue.put(sentence)

        for sentence in splitter.flush():
            await sentence_queue.put(sentence)

        await sentence_queue.put(None)

    async def _synthesize_sentences(
        self,
        sentence_queue: asyncio.Queue[str | None],
        audio_queue: asyncio.Queue[AudioBuffer | None],
    ) -> None:
        while True:
            sentence = await sentence_queue.get()

            if sentence is None:
                await audio_queue.put(None)
                return

            stream = getattr(self._synthesizer, "synthesize_into", None)
            if stream is not None:
                await stream(sentence, audio_queue.put)
            else:
                await audio_queue.put(await self._synthesizer.synthesize(sentence))

    async def _play_audio(
        self,
        audio_queue: asyncio.Queue[AudioBuffer | None],
    ) -> None:
        play_queue = getattr(self._audio_output, "play_queue", None)
        if play_queue is not None:
            await play_queue(audio_queue)
            return
        while True:
            audio = await audio_queue.get()

            if audio is None:
                return

            await self._audio_output.play(audio)

    async def _stop_output_safely(self) -> None:
        try:
            await self._audio_output.stop()
        except Exception:
            # Preserve the original pipeline error or cancellation.
            pass
