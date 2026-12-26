import time
import torch
from tts_engine import TTSEngine

MODEL_ID = "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"
TEXT = "Доброе утро. Я Эфирион. Все системы работают штатно."

counts = {
    "predictor_forward": 0,
    "transformer_forward": 0,
}

steps = []

def wrap_counter(obj, method_name, key, capture_step=False):
    original = getattr(obj, method_name)

    def wrapped(*args, **kwargs):
        counts[key] += 1

        if capture_step:
            step = kwargs.get("generation_steps")
            if step is not None and len(steps) < 20:
                steps.append(str(step))

        return original(*args, **kwargs)

    setattr(obj, method_name, wrapped)

print("=" * 55)
print("CODE PREDICTOR INTERNAL CALL COUNTER")
print("=" * 55)

with TTSEngine() as engine:
    engine.load(MODEL_ID)

    predictor = engine._model.model.talker.code_predictor

    wrap_counter(
        predictor,
        "forward",
        "predictor_forward",
        capture_step=True,
    )

    wrap_counter(
        predictor.model,
        "forward",
        "transformer_forward",
    )

    torch.cuda.synchronize()
    start = time.perf_counter()

    output = engine.generate(
        TEXT,
        "etherion_male_02",
    )

    torch.cuda.synchronize()
    elapsed = time.perf_counter() - start

    print("\n--- RESULTS ---")
    print("Predictor forward calls:", counts["predictor_forward"])
    print("Transformer forward calls:", counts["transformer_forward"])
    print("Observed generation_steps:", ", ".join(steps))
    print("Total generation:", round(elapsed, 3), "sec")

    if counts["predictor_forward"]:
        print(
            "Transformer calls per predictor call:",
            round(
                counts["transformer_forward"] /
                counts["predictor_forward"],
                2,
            ),
        )

    print("Audio:", output)
