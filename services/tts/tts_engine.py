from __future__ import annotations

import argparse
import gc
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

import soundfile as sf
import torch
from qwen_tts import Qwen3TTSModel

from voice_profiles import load_profiles, VoiceProfileError


DEFAULT_OUTPUT_DIR = Path(
    os.environ.get(
        "ETHERION_TTS_OUTPUT_DIR",
        r"D:\ETHERION-DATA\voices\generated",
    )
)


class TTSEngineError(RuntimeError):
    pass


class TTSEngine:
    def __init__(
        self,
        output_dir: Path = DEFAULT_OUTPUT_DIR,
        device_map: str = "cuda:0",
    ) -> None:
        self.output_dir = Path(output_dir)
        self.device_map = device_map
        self._model: Qwen3TTSModel | None = None
        self._model_id: str | None = None
        self._profiles = load_profiles()

    @property
    def loaded(self) -> bool:
        return self._model is not None

    def load(self, model_id: str) -> None:
        if self._model is not None and self._model_id == model_id:
            return

        if not torch.cuda.is_available() and self.device_map.startswith("cuda"):
            raise TTSEngineError(
                "CUDA is unavailable. Check the PyTorch CUDA installation."
            )

        if self._model is not None:
            self.close()

        print(f"Loading VoiceDesign model: {model_id}")
        print(f"Device: {self.device_map}")

        try:
            self._model = Qwen3TTSModel.from_pretrained(
                model_id,
                device_map=self.device_map,
                dtype=torch.float16,
                attn_implementation="sdpa",
            )
            self._model_id = model_id
        except Exception as exc:
            self._model = None
            self._model_id = None
            raise TTSEngineError(
                f"Could not load model '{model_id}': {exc}"
            ) from exc

        print("Model loaded successfully.")

    def generate(self, text: str, profile_id: str) -> Path:
        text = text.strip() if isinstance(text, str) else ""

        if not text:
            raise TTSEngineError("Text must not be empty.")

        if len(text) > 5000:
            raise TTSEngineError("Text is too long. Maximum: 5000 characters.")

        try:
            profile = self._profiles[profile_id]
        except KeyError as exc:
            available = ", ".join(sorted(self._profiles))
            raise TTSEngineError(
                f"Unknown profile '{profile_id}'. Available: {available}"
            ) from exc

        self.load(profile.model)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        print(f"Voice: {profile.name} ({profile.profile_id})")
        print("Generating speech...")

        try:
            with torch.inference_mode():
                wavs, sample_rate = self._model.generate_voice_design(
                    text=text,
                    instruct=profile.voice_description,
                    language=profile.language,
                )

            if not wavs or len(wavs[0]) == 0:
                raise TTSEngineError("The model returned empty audio.")

            if not isinstance(sample_rate, int) or sample_rate <= 0:
                raise TTSEngineError(
                    f"Invalid sample rate returned by model: {sample_rate}"
                )

            timestamp = datetime.now(timezone.utc).strftime(
                "%Y%m%dT%H%M%S_%fZ"
            )
            unique_id = uuid.uuid4().hex[:8]

            output_path = self.output_dir / (
                f"{profile.profile_id}_{timestamp}_{unique_id}.wav"
            )

            sf.write(output_path, wavs[0], sample_rate)

            if not output_path.is_file() or output_path.stat().st_size == 0:
                raise TTSEngineError("WAV file was not saved correctly.")

            print(f"Generated: {output_path}")
            print(f"Sample rate: {sample_rate} Hz")
            print(f"File size: {output_path.stat().st_size:,} bytes")

            return output_path

        except TTSEngineError:
            raise
        except Exception as exc:
            raise TTSEngineError(f"Speech generation failed: {exc}") from exc

    def close(self) -> None:
        if self._model is not None:
            del self._model
            self._model = None
            self._model_id = None

        gc.collect()

        if torch.cuda.is_available():
            torch.cuda.empty_cache()

        print("TTS engine closed. GPU memory released.")

    def __enter__(self) -> TTSEngine:
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self.close()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="ETHERION local VoiceDesign TTS engine"
    )
    parser.add_argument(
        "--profile",
        required=True,
        help="Voice profile ID, for example etherion_male_02",
    )
    parser.add_argument(
        "--text",
        required=True,
        help="Text to synthesize",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Directory for generated WAV files",
    )

    args = parser.parse_args()

    try:
        with TTSEngine(output_dir=args.output_dir) as engine:
            engine.generate(args.text, args.profile)
        return 0
    except (TTSEngineError, VoiceProfileError) as exc:
        print(f"ERROR: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
