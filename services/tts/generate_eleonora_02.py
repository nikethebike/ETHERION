import gc
import torch
import soundfile as sf
from pathlib import Path
from qwen_tts import Qwen3TTSModel

MODEL_ID = "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"
OUTPUT = Path(r"D:\ETHERION-DATA\voices\design\eleonora_female_02.wav")

TEXT = (
    "Доброе утро. Меня зовут Элеонора. "
    "Я готова помочь вам с вашими задачами. "
    "Давайте начнём."
)

INSTRUCT = """
A mature adult female voice, approximately 38 years old.
Native Russian speaker with precise, natural Russian pronunciation.
Low-medium pitch, rich, deep, velvety vocal timbre.
Elegant, sophisticated and intellectually confident.
Calm, composed and authoritative speaking manner.
Natural human conversational delivery.
Subtle emotional expression with restrained intonation.
Measured speech rhythm with realistic pauses.
Warm but not sweet, never childish or overly friendly.
Sounds like a mature, intelligent personal AI assistant.
Avoid anime voice acting, kawaii style, exaggerated sweetness,
high-pitched tones, breathy childish delivery and robotic speech.
"""

def main():
    print("Loading Qwen3-TTS VoiceDesign...")
    model = Qwen3TTSModel.from_pretrained(
        MODEL_ID,
        device_map="cuda:0",
        dtype=torch.float16,
        attn_implementation="sdpa",
    )

    print("Generating Eleonora Female 02...")
    wavs, sample_rate = model.generate_voice_design(
        text=TEXT,
        language="Russian",
        instruct=INSTRUCT,
    )

    sf.write(OUTPUT, wavs[0], sample_rate)

    print("\nGeneration completed!")
    print(f"File: {OUTPUT}")
    print(f"Sample rate: {sample_rate} Hz")
    print(f"Duration: {len(wavs[0]) / sample_rate:.2f} sec")

    del model
    gc.collect()
    torch.cuda.empty_cache()
    print("GPU memory released.")

if __name__ == "__main__":
    main()
