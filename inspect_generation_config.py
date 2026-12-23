import inspect
from tts_engine import TTSEngine

MODEL_ID = "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"

def show(name, obj):
    print(f"\n--- {name} ---")
    if obj is None:
        print("Not available")
        return

    for key in (
        "max_new_tokens",
        "max_length",
        "use_cache",
        "cache_implementation",
        "do_sample",
        "temperature",
        "top_k",
        "top_p",
        "_attn_implementation",
        "attn_implementation",
    ):
        value = getattr(obj, key, None)
        if value is not None:
            print(f"{key}: {value}")

with TTSEngine() as engine:
    engine.load(MODEL_ID)

    core = engine._model.model
    talker = core.talker

    show("CORE CONFIG", core.config)
    show("TALKER CONFIG", talker.config)
    show("CORE GENERATION CONFIG", core.generation_config)
    show("TALKER GENERATION CONFIG", getattr(talker, "generation_config", None))

    print("\n--- GENERATION SIGNATURES ---")
    for name, method in (
        ("core.generate", core.generate),
        ("talker.generate", talker.generate),
    ):
        print(name, inspect.signature(method))
        print("Defined in:", inspect.getfile(method))

    print("\n--- CORE GENERATE SOURCE ---")
    try:
        source, line = inspect.getsourcelines(core.generate)
        print(f"Starting line: {line}")
        print("".join(source[:100]))
    except Exception as exc:
        print("Source unavailable:", exc)

    print("\n--- GENERATION KWARGS MERGER ---")
    method = engine._model._merge_generate_kwargs
    print(inspect.signature(method))
    print(inspect.getsource(method))

print("\nInspection complete.")
