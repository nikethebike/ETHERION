import torch
from tts_engine import TTSEngine

MODEL_ID = "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"

def show_config(title, config):
    print(f"\n--- {title} ---")
    if config is None:
        print("Not available")
        return

    fields = (
        "model_type",
        "hidden_size",
        "intermediate_size",
        "num_hidden_layers",
        "num_attention_heads",
        "num_key_value_heads",
        "head_dim",
        "max_position_embeddings",
        "use_cache",
        "sliding_window",
        "rope_theta",
        "torch_dtype",
    )

    for field in fields:
        value = getattr(config, field, None)
        if value is not None:
            print(f"{field}: {value}")

print("=" * 60)
print("ETHERION TTS MODEL ARCHITECTURE")
print("=" * 60)

with TTSEngine() as engine:
    engine.load(MODEL_ID)

    wrapper = engine._model
    core = wrapper.model

    print("\n--- MODEL TYPES ---")
    print("Wrapper:", type(wrapper))
    print("Core:", type(core))
    print("Core module:", type(core).__module__)

    show_config("MAIN CONFIG", getattr(core, "config", None))

    talker = getattr(core, "talker", None)

    print("\n--- TALKER ---")
    if talker is None:
        print("No direct 'talker' attribute.")
        print("Available core attributes:")
        print([x for x in dir(core) if not x.startswith("_")][:80])
    else:
        print("Type:", type(talker))
        print("Module:", type(talker).__module__)
        show_config("TALKER CONFIG", getattr(talker, "config", None))

        print("\nTalker generation-related attributes:")
        print([
            x for x in dir(talker)
            if any(k in x.lower() for k in (
                "cache", "attention", "layer", "generate", "embed"
            ))
        ])

    print("\n--- GENERATION CONFIG ---")
    generation_config = getattr(core, "generation_config", None)

    if generation_config is not None:
        for field in (
            "do_sample",
            "temperature",
            "top_k",
            "top_p",
            "max_new_tokens",
            "use_cache",
            "cache_implementation",
        ):
            print(f"{field}: {getattr(generation_config, field, None)}")
    else:
        print("Not available")

    print("\n--- CUDA ---")
    print("GPU:", torch.cuda.get_device_name(0))
    print("PyTorch:", torch.__version__)
    print("CUDA:", torch.version.cuda)
    print("SDPA available:", hasattr(torch.nn.functional, "scaled_dot_product_attention"))

print("\nInspection complete.")
