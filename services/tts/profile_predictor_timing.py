import time
from collections import defaultdict

import torch
from tts_engine import TTSEngine


MODEL_ID = "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"
TEXT = "Доброе утро. Я Эфирион. Все системы работают штатно."

events = defaultdict(list)
counts = defaultdict(int)


def timed_method(obj, method_name, label):
    original = getattr(obj, method_name)

    def wrapped(*args, **kwargs):
        start = torch.cuda.Event(enable_timing=True)
        end = torch.cuda.Event(enable_timing=True)

        start.record()
        result = original(*args, **kwargs)
        end.record()

        events[label].append((start, end))
        counts[label] += 1
        return result

    setattr(obj, method_name, wrapped)


def timed_forward(module, label):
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
print("ETHERION CODE PREDICTOR COMPONENT TIMING")
print("=" * 60)

with TTSEngine() as engine:
    engine.load(MODEL_ID)

    predictor = engine._model.model.talker.code_predictor

    timed_method(predictor, "generate", "Predictor.generate")
    timed_forward(predictor.model, "Transformer.forward")
    timed_forward(
        predictor.small_to_mtp_projection,
        "Input projection",
    )

    for index, head in enumerate(predictor.lm_head):
        timed_forward(head, "LM head")

    torch.cuda.synchronize()
    start = time.perf_counter()

    output = engine.generate(TEXT, "etherion_male_02")

    torch.cuda.synchronize()
    wall_time = time.perf_counter() - start

    print("\n--- RESULTS ---")
    print("Wall time:", round(wall_time, 3), "sec")

    total_predictor = 0.0

    for label in [
        "Predictor.generate",
        "Transformer.forward",
        "Input projection",
        "LM head",
    ]:
        durations = [
            start_event.elapsed_time(end_event) / 1000
            for start_event, end_event in events[label]
        ]

        total = sum(durations)

        if label == "Predictor.generate":
            total_predictor = total

        print(f"\n{label}")
        print("  Calls:", counts[label])
        print("  Total GPU stream time:", round(total, 3), "sec")
        if durations:
            print("  Average per call:", round(total / len(durations), 5), "sec")

    measured_inner = sum(
        sum(
            start_event.elapsed_time(end_event) / 1000
            for start_event, end_event in events[label]
        )
        for label in [
            "Transformer.forward",
            "Input projection",
            "LM head",
        ]
    )

    print("\n--- ESTIMATE ---")
    print("Predictor.generate total:", round(total_predictor, 3), "sec")
    print("Measured inner components:", round(measured_inner, 3), "sec")
    print(
        "Remaining predictor time:",
        round(total_predictor - measured_inner, 3),
        "sec",
    )

    print("\nAudio:", output)
