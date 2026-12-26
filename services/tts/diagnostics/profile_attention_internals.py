import time
from collections import defaultdict

import torch
from tts_engine import TTSEngine

MODEL_ID = "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"
TEXT = "Доброе утро. Я Эфирион. Все системы работают штатно."

events = defaultdict(list)
counts = defaultdict(int)


def instrument(module, label):
    original = module.forward

    def wrapped(*args, **kwargs):
        start = torch.cuda.Event(enable_timing=True)
        end = torch.cuda.Event(enable_timing=True)

        start.record()
        result = original(*args, **kwargs)
        end.record()

        events[label].append((start, end))
        counts[label] += 1
        return result

    module.forward = wrapped


print("=" * 60)
print("ETHERION ATTENTION INTERNAL PROFILER")
print("=" * 60)

with TTSEngine() as engine:
    engine.load(MODEL_ID)

    predictor = engine._model.model.talker.code_predictor
    layers = predictor.model.layers

    print("Code Predictor layers:", len(layers))

    for index, layer in enumerate(layers):
        attention = layer.self_attn

        print(f"\nLayer {index} modules:")

        for name, module in attention.named_children():
            print(f"  {name}: {type(module).__name__}")

            if callable(getattr(module, "forward", None)):
                instrument(
                    module,
                    f"Layer {index} / {name}",
                )

    torch.cuda.synchronize()
    start = time.perf_counter()

    output = engine.generate(TEXT, "etherion_male_02")

    torch.cuda.synchronize()
    elapsed = time.perf_counter() - start

    print("\n--- RESULTS ---")
    print("Wall time:", round(elapsed, 3), "sec")

    totals = {}

    for label in sorted(events):
        durations = [
            begin.elapsed_time(end) / 1000
            for begin, end in events[label]
        ]

        total = sum(durations)
        totals[label] = total

        print(f"\n{label}")
        print("  Calls:", counts[label])
        print("  GPU stream time:", round(total, 3), "sec")

    print("\n--- TOTALS BY OPERATION ---")

    operation_totals = defaultdict(float)

    for label, total in totals.items():
        operation = label.split(" / ", 1)[1]
        operation_totals[operation] += total

    for operation, total in sorted(
        operation_totals.items(),
        key=lambda item: item[1],
        reverse=True,
    ):
        print(f"{operation}: {total:.3f} sec")

    print("\nAudio:", output)
