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

TEST_TEXT = "Доброе утро. Я ETHERION. Система готова к работе. Чем я могу вам помочь?"

OUTPUT = DATA_DIR / "voices/cloned/etherion_clone_stable.wav"


def main():
    if not REF_AUDIO.is_file():
        raise FileNotFoundError(f"Reference audio not found: {REF_AUDIO}")

    print("========== ETHERION STABLE VOICE CLONE ==========")
    print(f"Model: {MODEL_ID}")
    print("Device: cuda:0")
    print("Dtype: float32")

    model = None

    try:
        model = Qwen3TTSModel.from_pretrained(
            MODEL_ID,
            device_map="cuda:0",
            dtype=torch.float32,
            attn_implementation="sdpa",
        )

        print("\nModel loaded successfully.")
        print("Starting stable generation...")

        start = time.perf_counter()

        with torch.inference_mode():
            wavs, sample_rate = model.generate_voice_clone(
                text=TEST_TEXT,
                language="Russian",
                ref_audio=str(REF_AUDIO),
                ref_text=REF_TEXT,
                # Generation parameters
                max_new_tokens=512,
                do_sample=False,
                subtalker_dosample=False,
            )

        elapsed = time.perf_counter() - start

        if not wavs or len(wavs[0]) == 0:
            raise RuntimeError("Model returned empty audio.")

        audio = np.asarray(wavs[0])

        if not np.isfinite(audio).all():
            raise RuntimeError("Generated audio contains invalid values.")

        duration = audio.size / sample_rate

        OUTPUT.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        sf.write(
            OUTPUT,
            audio,
            sample_rate,
            subtype="PCM_16",
        )

        print("\n========== GENERATION RESULT ==========")
        print(f"Generation time: {elapsed:.2f} sec")
        print(f"Sample rate: {sample_rate} Hz")
        print(f"Audio shape: {audio.shape}")
        print(f"Audio duration: {duration:.2f} sec")
        print(f"Min amplitude: {audio.min():.6f}")
        print(f"Max amplitude: {audio.max():.6f}")
        print(f"Output: {OUTPUT}")
        print(f"File size: {OUTPUT.stat().st_size:,} bytes")

        print("\nGeneration completed successfully.")

    finally:
        if model is not None:
            del model

        gc.collect()

        if torch.cuda.is_available():
            torch.cuda.empty_cache()

        print("GPU memory released.")


if __name__ == "__main__":
    main()
