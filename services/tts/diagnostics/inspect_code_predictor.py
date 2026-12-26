import inspect
from qwen_tts import Qwen3TTSModel

MODEL_ID = "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"

model = Qwen3TTSModel.from_pretrained(
    MODEL_ID,
    device_map="cuda:0",
    dtype="float16",
    attn_implementation="sdpa",
)

talker = model.model.talker
predictor = talker.code_predictor

print("\n--- CODE PREDICTOR TYPE ---")
print(type(predictor))
print("Config:", getattr(predictor, "config", None))

print("\n--- CONFIG ATTRIBUTES ---")
config = getattr(predictor, "config", None)

if config is not None:
    for key, value in vars(config).items():
        if not key.startswith("_"):
            print(f"{key}: {value}")

print("\n--- MODULE TREE ---")
for name, module in predictor.named_children():
    print(f"{name}: {type(module)}")

print("\n--- LINEAR / ATTENTION MODULES ---")
for name, module in predictor.named_modules():
    cls = type(module).__name__
    if any(x in cls.lower() for x in ("attention", "decoder", "layer")):
        print(f"{name}: {cls}")

print("\n--- GENERATE SOURCE ---")
try:
    source = inspect.getsource(type(predictor).generate)
    for i, line in enumerate(source.splitlines()[:100], 1):
        print(f"{i:4}: {line}")
except Exception as exc:
    print("Could not inspect generate:", exc)

print("\n--- FORWARD SOURCE ---")
try:
    source = inspect.getsource(type(predictor).forward)
    for i, line in enumerate(source.splitlines()[:100], 1):
        print(f"{i:4}: {line}")
except Exception as exc:
    print("Could not inspect forward:", exc)

del model
print("\nInspection complete.")
