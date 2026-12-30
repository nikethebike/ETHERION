from __future__ import annotations

import argparse
import gc
import math
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

from tts_paths import DATA_DIR
from russian_speech import prepare_russian

# Hugging Face reads its cache location when qwen_tts is imported.
local_cache = DATA_DIR / "models" / "huggingface"
if local_cache.is_dir():
    os.environ.setdefault("HF_HOME", str(local_cache))

import soundfile as sf
import torch
from huggingface_hub import snapshot_download
from huggingface_hub.constants import HF_HUB_OFFLINE
from qwen_tts import Qwen3TTSModel

from decoder_graph import DecoderGraph
from stream_audio import AudioChunks
from predictor_graph import PredictorGraph
from voice_profiles import VoiceProfile, VoiceProfileError, load_profiles


DEFAULT_OUTPUT_DIR = Path(
    os.environ.get(
        "ETHERION_TTS_OUTPUT_DIR",
        DATA_DIR / "voices" / "generated",
    )
)

VOICE_DESIGN = "voice_design"
VOICE_CLONE = "voice_clone"

MIN_CLONE_AUDIO_SECONDS = 15.0
MAX_CLONE_SECONDS_PER_CHARACTER = 0.5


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
        self._model_dtype: torch.dtype | None = None
        self._decoder: DecoderGraph | None = None
        self._graph: PredictorGraph | None = None
        self._clone_key = None
        self._clone_prompt = None
        self._profiles = load_profiles()

    @property
    def loaded(self) -> bool:
        return self._model is not None

    def load(
        self,
        model_id: str,
        dtype: torch.dtype = torch.float16,
    ) -> None:
        if (
            self._model is not None
            and self._model_id == model_id
            and self._model_dtype == dtype
        ):
            return

        if not torch.cuda.is_available() and self.device_map.startswith("cuda"):
            raise TTSEngineError(
                "CUDA is unavailable. Check the PyTorch CUDA installation."
            )

        if self._model is not None:
            self.close()

        print(f"Loading TTS model: {model_id}")
        print(f"Device: {self.device_map}")
        print(f"Dtype: {dtype}")

        try:
            # Qwen also loads a processor that can query the Hub by model ID.
            source = model_id
            if HF_HUB_OFFLINE and not Path(model_id).is_dir():
                source = snapshot_download(repo_id=model_id, local_files_only=True)
            self._model = Qwen3TTSModel.from_pretrained(
                source,
                device_map=self.device_map,
                local_files_only=HF_HUB_OFFLINE,
                dtype=dtype,
                attn_implementation="sdpa",
            )
            default = "1" if model_id == "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign" else "0"
            mode = os.getenv("ETHERION_TTS_CUDA_GRAPHS", default)
            if self.device_map.startswith("cuda") and mode in {"1", "predictor"}:
                predictor = self._model.model.talker.code_predictor
                self._graph = PredictorGraph(predictor)
                predictor.generate = self._graph
                if mode == "1":
                    decoder = self._model.model.talker.model
                    self._decoder = DecoderGraph(decoder)
                    decoder.forward = self._decoder
            self._model_id = model_id
            self._model_dtype = dtype
        except Exception as exc:
            self.close()
            raise TTSEngineError(
                f"Could not load model '{model_id}': {exc}"
            ) from exc

        print("Model loaded successfully.")

    def prepare(self, profile_id: str) -> VoiceProfile:
        """Load the selected model before the first sentence arrives."""
        try:
            profile = self._profiles[profile_id]
        except KeyError as exc:
            available = ", ".join(sorted(self._profiles))
            raise TTSEngineError(
                f"Unknown profile '{profile_id}'. Available: {available}"
            ) from exc

        if profile.generation_method == VOICE_DESIGN:
            dtype = torch.float16
        elif profile.generation_method == VOICE_CLONE:
            if not profile.audio_path.is_file():
                raise TTSEngineError(f"Missing voice clone reference: {profile.audio_path}")
            dtype = torch.float32
        else:
            raise TTSEngineError(
                f"Unsupported generation method: {profile.generation_method}"
            )

        self.load(profile.model, dtype=dtype)
        return profile

    def _reference_prompt(self, profile):
        stat = profile.audio_path.stat()
        key = (profile.audio_path, profile.sample_text, stat.st_mtime_ns, stat.st_size)
        if key != self._clone_key:
            self._clone_prompt = self._model.create_voice_clone_prompt(
                ref_audio=str(profile.audio_path), ref_text=profile.sample_text,
            )
            self._clone_key = key
        return self._clone_prompt

    def stream(self, text, profile_id, emit):
        """Send PCM directly to the worker pipe without creating WAV files."""
        profile = self.prepare(profile_id)
        chunks = AudioChunks(self._model.model, emit)
        if profile.generation_method == VOICE_CLONE:
            # Clone decoding includes the reference prefix. Qwen removes it
            # from the final waveform, so only packetize that validated audio.
            chunks.finish(*self._synthesize(text, profile_id))
            return
        hook = self._model.model.talker.register_forward_hook(chunks.collect)
        try:
            wave, rate = self._synthesize(text, profile_id)
        finally:
            hook.remove()
        chunks.finish(wave, rate)

    def _synthesize(self, text: str, profile_id: str):
        text = text.strip() if isinstance(text, str) else ""

        if not text:
            raise TTSEngineError("Text must not be empty.")

        if len(text) > 5000:
            raise TTSEngineError("Text is too long. Maximum: 5000 characters.")

        profile = self.prepare(profile_id)

        if profile.language.casefold() == "russian":
            text = prepare_russian(text)
            if len(text) > 5000:
                raise TTSEngineError("Expanded speech exceeds 5000 characters.")

        print(f"Voice: {profile.name} ({profile.profile_id})")
        print(f"Generation method: {profile.generation_method}")
        print("Generating speech...")

        try:
            with torch.inference_mode():
                if profile.generation_method == VOICE_DESIGN:
                    wavs, sample_rate = self._model.generate_voice_design(
                        text=text,
                        instruct=profile.voice_description,
                        language=profile.language,
                    )
                else:
                    max_allowed_duration = max(
                        MIN_CLONE_AUDIO_SECONDS, len(text) * MAX_CLONE_SECONDS_PER_CHARACTER,
                    )
                    # Qwen 12Hz has one frame every 80 ms. Stop runaway
                    # generation just beyond the existing duration limit.
                    limit = min(8192, math.ceil(max_allowed_duration / 0.08) + 2)
                    wavs, sample_rate = self._model.generate_voice_clone(
                        text=text,
                        language=profile.language,
                        voice_clone_prompt=self._reference_prompt(profile),
                        max_new_tokens=limit,
                    )

            if not wavs or len(wavs[0]) == 0:
                raise TTSEngineError("The model returned empty audio.")

            if not isinstance(sample_rate, int) or sample_rate <= 0:
                raise TTSEngineError(
                    f"Invalid sample rate returned by model: {sample_rate}"
                )

            if profile.generation_method == VOICE_CLONE:
                audio_duration = len(wavs[0]) / sample_rate

                if audio_duration > max_allowed_duration:
                    raise TTSEngineError(
                        "Voice Clone generated an abnormally long audio: "
                        f"{audio_duration:.2f} seconds. "
                        f"Maximum allowed: {max_allowed_duration:.2f} seconds."
                    )

            return wavs[0], sample_rate
        except TTSEngineError:
            raise
        except Exception as exc:
            raise TTSEngineError(f"Speech generation failed: {exc}") from exc

    def generate(self, text: str, profile_id: str) -> Path:
        wave, sample_rate = self._synthesize(text, profile_id)
        try:
            self.output_dir.mkdir(parents=True, exist_ok=True)
            timestamp = datetime.now(timezone.utc).strftime(
                "%Y%m%dT%H%M%S_%fZ"
            )
            unique_id = uuid.uuid4().hex[:8]

            output_path = self.output_dir / (
                f"{profile_id}_{timestamp}_{unique_id}.wav"
            )

            sf.write(output_path, wave, sample_rate)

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
        if self._decoder is not None:
            self._decoder.close()
            self._decoder = None
        if self._graph is not None:
            self._graph.close()
            self._graph = None
        if self._model is not None:
            del self._model
            self._model = None

        self._model_id = None
        self._model_dtype = None
        self._clone_key = None
        self._clone_prompt = None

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
        description="ETHERION local TTS engine"
    )
    parser.add_argument(
        "--profile",
        default="etherion_clone_02",
        help="Voice profile ID (default: etherion_clone_02)",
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
