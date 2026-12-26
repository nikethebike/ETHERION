import inspect
from qwen_tts.core.models.modeling_qwen3_tts import (
    Qwen3TTSForConditionalGeneration,
    Qwen3TTSTalkerForConditionalGeneration,
)

def show_section(cls, method_name, start=0, end=None):
    method = getattr(cls, method_name, None)
    if method is None:
        print(f"\n{method_name}: NOT FOUND")
        return

    lines = inspect.getsource(method).splitlines()
    print(f"\n--- {cls.__name__}.{method_name} ---")

    selected = lines[start:end]
    for i, line in enumerate(selected, start=start + 1):
        print(f"{i:4}: {line}")

show_section(
    Qwen3TTSForConditionalGeneration,
    "generate",
    235,
    310,
)

show_section(
    Qwen3TTSTalkerForConditionalGeneration,
    "forward",
    0,
    180,
)

show_section(
    Qwen3TTSTalkerForConditionalGeneration,
    "prepare_inputs_for_generation",
    0,
    120,
)
