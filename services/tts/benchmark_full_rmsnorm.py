import time
import types
import soundfile as sf
import torch
import torch.nn.functional as F

from tts_engine import TTSEngine

MODEL_ID = "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"
TEXT = "Доброе утро. Я Эфирион. Все системы работают штатно."

SEED = 12345


def optimized_forward(self, hidden_states):
    return F.rms_norm(
        hidden_states,
        normalized_shape=(hidden_states.shape[-1],),
        weight=self.weight,
        eps=self.variance_epsilon,
    )


def run_generation(engine, label):
    torch.manual_seed(SEED)
    torch.cuda.manual_seed_all(SEED)

    torch.cuda.synchronize()
    start = time.perf_counter()

    output = engine.generate(TEXT, "etherion_male_02")

    torch.cuda.synchronize()
    elapsed = time.perf_counter() - start

    info = sf.info(str(output))

    print(f"\n--- {label} ---")
    print(f"Time: {elapsed:.3f} sec")
    print(f"Audio duration: {info.duration:.3f} sec")
    print(f"File size: {info.frames * info.channels * info.subtype_info.__len__() if False else info.frames} frames")
    print(f"Output: {output}")

    return elapsed, info.duration


print("=" * 60)
print("ETHERION FULL GENERATION RMSNORM TEST")
print("=" * 60)

with TTSEngine() as engine:
    engine.load(MODEL_ID)

    predictor = engine._model.model.talker.code_predictor
    modules = []

    for layer_index, layer in enumerate(predictor.model.layers):
        for name in ("q_norm", "k_norm"):
            module = getattr(layer.self_attn, name)
            original = module.forward

            modules.append((module, original))

    print("RMSNorm modules found:", len(modules))

    baseline_time, baseline_duration = run_generation(
        engine,
        "ORIGINAL IMPLEMENTATION",
    )

    for module, _ in modules:
        module.forward = types.MethodType(
            optimized_forward,
            module,
        )

    print("\nOptimized RMSNorm enabled.")

    optimized_time, optimized_duration = run_generation(
        engine,
        "NATIVE PYTORCH RMSNORM",
    )

    for module, original in modules:
        module.forward = original

    print("\n" + "=" * 60)
    print("COMPARISON")
    print("=" * 60)

    print(f"Original:   {baseline_time:.3f} sec")
    print(f"Optimized:  {optimized_time:.3f} sec")
    print(f"Difference: {baseline_time - optimized_time:.3f} sec")
    print(f"Speedup:    {baseline_time / optimized_time:.3f}x")

    print(f"\nOriginal audio:  {baseline_duration:.3f} sec")
    print(f"Optimized audio: {optimized_duration:.3f} sec")

    print("\nOriginal RMSNorm restored.")
