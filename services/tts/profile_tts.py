import time
import torch

from tts_engine import TTSEngine

PROFILE = "etherion_male_02"
TEXT = "Доброе утро. Я Эфирион. Все системы работают штатно."

timings = []

def sync_cuda():
    if torch.cuda.is_available():
        torch.cuda.synchronize()

def timed_wrapper(label, original):
    def wrapper(*args, **kwargs):
        sync_cuda()
        start = time.perf_counter()

        result = original(*args, **kwargs)

        sync_cuda()
        elapsed = time.perf_counter() - start
        timings.append((label, elapsed))
        print(f"[PROFILE] {label}: {elapsed:.3f} sec")

        return result

    return wrapper

print("=" * 55)
print("ETHERION TTS INTERNAL PROFILER")
print("=" * 55)

with TTSEngine() as engine:
    engine.load("Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign")

    model = engine._model

    model._tokenize_texts = timed_wrapper(
        "Tokenization",
        model._tokenize_texts,
    )

    model.model.generate = timed_wrapper(
        "Talker generation",
        model.model.generate,
    )

    model.model.speech_tokenizer.decode = timed_wrapper(
        "Audio decoding",
        model.model.speech_tokenizer.decode,
    )

    print("\n--- GENERATION ---")
    sync_cuda()
    total_start = time.perf_counter()

    output = engine.generate(TEXT, PROFILE)

    sync_cuda()
    total_time = time.perf_counter() - total_start

    print("\n--- RESULTS ---")
    for label, elapsed in timings:
        print(f"{label:<22} {elapsed:8.3f} sec")

    measured = sum(value for _, value in timings)
    print("-" * 40)
    print(f"{'Measured stages':<22} {measured:8.3f} sec")
    print(f"{'Total generation':<22} {total_time:8.3f} sec")
    print(f"{'Other overhead':<22} {total_time - measured:8.3f} sec")
    print(f"\nAudio: {output}")
