import gc
import torch
import soundfile as sf
from pathlib import Path
from qwen_tts import Qwen3TTSModel

output = Path(
    r"D:\ETHERION-DATA\voices\design\eleonora_female_01.wav"
)
output.parent.mkdir(parents=True, exist_ok=True)

text = (
    "Доброе утро. Меня зовут Элеонора. "
    "Я готова помочь вам с вашими задачами. "
    "Давайте начнём."
)

instruct = """
A sophisticated adult female voice, approximately 32 years old.
Native Russian speaker with excellent standard Russian pronunciation.
Warm, smooth, naturally expressive feminine voice.
Medium pitch, slightly deep and elegant vocal tone.
Intelligent, composed, articulate and quietly confident personality.
Natural human conversational speech with fluid phrasing.
Subtle pitch variation, expressive but restrained intonation.
Natural pauses, connected words and realistic speech rhythm.
Friendly and reassuring, with understated warmth.
Professional, refined and emotionally balanced.
Avoid robotic rhythm, flat intonation, excessive cheerfulness,
high-pitched childish tone and theatrical delivery.
Sounds like an intelligent advanced personal AI assistant.
"""

print("Loading Qwen3-TTS VoiceDesign...")
print("GPU:", torch.cuda.get_device_name(0))

model = Qwen3TTSModel.from_pretrained(
    "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign",
    device_map="cuda:0",
    dtype=torch.float16,
    attn_implementation="sdpa",
)

print("Generating ELEONORA Female 01...")

wavs, sample_rate = model.generate_voice_design(
    text=text,
    instruct=instruct,
    language="Russian",
)

sf.write(str(output), wavs[0], sample_rate)

print("\nGeneration completed!")
print("File:", output)
print("Duration:", round(len(wavs[0]) / sample_rate, 2), "sec")
print("Sample rate:", sample_rate)
print("Size:", round(output.stat().st_size / 1024, 1), "KB")

del model
gc.collect()
torch.cuda.empty_cache()

print("GPU memory released.")
