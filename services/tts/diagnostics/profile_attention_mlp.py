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
print("ETHERION TRANSFORMER LAYER PROFILER")
print("=" * 60)

with TTSEngine() as engine:
    engine.load(MODEL_ID)

    predictor = engine._model.model.talker.code_predictor
    layers = predictor.model.layers

    print("Transformer layers:", len(layers))

    for index, layer in enumerate(layers):
        instrument(layer.self_attn, f"Layer {index} Attention")
        instrument(layer.mlp, f"Layer {index} MLP")

    torch.cuda.synchronize()
    start = time.perf_counter()

    output = engine.generate(TEXT, "etherion_male_02")

    torch.cuda.synchronize()
    wall_time = time.perf_counter() - start

    print("\n--- RESULTS ---")
    print("Wall time:", round(wall_time, 3), "sec")

    totals = {}

    for index in range(len(layers)):
        for component in ("Attention", "MLP"):
            label = f"Layer {index} {component}"

            durations = [
                begin.elapsed_time(end) / 1000
                for begin, end in events[label]
            ]

            total = sum(durations)
            totals[label] = total

            print(f"\n{label}")
            print("  Calls:", counts[label])
            print("  Total GPU stream time:", round(total, 3), "sec")
            if durations:
                print("  Average per call:", round(total / len(durations), 6), "sec")

    attention_total = sum(
        totals[f"Layer {i} Attention"] for i in range(len(layers))
    )
    mlp_total = sum(
        totals[f"Layer {i} MLP"] for i in range(len(layers))
    )

    print("\n--- SUMMARY ---")
    print("Attention total:", round(attention_total, 3), "sec")
    print("MLP total:", round(mlp_total, 3), "sec")

    if attention_total + mlp_total:
        print(
            "Attention share:",
            round(attention_total / (attention_total + mlp_total) * 100, 1),
            "%",
        )
        print(
            "MLP share:",
            round(mlp_total / (attention_total + mlp_total) * 100, 1),
            "%",
        )

    print("\nAudio:", output)
