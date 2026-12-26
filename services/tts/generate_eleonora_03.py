import gc
import torch
import soundfile as sf
from pathlib import Path
from qwen_tts import Qwen3TTSModel

MODEL_ID = "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"
OUTPUT = Path(r"D:\ETHERION-DATA\voices\design\eleonora_female_03.wav")

TEXT = (
    "Доброе утро. Система готова к работе. "
    "Я проанализировала поступившие данные. "
    "У нас есть несколько вариантов решения. "
    "Рекомендую начать с наиболее эффективного."
)

INSTRUCT = """
A highly sophisticated female AI assistant voice.
Mature woman, approximately 35 to 42 years old.
Native Russian speaker with impeccable standard Russian pronunciation.
Medium-low feminine pitch, naturally rich and refined timbre.
Exceptionally articulate, precise and intelligent.
Calm, confident, composed and professionally authoritative.
Speaks with the restrained elegance of an advanced executive AI assistant.
Natural conversational intonation, subtle pitch variation.
Measured but fluid delivery, with deliberate natural pauses.
Emotionally controlled, observant and quietly confident.
Warmth is subtle and understated, never sweet or affectionate.
Sounds intelligent, capable, analytical and trustworthy.
Communicates like a highly advanced personal AI system,
not like a human entertainer or a voice actress.
Avoid anime voice acting, kawaii mannerisms, childishness,
excessive friendliness, flirtation, exaggerated emotions,
theatrical narration, breathy delivery and robotic monotony.
"""

def main():
    print("Loading Qwen3-TTS VoiceDesign...")
    model = Qwen3TTSModel.from_pretrained(
        MODEL_ID,
        device_map="cuda:0",
        dtype=torch.float16,
        attn_implementation="sdpa",
    )

    print("Generating Eleonora Female 03...")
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
