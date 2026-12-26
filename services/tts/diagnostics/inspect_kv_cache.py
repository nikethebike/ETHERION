import inspect
import time
import torch

from tts_engine import TTSEngine

MODEL_ID = "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"
TEXT = "Доброе утро. Я Эфирион. Все системы работают штатно."


def tensor_info(value):
    if torch.is_tensor(value):
        return {
            "shape": tuple(value.shape),
            "dtype": str(value.dtype),
            "device": str(value.device),
        }
    return None


def cache_info(cache):
    if cache is None:
        return {"type": None}

    result = {"type": type(cache).__name__}

    get_length = getattr(cache, "get_seq_length", None)
    if callable(get_length):
        try:
            result["seq_length"] = get_length()
        except Exception as exc:
            result["seq_length_error"] = str(exc)

    layers = getattr(cache, "layers", None)

    if layers:
        result["layers_count"] = len(layers)
        layer = layers[0]

        for attr in ("keys", "values"):
            value = getattr(layer, attr, None)
            info = tensor_info(value)
            if info:
                result[f"first_layer_{attr}"] = info

    elif isinstance(cache, (tuple, list)):
        result["legacy_layers_count"] = len(cache)

        if cache:
            first = cache[0]
            if isinstance(first, (tuple, list)):
                result["first_layer"] = [
                    tensor_info(item) for item in first
                ]

    return result


print("=" * 60)
print("ETHERION CODE PREDICTOR KV-CACHE INSPECTION")
print("=" * 60)

with TTSEngine() as engine:
    engine.load(MODEL_ID)

    predictor = engine._model.model.talker.code_predictor
    model = predictor.model

    print("\n--- CONFIGURATION ---")
    print("Predictor class:", type(predictor).__name__)
    print("Model class:", type(model).__name__)
    print("Model use_cache:", getattr(model.config, "use_cache", None))
    print(
        "Generation use_cache:",
        getattr(getattr(predictor, "generation_config", None),
                "use_cache", None)
    )

    print("\n--- FORWARD SIGNATURE ---")
    print(inspect.signature(model.forward))

    original_forward = model.forward
    signature = inspect.signature(original_forward)

    records = []

    def wrapped_forward(*args, **kwargs):
        bound = signature.bind_partial(*args, **kwargs)
        arguments = bound.arguments

        past = arguments.get("past_key_values")
        embeds = arguments.get("inputs_embeds")
        input_ids = arguments.get("input_ids")

        before = cache_info(past)

        result = original_forward(*args, **kwargs)

        returned_cache = getattr(result, "past_key_values", None)
        after = cache_info(returned_cache)

        records.append({
            "call": len(records) + 1,
            "input_embeds": tensor_info(embeds),
            "input_ids": tensor_info(input_ids),
            "past_before": before,
            "past_after": after,
            "cache_position": tensor_info(
                arguments.get("cache_position")
            ),
        })

        return result

    model.forward = wrapped_forward

    try:
        print("\n--- GENERATION ---")
        start = time.perf_counter()

        output = engine.generate(TEXT, "etherion_male_02")

        torch.cuda.synchronize()
        elapsed = time.perf_counter() - start

    finally:
        model.forward = original_forward

    print("\n--- SUMMARY ---")
    print("Generation time:", round(elapsed, 3), "sec")
    print("Forward calls:", len(records))

    if records:
        indexes = sorted(set([
            0,
            1,
            2,
            len(records) // 2,
            len(records) - 3,
            len(records) - 2,
            len(records) - 1,
        ]))

        print("\n--- SELECTED FORWARD CALLS ---")

        for index in indexes:
            if 0 <= index < len(records):
                print("\nCall:", records[index]["call"])
                print("Input embeds:", records[index]["input_embeds"])
                print("Input IDs:", records[index]["input_ids"])
                print("Past before:", records[index]["past_before"])
                print("Past after:", records[index]["past_after"])
                print("Cache position:", records[index]["cache_position"])

        cached = sum(
            1 for record in records
            if record["past_before"]["type"] is not None
        )

        print("\n--- CACHE STATISTICS ---")
        print("Calls with past_key_values:", cached)
        print("Calls without past_key_values:", len(records) - cached)

    print("\nKV-cache inspection complete.")
