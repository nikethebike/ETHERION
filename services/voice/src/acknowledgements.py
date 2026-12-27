"""Short wake replies, cached locally for the selected reference voice."""

import hashlib
import json
import wave
from pathlib import Path
from tempfile import TemporaryDirectory

from services.tts.tts_paths import DATA_DIR

from .tts_synthesizer import DEFAULT_PROFILE_ID, QwenSpeechSynthesizer, TTSSynthesisError
from .voice_types import AudioBuffer


FAREWELL = "Всегда к вашим услугам, сэр."
PHRASES = ("Да, сэр.", "Да, господин.", "Слушаю вас, сэр.", "К вашим услугам, сэр.")


def cache_directory() -> Path:
    profile = Path(__file__).resolve().parents[2] / "tts" / "profiles" / f"{DEFAULT_PROFILE_ID}.json"
    settings = profile.read_bytes()
    reference = DATA_DIR / json.loads(settings)["audio_path"]
    digest = hashlib.sha256(settings)
    digest.update(reference.read_bytes())
    return DATA_DIR / "cache" / "wake" / digest.hexdigest()


def save_clip(path: Path, audio: AudioBuffer) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=path.parent) as tmp:
        staging = Path(tmp) / "clip.wav"
        with wave.open(str(staging), "wb") as wav:
            wav.setparams((1, 2, 16000, 0, "NONE", ""))
            wav.writeframes(audio.data)
        staging.replace(path)


async def prepare_acknowledgements(
    synth: QwenSpeechSynthesizer, phrases: tuple[str, ...] = PHRASES
) -> list[AudioBuffer]:
    directory = cache_directory() if synth.profile_id == DEFAULT_PROFILE_ID else None
    clips = []
    for phrase in phrases:
        if directory is not None:
            path = directory / (phrase.rstrip(".") + ".wav")
            if path.is_file():
                try:
                    clips.append(synth.read_audio(path))
                    continue
                except TTSSynthesisError:
                    pass
        audio = await synth.synthesize(phrase)
        if directory is not None:
            try:
                save_clip(path, audio)
            except OSError:
                # A read-only cache must not prevent playback.
                pass
        clips.append(audio)
    return clips
