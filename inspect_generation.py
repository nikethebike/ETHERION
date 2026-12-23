import inspect
from qwen_tts import Qwen3TTSModel

methods = [
    "_merge_generate_kwargs",
    "generate_voice_design",
]

for name in methods:
    method = getattr(Qwen3TTSModel, name)

    print("\n" + "=" * 70)
    print(f"METHOD: {name}")
    print("=" * 70)

    try:
        print(inspect.getsource(method))
    except (OSError, TypeError) as exc:
        print(f"Source unavailable: {exc}")
