import inspect
import torch

from tts_engine import TTSEngine

print("=" * 60)
print("ETHERION RMSNORM INSPECTION")
print("=" * 60)

with TTSEngine() as engine:
    engine.load("Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign")

    predictor = engine._model.model.talker.code_predictor
    attention = predictor.model.layers[0].self_attn

    for name in ("q_norm", "k_norm"):
        module = getattr(attention, name)

        print(f"\n--- {name} ---")
        print("Class:", type(module))
        print("Weight shape:", tuple(module.weight.shape))
        print("Weight dtype:", module.weight.dtype)
        print("Weight device:", module.weight.device)

        print("\nForward implementation:")
        print(inspect.getsource(type(module).forward))

        print("\nModule configuration:")
        print(module)

    print("\n--- PYTORCH RMS NORM SUPPORT ---")
    print("torch:", torch.__version__)
    print("CUDA:", torch.version.cuda)
    print("F.rms_norm available:", hasattr(torch.nn.functional, "rms_norm"))
