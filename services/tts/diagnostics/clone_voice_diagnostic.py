import gc
import time
from tts_paths import DATA_DIR

import numpy as np
import soundfile as sf
import torch
from qwen_tts import Qwen3TTSModel

MODEL_ID = "Qwen/Qwen3-TTS-12Hz-0.6B-Base"

REF_AUDIO = DATA_DIR / "voices/sourse/sample_24k.wav"

REF_TEXT = (
    "Антон Ванко был Советским Физиком бежавшим в сша в 1963 году, "
    "однако, уже в 67-ом году он был обвинён в шпионаже и депортирован"
)

TEST_TEXT = "Доброе утро. Я ETHERION. Система готова к работе."

OUTPUT = DATA_DIR / "voices/cloned/etherion_clone_diagnostic.wav"

def main():
    if not REF_AUDIO.exists():
        raise FileNotFoundError(REF_AUDIO)

    print("Loading Qwen3-TTS Base 0.6B in FP32...")

    model = Qwen3TTSModel.from_pretrained(
        MODEL_ID,
        device_map="cuda:0",
        dtype=torch.float32,
        attn_implementation="sdpa",
    )

    print("Model loaded.")
    print("Generating with max_new_tokens=256...")

    start = time.perf_counter()

    wavs, sample_rate = model.generate_voice_clone(
        text=TEST_TEXT,
        language="Russian",
        ref_audio=str(REF_AUDIO),
        ref_text=REF_TEXT,
        max_new_tokens=256,
    )

    elapsed = time.perf_counter() - start

    audio = np.asarray(wavs[0])

    print("\n========== GENERATION RESULT ==========")
    print(f"Generation time: {elapsed:.2f} sec")
    print(f"Sample rate: {sample_rate}")
    print(f"Array shape: {audio.shape}")
    print(f"Array dtype: {audio.dtype}")
    print(f"Samples: {audio.size}")
    print(f"Duration: {audio.size / sample_rate:.2f} sec")
    print(f"Min amplitude: {audio.min():.6f}")
    print(f"Max amplitude: {audio.max():.6f}")
    print(f"Finite values: {np.isfinite(audio).all()}")

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    sf.write(OUTPUT, audio, sample_rate)

    print(f"Saved: {OUTPUT}")
    print(f"File info: {sf.info(str(OUTPUT))}")

    del model
    gc.collect()
    torch.cuda.empty_cache()

    print("GPU memory released.")

if __name__ == "__main__":
    main()
