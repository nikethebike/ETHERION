"""Speak a streamed llama.cpp reply using the bundled Qwen TTS worker."""

import argparse
import asyncio
from contextlib import aclosing

from etherion_contracts import Message, MessageRole
from etherion_engine import ContextBuilder, LlamaCppProvider

from .audio_output import SoundDeviceAudioOutput
from .streaming_pipeline import StreamingSpeechPipeline
from .tts_synthesizer import DEFAULT_PROFILE_ID, QwenSpeechSynthesizer
from .tts_worker_client import QwenTTSWorkerClient


async def speak(prompt: str | None, base_url: str, model: str, profile: str) -> None:
    builder = ContextBuilder(
        system_prompt="Answer in the user's language in short spoken sentences. Avoid markdown."
    )
    provider = LlamaCppProvider(base_url=base_url, model=model)

    async def fragments(question: str):
        context = builder.build(
            Message(role=MessageRole.USER, content=question, conversation_id="voice-cli")
        )
        async with aclosing(provider.stream(context)) as stream:
            async for fragment in stream:
                print(fragment, end="", flush=True)
                yield fragment
        print(flush=True)

    async with QwenTTSWorkerClient() as client:
        await client.prepare(profile)
        pipeline = StreamingSpeechPipeline(
            QwenSpeechSynthesizer(client, profile_id=profile),
            SoundDeviceAudioOutput(),
        )
        if prompt is not None:
            await pipeline.run(fragments(prompt))
            return

        # Keep the loaded model and CUDA kernels across independent requests.
        while True:
            try:
                question = input("ETHERION > ").strip()
            except EOFError:
                return
            if not question or question == "/exit":
                return
            await pipeline.run(fragments(question))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prompt", nargs="?", help="Omit for multiple requests")
    parser.add_argument("--base-url", default="http://127.0.0.1:8080")
    parser.add_argument("--model", default="etherion-qwen3-8b")
    parser.add_argument("--profile", default=DEFAULT_PROFILE_ID)
    args = parser.parse_args()
    try:
        asyncio.run(speak(args.prompt, args.base_url, args.model, args.profile))
    except KeyboardInterrupt:
        print()
