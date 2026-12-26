from __future__ import annotations

import asyncio
import os
import re
import unittest

from etherion_contracts import Message, MessageRole
from etherion_engine import ContextBuilder, LlamaCppProvider

from services.voice.src.streaming_pipeline import StreamingSpeechPipeline
from services.voice.src.voice_types import AudioBuffer


class FakeSynthesizer:
    def __init__(self) -> None:
        self.sentences: list[str] = []
        self.started = asyncio.Event()
        self.release = asyncio.Event()

    async def synthesize(self, text: str) -> AudioBuffer:
        self.sentences.append(text)
        self.started.set()
        await self.release.wait()
        return AudioBuffer(data=b"\x01\x00" * 160)


class FakeAudioOutput:
    def __init__(self) -> None:
        self.played: list[AudioBuffer] = []
        self.stopped = False

    async def play(self, audio: AudioBuffer) -> None:
        self.played.append(audio)

    async def stop(self) -> None:
        self.stopped = True


class LiveStreamingPipelineTests(unittest.IsolatedAsyncioTestCase):

    async def test_real_qwen_streams_into_speech_pipeline(self) -> None:
        if os.getenv("ETHERION_RUN_LIVE_TESTS") != "1":
            self.skipTest("Set ETHERION_RUN_LIVE_TESTS=1 to run live Qwen3 test")

        message = Message(
            role=MessageRole.USER,
            content=(
                "Расскажи о себе как об ETHERION ровно тремя короткими "
                "предложениями на русском языке. Каждое предложение "
                "должно заканчиваться точкой. Не используй списки."
            ),
            conversation_id="live-streaming-test",
        )

        context = ContextBuilder(
            system_prompt="Ты ETHERION — локальный ИИ-ассистент.",
        ).build(message)

        provider = LlamaCppProvider(
            base_url="http://127.0.0.1:8080",
            model="etherion-qwen3-8b",
            timeout=120,
            temperature=0.3,
            max_tokens=256,
            enable_thinking=False,
        )

        synthesizer = FakeSynthesizer()
        output = FakeAudioOutput()

        generation_finished = asyncio.Event()
        overlap_verified = asyncio.Event()

        async def tracked_stream():
            accumulated = ""
            overlap_checked = False

            async for fragment in provider.stream(context):
                accumulated += fragment
                yield fragment

                if (
                    not overlap_checked
                    and re.search(r"[.!?…]\s", accumulated)
                ):
                    await asyncio.wait_for(
                        synthesizer.started.wait(),
                        timeout=30,
                    )

                    self.assertFalse(generation_finished.is_set())

                    overlap_verified.set()
                    overlap_checked = True
                    synthesizer.release.set()

            generation_finished.set()

        pipeline = StreamingSpeechPipeline(
            synthesizer=synthesizer,
            audio_output=output,
            queue_size=2,
        )

        await asyncio.wait_for(
            pipeline.run(tracked_stream()),
            timeout=180,
        )

        self.assertTrue(generation_finished.is_set())
        self.assertTrue(overlap_verified.is_set())
        self.assertTrue(synthesizer.sentences)
        self.assertEqual(len(synthesizer.sentences), len(output.played))

        print("\n========== LIVE QWEN3 RESULT ==========")
        print(f"Sentences synthesized: {len(synthesizer.sentences)}")

        for index, sentence in enumerate(synthesizer.sentences, start=1):
            print(f"{index}. {sentence}")

        print(f"Audio buffers played: {len(output.played)}")
        print("Synthesis overlapped with generation: YES")


if __name__ == "__main__":
    unittest.main()
