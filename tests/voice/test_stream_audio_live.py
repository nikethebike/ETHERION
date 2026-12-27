"""Optional local latency smoke test. Uses real models and a silent PCM sink."""

import asyncio
import os
import time
import unittest
from contextlib import aclosing

from etherion_contracts import Message, MessageRole
from etherion_engine import ContextBuilder, LlamaCppProvider

from services.voice.src.streaming_pipeline import StreamingSpeechPipeline
from services.voice.src.tts_synthesizer import DEFAULT_PROFILE_ID, QwenSpeechSynthesizer
from services.voice.src.tts_worker_client import QwenTTSWorkerClient


class TimedOutput:
    def __init__(self):
        self.packets = []

    async def play(self, audio):
        duration = len(audio.data) / (audio.sample_rate_hz * audio.sample_width_bytes)
        self.packets.append((time.perf_counter(), duration))
        await asyncio.sleep(duration)

    async def stop(self):
        pass


@unittest.skipUnless(os.getenv("ETHERION_RUN_AUDIO_BENCHMARK") == "1",
                     "Requires a local llama.cpp server and Qwen3-TTS weights")
class LiveAudioTests(unittest.IsolatedAsyncioTestCase):
    async def test_reply_timing(self):
        provider = LlamaCppProvider(max_tokens=180)
        builder = ContextBuilder(system_prompt="Отвечай на русском языке без разметки.")
        async with QwenTTSWorkerClient() as client:
            start = time.perf_counter()
            await client.prepare(DEFAULT_PROFILE_ID)
            voice = QwenSpeechSynthesizer(client, DEFAULT_PROFILE_ID, stream_audio=True)
            print(f"Worker prepare: {time.perf_counter() - start:.3f}s")
            for prompt in (
                "Ответь одним словом «Привет!»",
                "Начни с «Привет!» Затем в двух предложениях объясни, почему небо голубое днём и красное на закате.",
            ):
                context = builder.build(Message(role=MessageRole.USER, content=prompt,
                                                conversation_id="benchmark"))
                output = TimedOutput()
                pipeline = StreamingSpeechPipeline(voice, output, split_clauses=True)
                marks = {}

                async def fragments():
                    async with aclosing(provider.stream(context)) as stream:
                        async for fragment in stream:
                            marks.setdefault("first", time.perf_counter())
                            yield fragment
                    marks["done"] = time.perf_counter()

                start = time.perf_counter()
                await asyncio.wait_for(pipeline.run(fragments()), timeout=300)
                self.assertTrue(output.packets)
                gaps = [b[0] - a[0] - a[1] for a, b in zip(output.packets, output.packets[1:])]
                print(f"First text {marks['first'] - start:.3f}s, "
                      f"first PCM {output.packets[0][0] - start:.3f}s, "
                      f"text complete {marks['done'] - start:.3f}s, "
                      f"longest estimated gap {max(gaps, default=0):.3f}s, "
                      f"packets {len(output.packets)}")
