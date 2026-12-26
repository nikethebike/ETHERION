import time
import torch
from tts_engine import TTSEngine

MODEL_ID = "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"
TEXT = "Доброе утро. Я Эфирион. Все системы работают штатно."

stats = {}

def sync_cuda():
    if torch.cuda.is_available():
        torch.cuda.synchronize()

def instrument(obj, method_name, label):
    original = getattr(obj, method_name)
    stats[label] = {"calls": 0, "seconds": 0.0}

    def wrapped(*args, **kwargs):
        sync_cuda()
        start = time.perf_counter()

        result = original(*args, **kwargs)

        sync_cuda()
        stats[label]["seconds"] += time.perf_counter() - start
        stats[label]["calls"] += 1
        return result

    setattr(obj, method_name, wrapped)

print("=" * 55)
print("ETHERION TALKER / CODE PREDICTOR PROFILER")
print("=" * 55)

with TTSEngine() as engine:
    engine.load(MODEL_ID)

    core = engine._model.model
    talker = core.talker

    print("Code groups:", talker.config.num_code_groups)
    print("Talker layers:", talker.config.num_hidden_layers)

    instrument(
        talker.model,
        "forward",
        "Main Transformer forward",
    )

    instrument(
        talker.code_predictor,
        "generate",
        "Code Predictor generate",
    )

    print("\nGenerating...")
    sync_cuda()
    total_start = time.perf_counter()

    output = engine.generate(
        TEXT,
        "etherion_male_02",
    )

    sync_cuda()
    total = time.perf_counter() - total_start

    print("\n--- RESULTS ---")
    for label, data in stats.items():
        print(f"\n{label}")
        print(f"  Calls: {data['calls']}")
        print(f"  Total: {data['seconds']:.3f} sec")

    print("\nTotal generation:", round(total, 3), "sec")
    print("Audio:", output)
