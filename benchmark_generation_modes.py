import time
from pathlib import Path

import soundfile as sf
import torch

from tts_engine import TTSEngine


OUTPUT_DIR = Path(r"D:\ETHERION-DATA\voices\generated\optimization")

TEXT = (
    "Доброе утро. Я Эфирион. Все системы работают штатно. "
    "Сегодня я готов помочь вам с вашими задачами."
)

PROFILE_ID = "etherion_male_02"


def sync():
    torch.cuda.synchronize()


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    engine = TTSEngine(output_dir=OUTPUT_DIR)

    try:
        print("--- LOADING MODEL ---")
        engine.load("Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign")

        profile = engine._profiles[PROFILE_ID]
        model = engine._model

        cases = [
            ("DEFAULT", {}),
            ("GREEDY", {"do_sample": False}),
        ]

        print("\n--- GENERATION COMPARISON ---")

        for name, params in cases:
            print(f"\nMode: {name}")

            sync()
            start = time.perf_counter()

            with torch.inference_mode():
                wavs, sample_rate = model.generate_voice_design(
                    text=TEXT,
                    instruct=profile.voice_description,
                    language=profile.language,
                    **params,
                )

            sync()
            elapsed = time.perf_counter() - start

            if not wavs or len(wavs[0]) == 0:
                raise RuntimeError(f"{name}: empty audio")

            output = OUTPUT_DIR / f"{name.lower()}.wav"
            sf.write(output, wavs[0], sample_rate)

            duration = sf.info(output).duration

            print(f"Generation: {elapsed:.2f} sec")
            print(f"Audio duration: {duration:.2f} sec")
            print(f"RTF: {elapsed / duration:.2f}x")
            print(f"File: {output}")

        print("\n--- GPU MEMORY ---")
        print(
            f"Peak allocated: "
            f"{torch.cuda.max_memory_allocated() / 1024**3:.2f} GB"
        )

    finally:
        engine.close()


if __name__ == "__main__":
    main()
