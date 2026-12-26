import inspect
from qwen_tts import Qwen3TTSModel

source = inspect.getsource(Qwen3TTSModel.generate_voice_design)
lines = source.splitlines()

print("--- VOICE DESIGN CALL ---")
for i, line in enumerate(lines):
    if "self.model.generate" in line:
        for j in range(max(0, i - 5), min(len(lines), i + 12)):
            print(f"{j + 1:4}: {lines[j]}")

from qwen_tts.core.models.modeling_qwen3_tts import (
    Qwen3TTSForConditionalGeneration
)

source = inspect.getsource(Qwen3TTSForConditionalGeneration.generate)
lines = source.splitlines()

print("\n--- TALKER GENERATE AND HIDDEN STATES ---")
matches = [
    i for i, line in enumerate(lines)
    if any(term in line for term in (
        "talker.generate",
        "output_hidden_states",
        "return_dict_in_generate",
        "hidden_states",
    ))
]

shown = set()
for i in matches:
    for j in range(max(0, i - 4), min(len(lines), i + 7)):
        if j not in shown:
            print(f"{j + 1:4}: {lines[j]}")
            shown.add(j)
    print("...")
