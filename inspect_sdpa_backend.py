import time
import torch
import torch.nn.functional as F

from tts_engine import TTSEngine

MODEL_ID = "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"
TEXT = "Доброе утро. Я Эфирион. Все системы работают штатно."

calls = 0
events = []
patched = []


def make_wrapper(original):
    def wrapped(*args, **kwargs):
        global calls

        calls += 1
        start = torch.cuda.Event(enable_timing=True)
        end = torch.cuda.Event(enable_timing=True)

        start.record()
        result = original(*args, **kwargs)
        end.record()

        events.append((start, end))
        return result

    return wrapped


print("=" * 60)
print("ETHERION SDPA BACKEND INSPECTION")
print("=" * 60)

with TTSEngine() as engine:
    engine.load(MODEL_ID)

    predictor = engine._model.model.talker.code_predictor
    attention = predictor.model.layers[0].self_attn

    print("\n--- CONFIGURATION ---")
    print("Attention class:", type(attention).__name__)
    print("Attention implementation:",
          getattr(attention, "_attn_implementation", "not exposed"))
    print("Model config implementation:",
          getattr(predictor.config, "_attn_implementation", "not exposed"))

    print("\n--- CUDA BACKEND FLAGS ---")
    print("Flash SDPA enabled:", torch.backends.cuda.flash_sdp_enabled())
    print("Memory-efficient SDPA enabled:",
          torch.backends.cuda.mem_efficient_sdp_enabled())
    print("Math SDPA enabled:", torch.backends.cuda.math_sdp_enabled())

    # Patch SDPA references used by the attention implementation.
    targets = [
        (F, "scaled_dot_product_attention"),
    ]

    forward_globals = type(attention).forward.__globals__

    if "scaled_dot_product_attention" in forward_globals:
        targets.append(
            (forward_globals, "scaled_dot_product_attention")
        )

    seen = set()

    for owner, name in targets:
        original = owner[name] if isinstance(owner, dict) else getattr(owner, name)

        if id(original) in seen:
            continue

        seen.add(id(original))
        wrapper = make_wrapper(original)

        if isinstance(owner, dict):
            owner[name] = wrapper
        else:
            setattr(owner, name, wrapper)

        patched.append((owner, name, original))

    print("\nPatched SDPA references:", len(patched))

    torch.cuda.synchronize()
    start = time.perf_counter()

    output = engine.generate(TEXT, "etherion_male_02")

    torch.cuda.synchronize()
    elapsed = time.perf_counter() - start

    sdpa_time = sum(
        begin.elapsed_time(end) / 1000
        for begin, end in events
    )

    print("\n--- RESULTS ---")
    print("Generation wall time:", round(elapsed, 3), "sec")
    print("SDPA calls:", calls)
    print("SDPA GPU stream time:", round(sdpa_time, 3), "sec")

    if calls:
        print("Average SDPA call:",
              round(sdpa_time / calls, 6), "sec")

    print("\nAudio:", output)
