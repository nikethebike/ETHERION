import time
import torch
import torch.nn.functional as F

from tts_engine import TTSEngine

MODEL_ID = "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"
TEXT = "Доброе утро. Я Эфирион. Все системы работают штатно."

WARMUP = 300
ITERATIONS = 3000
REPEATS = 5


def original_rms_norm(x, weight, eps):
    input_dtype = x.dtype
    x = x.to(torch.float32)
    variance = x.pow(2).mean(-1, keepdim=True)
    x = x * torch.rsqrt(variance + eps)
    return weight * x.to(input_dtype)


def benchmark(fn, x):
    for _ in range(WARMUP):
        fn()

    torch.cuda.synchronize()

    timings = []

    for _ in range(REPEATS):
        start = torch.cuda.Event(enable_timing=True)
        end = torch.cuda.Event(enable_timing=True)

        start.record()

        for _ in range(ITERATIONS):
            fn()

        end.record()
        torch.cuda.synchronize()

        timings.append(start.elapsed_time(end) / ITERATIONS)

    return sorted(timings)[len(timings) // 2]


print("=" * 60)
print("ETHERION RMSNORM BENCHMARK")
print("=" * 60)

with TTSEngine() as engine:
    engine.load(MODEL_ID)

    attention = engine._model.model.talker.code_predictor.model.layers[0].self_attn
    module = attention.q_norm

    captured = []

    def capture_input(mod, args):
        if not captured:
            captured.append(args[0].detach())

    hook = module.register_forward_pre_hook(capture_input)

    print("\nRunning one real generation to capture input shape...")
    engine.generate(TEXT, "etherion_male_02")

    hook.remove()

    if not captured:
        raise RuntimeError("Could not capture RMSNorm input")

    with torch.inference_mode(False):
        x = captured[0].clone()
    weight = module.weight
    eps = module.variance_epsilon

    print("\n--- REAL INPUT ---")
    print("Shape:", tuple(x.shape))
    print("Dtype:", x.dtype)
    print("Device:", x.device)
    print("Normalized dimension:", x.shape[-1])

    original = lambda: original_rms_norm(x, weight, eps)
    native = lambda: F.rms_norm(
        x,
        normalized_shape=(x.shape[-1],),
        weight=weight,
        eps=eps,
    )

    with torch.inference_mode():
        y_original = original()
        y_native = native()

    torch.cuda.synchronize()

    difference = (y_original.float() - y_native.float()).abs()

    print("\n--- NUMERICAL ACCURACY ---")
    print("Max absolute difference:", difference.max().item())
    print("Mean absolute difference:", difference.mean().item())
    print("All close:", torch.allclose(
        y_original,
        y_native,
        atol=1e-3,
        rtol=1e-3,
    ))

    print("\n--- PERFORMANCE ---")

    with torch.inference_mode():
        original_ms = benchmark(original, x)
        native_ms = benchmark(native, x)

    print(f"Original: {original_ms * 1000:.2f} us")
    print(f"Native:   {native_ms * 1000:.2f} us")

    speedup = original_ms / native_ms

    print(f"Speedup:  {speedup:.3f}x")
    print(f"Change:   {(speedup - 1) * 100:.1f}%")

    print("\nBenchmark complete.")
