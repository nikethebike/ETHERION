import gc
import subprocess
from pathlib import Path

import torch
import soundfile as sf
import imageio_ffmpeg
from qwen_tts import Qwen3TTSModel

SOURCE = Path(r"D:\ETHERION-DATA\voices\sourse\sample.wav")
PREPARED = Path(r"D:\ETHERION-DATA\voices\sourse\sample_24k.wav")
OUTPUT = Path(r"D:\ETHERION-DATA\voices\cloned\etherion_clone_test.wav")

MODEL_ID = "Qwen/Qwen3-TTS-12Hz-0.6B-Base"

REF_TEXT = (
    "Антон Ванко был Советским Физиком бежавшим в сша в 1963 году, "
    "однако, уже в 67-ом году он был обвинён в шпионаже и депортирован"
)

TEST_TEXT = (
    "Доброе утро. Я ETHERION. "
    "Система готова к работе. "
    "Чем я могу вам помочь?"
)

def main():
    if not SOURCE.exists():
        raise FileNotFoundError(f"Audio file not found: {SOURCE}")

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    print("=== PREPARING AUDIO ===")

    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()

    subprocess.run([
        ffmpeg, "-y",
        "-i", str(SOURCE),
        "-vn",
        "-ac", "1",
        "-ar", "24000",
        "-c:a", "pcm_s16le",
        str(PREPARED),
    ], check=True)

    info = sf.info(str(PREPARED))
    duration = info.frames / info.samplerate

    print(f"Duration: {duration:.2f} sec")
    print(f"Sample rate: {info.samplerate} Hz")
    print(f"Channels: {info.channels}")

    if duration < 5:
        raise ValueError("Reference audio is too short.")

    print("\n=== LOADING QWEN3-TTS BASE 0.6B ===")

    model = Qwen3TTSModel.from_pretrained(
        MODEL_ID,
        device_map="cuda:0",
        dtype=torch.float32,
        attn_implementation="sdpa",
    )

    print("\n=== GENERATING CLONED VOICE ===")

    wavs, sample_rate = model.generate_voice_clone(
        text=TEST_TEXT,
        language="Russian",
        ref_audio=str(PREPARED),
        ref_text=REF_TEXT,
    )

    sf.write(OUTPUT, wavs[0], sample_rate)

    print("\n=== SUCCESS ===")
    print(f"Original: {SOURCE}")
    print(f"Prepared: {PREPARED}")
    print(f"Generated: {OUTPUT}")
    print(f"Duration: {len(wavs[0]) / sample_rate:.2f} sec")

    del model
    gc.collect()
    torch.cuda.empty_cache()

    print("GPU memory released.")

if __name__ == "__main__":
    main()
