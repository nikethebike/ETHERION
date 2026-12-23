import time
from collections import defaultdict

import torch

from tts_engine import TTSEngine

MODEL_ID = "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"
TEXT = "Доброе утро. Я Эфирион. Все системы работают штатно."

events = defaultdict(list)
counts = defaultdict(int)

print("=" * 60)
print("ETHERION KV-CACHE UPDATE PROFILER")
print("=" * 60)

with TTSEngine() as engine:
    engine.load(MODEL_ID)

    from transformers import DynamicCache

    cache_class = DynamicCache
    original_update = cache_class.update

    def timed_update(self, key_states, value_states, layer_idx, *args, **kwargs):
        start = torch.cuda.Event(enable_timing=True)
        end = torch.cuda.Event(enable_timing=True)

        start.record()

        result = original_update(
            self,
            key_states,
            value_states,
            layer_idx,
            *args,
            **kwargs,
        )

        end.record()

        events[layer_idx].append((start, end))
        counts[layer_idx] += 1

        return result

    cache_class.update = timed_update

    try:
        torch.cuda.synchronize()
        start_time = time.perf_counter()

        output = engine.generate(TEXT, "etherion_male_02")

        torch.cuda.synchronize()
        elapsed = time.perf_counter() - start_time

    finally:
        cache_class.update = original_update

    print("\n--- GENERATION ---")
    print("Wall time:", round(elapsed, 3), "sec")

    print("\n--- CACHE UPDATE STATISTICS ---")

    total_calls = 0
    total_gpu_time = 0.0

    for layer_idx in sorted(events):
        durations = [
            start.elapsed_time(end) / 1000
            for start, end in events[layer_idx]
        ]

        total = sum(durations)
        total_calls += counts[layer_idx]
        total_gpu_time += total

        print(f"\nLayer {layer_idx}")
        print("Calls:", counts[layer_idx])
        print("GPU stream time:", round(total, 4), "sec")

    print("\n--- TOTALS ---")
    print("Update calls:", total_calls)
    print("GPU stream time:", round(total_gpu_time, 4), "sec")
    print("Share of wall time:", round(
        total_gpu_time / elapsed * 100, 2
    ), "%")

    print("\nKV-cache update profiling complete.")
