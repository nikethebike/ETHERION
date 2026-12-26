import gc
import torch
import soundfile as sf
from pathlib import Path
from qwen_tts import Qwen3TTSModel

output = Path(r"D:\ETHERION-DATA\voices\design\etherion_male_03.wav")
output.parent.mkdir(parents=True, exist_ok=True)

text = (
    "Доброе утро. Я Эфирион. "
    "Все системы работают штатно. "
    "Я готов приступить к работе. "
    "Если потребуется помощь, я предложу решение."
)

instruct = """
A mature, sophisticated male voice with a deep, warm,
smooth and naturally resonant timbre.

Native Russian speaker with excellent Russian pronunciation.
Highly natural human conversational speech.
Fluid phrasing with subtle pitch variation and expressive
sentence intonation.

Natural breathing rhythm, connected words,
organic pauses and nuanced emphasis on important words.

Calm, intelligent, composed and quietly confident.
Warm but restrained, never overly cheerful.

Speak as an articulate personal AI assistant
having a natural conversation, not reading a script.

Avoid robotic rhythm, flat intonation, artificial pauses,
exaggerated pronunciation and theatrical delivery.
"""

print("Loading Qwen3-TTS VoiceDesign...")

model = Qwen3TTSModel.from_pretrained(
    "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign",
    device_map="cuda:0",
    dtype=torch.float16,
    attn_implementation="sdpa",
)

print("Generating ETHERION Male 03...")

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
