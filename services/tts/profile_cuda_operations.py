import time
from pathlib import Path

import torch
from torch.profiler import profile, ProfilerActivity

from tts_engine import TTSEngine


MODEL_ID = "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"
TEXT = "Доброе утро. Я Эфирион. Все системы работают штатно."

TRACE_DIR = Path(r"D:\ETHERION-DATA\benchmarks")
TRACE_DIR.mkdir(parents=True, exist_ok=True)

TRACE_PATH = TRACE_DIR / "etherion_tts_trace.json"


print("=" * 60)
print("ETHERION TTS CUDA PROFILER")
print("=" * 60)
print("GPU:", torch.cuda.get_device_name(0))

with TTSEngine() as engine:
    # Загрузка модели вне профилирования
    engine.load(MODEL_ID)

    torch.cuda.synchronize()
    start = time.perf_counter()

    with profile(
        activities=[
            ProfilerActivity.CPU,
            ProfilerActivity.CUDA,
        ],
        record_shapes=False,
        profile_memory=False,
        with_stack=False,
    ) as prof:
        output = engine.generate(
            TEXT,
            "etherion_male_02",
        )

    torch.cuda.synchronize()
    elapsed = time.perf_counter() - start

    print("\n--- GENERATION ---")
    print("Total profiled time:", round(elapsed, 3), "sec")
    print("Audio:", output)

    print("\n--- TOP 20 CUDA OPERATIONS ---")
    print(
        prof.key_averages().table(
            sort_by="self_cuda_time_total",
            row_limit=20,
        )
    )

    print("\n--- TOP 15 CPU OPERATIONS ---")
    print(
        prof.key_averages().table(
            sort_by="self_cpu_time_total",
            row_limit=15,
        )
    )

    prof.export_chrome_trace(str(TRACE_PATH))

    print("\n--- TRACE ---")
    print("Saved:", TRACE_PATH)
    print("Size:", round(TRACE_PATH.stat().st_size / 1024 / 1024, 2), "MB")
