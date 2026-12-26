import gc
import time
from pathlib import Path

import soundfile as sf
import torch

from tts_engine import TTSEngine


MODEL_ID = "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"

OUTPUT_DIR = Path(r"D:\ETHERION-DATA\voices\generated\benchmark")

CASES = [
    (
        "ETHERION / short",
        "etherion_male_02",
        "Доброе утро. Я Эфирион. Все системы работают штатно.",
    ),
    (
        "ETHERION / long",
        "etherion_male_02",
        (
            "Доброе утро. Я Эфирион. Все системы работают штатно. "
            "Сегодня я готов помочь вам с программированием, "
            "исследованиями, управлением проектами и анализом информации. "
            "С чего начнём нашу работу?"
        ),
    ),
    (
        "ELEONORA / short",
        "eleonora_female_02",
        "Здравствуйте. Я Элеонора. Чем могу помочь вам сегодня?",
    ),
]


def synchronize():
    if torch.cuda.is_available():
        torch.cuda.synchronize()


def format_memory(value):
    return f"{value / 1024**3:.2f} GB"


def main():
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is unavailable.")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    print("=" * 60)
    print("ETHERION TTS BENCHMARK")
    print("=" * 60)

    print(f"GPU: {torch.cuda.get_device_name(0)}")
    print(f"VRAM total: {format_memory(torch.cuda.get_device_properties(0).total_memory)}")

    engine = TTSEngine(output_dir=OUTPUT_DIR)

    try:
        print("\n--- MODEL LOADING ---")

        synchronize()
        load_start = time.perf_counter()

        engine.load(MODEL_ID)

        synchronize()
        load_time = time.perf_counter() - load_start

        print(f"Model loading time: {load_time:.2f} sec")
        print(f"VRAM allocated after load: {format_memory(torch.cuda.memory_allocated())}")
        print(f"VRAM reserved after load: {format_memory(torch.cuda.memory_reserved())}")

        torch.cuda.reset_peak_memory_stats()

        print("\n--- SPEECH GENERATION ---")

        results = []

        for label, profile_id, text in CASES:
            print(f"\nCase: {label}")
            print(f"Characters: {len(text)}")

            synchronize()
            start = time.perf_counter()

            output = engine.generate(text, profile_id)

            synchronize()
            elapsed = time.perf_counter() - start

            info = sf.info(output)
            audio_duration = info.duration
            rtf = elapsed / audio_duration if audio_duration else 0

            results.append((label, elapsed, audio_duration, rtf))

            print(f"Generation time: {elapsed:.2f} sec")
            print(f"Audio duration: {audio_duration:.2f} sec")
            print(f"Real-time factor: {rtf:.2f}x")
            print(f"Output: {output}")

        print("\n--- RESULTS ---")

        for label, elapsed, duration, rtf in results:
            print(
                f"{label}: "
                f"generation={elapsed:.2f}s, "
                f"audio={duration:.2f}s, "
                f"RTF={rtf:.2f}x"
            )

        print("\n--- GPU MEMORY ---")

        print(
            "Current allocated: "
            + format_memory(torch.cuda.memory_allocated())
        )
        print(
            "Current reserved: "
            + format_memory(torch.cuda.memory_reserved())
        )
        print(
            "Peak allocated: "
            + format_memory(torch.cuda.max_memory_allocated())
        )
        print(
            "Peak reserved: "
            + format_memory(torch.cuda.max_memory_reserved())
        )

        print("\nBenchmark completed.")

    finally:
        engine.close()
        gc.collect()


if __name__ == "__main__":
    main()
