import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from services.voice.src.audio_input import SoundDeviceAudioInput


async def main():
    print("ETHERION AUDIO CAPTURE TEST")
    print("Microphone: Fifine")
    print("Duration: 3 seconds")
    print("Speak into the microphone...")

    audio_input = SoundDeviceAudioInput(device_id=1)
    audio = await audio_input.capture(3)

    print("\nCAPTURE SUCCESS")
    print(f"Duration: {audio.duration_seconds:.2f} seconds")
    print(f"Sample rate: {audio.sample_rate_hz} Hz")
    print(f"Channels: {audio.channels}")
    print(f"PCM size: {len(audio.data):,} bytes")
    print(f"Peak amplitude: {max(abs(int.from_bytes(audio.data[i:i+2], 'little', signed=True)) for i in range(0, len(audio.data), 2))}")

if __name__ == "__main__":
    asyncio.run(main())
