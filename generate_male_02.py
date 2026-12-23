import torch
import soundfile as sf
from pathlib import Path
from qwen_tts import Qwen3TTSModel

output = Path(r"D:\ETHERION-DATA\voices\design\etherion_male_02.wav")

text = (
    "Доброе утро. Я Эфирион. "
    "Все системы работают штатно. "
    "Я готов приступить к работе."
)

instruct = """
A sophisticated adult male voice, approximately 40 years old.
Deep, rich, smooth and resonant voice.
Native Russian speaker with clear, standard Russian pronunciation.
Calm, composed, intelligent and quietly confident personality.
Natural conversational delivery with subtle warmth and restrained emotion.
Precise articulation, elegant pacing and controlled intonation.
Understated, professional and reassuring.
No excessive enthusiasm, no cheerful announcer style,
no theatrical performance, no robotic monotony.
Sounds like an advanced personal AI assistant.
"""

print("Loading Qwen3-TTS VoiceDesign...")
print("GPU:", torch.cuda.get_device_name(0))

model = Qwen3TTSModel.from_pretrained(
    "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign",
    device_map="cuda:0",
    dtype=torch.float16,
    attn_implementation="sdpa",
)

print("Generating ETHERION Male 02...")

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
