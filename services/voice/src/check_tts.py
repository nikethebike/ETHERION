"""Exercise the bundled TTS service from the main Python environment."""

import argparse
import asyncio

from .tts_synthesizer import DEFAULT_PROFILE_ID, QwenSpeechSynthesizer
from .tts_worker_client import QwenTTSWorkerClient


async def check(text: str | None, profile: str) -> None:
    client = QwenTTSWorkerClient()
    try:
        async with client:
            status = await client.status()
            print(status)
            if text:
                synthesizer = QwenSpeechSynthesizer(client, profile_id=profile)
                audio = await synthesizer.synthesize(text)
                print(f"{len(audio.data)} PCM bytes at {audio.sample_rate_hz} Hz")
    except Exception:
        if client.stderr_tail:
            print("\n".join(client.stderr_tail))
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--text", help="Synthesize a phrase without playing it")
    parser.add_argument("--profile", default=DEFAULT_PROFILE_ID)
    args = parser.parse_args()
    asyncio.run(check(args.text, args.profile))
