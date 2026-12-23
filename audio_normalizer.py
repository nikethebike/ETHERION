from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import soundfile as sf
import torch
import torchaudio.functional as AF


TARGET_SAMPLE_RATE = 16000


def normalize_wav_to_16khz_pcm16(source_path: Path) -> Path:
    source_path = Path(source_path).resolve()

    if not source_path.is_file():
        raise FileNotFoundError(f"Source WAV not found: {source_path}")

    audio, sample_rate = sf.read(
        source_path,
        dtype="float32",
        always_2d=True,
    )

    if sample_rate <= 0:
        raise ValueError(f"Invalid sample rate: {sample_rate}")

    if audio.size == 0:
        raise ValueError("Source WAV is empty")

    if not np.isfinite(audio).all():
        raise ValueError("Source WAV contains invalid samples")

    # soundfile returns [frames, channels].
    # Convert to [channels, frames] for torchaudio.
    waveform = torch.from_numpy(audio.T.copy())

    # Downmix to mono when necessary.
    if waveform.shape[0] > 1:
        waveform = waveform.mean(dim=0, keepdim=True)

    # Perform real resampling, not metadata-only conversion.
    if sample_rate != TARGET_SAMPLE_RATE:
        waveform = AF.resample(
            waveform,
            orig_freq=sample_rate,
            new_freq=TARGET_SAMPLE_RATE,
        )

    normalized = waveform.squeeze(0).cpu().numpy()
    normalized = np.clip(normalized, -1.0, 1.0)

    output_path = source_path.with_name(
        f"{source_path.stem}_16k_pcm16.wav"
    )

    if output_path == source_path:
        raise ValueError("Output path must differ from source path")

    temporary_path = output_path.with_name(
        f"{output_path.stem}.tmp.wav"
    )

    try:
        sf.write(
            temporary_path,
            normalized,
            TARGET_SAMPLE_RATE,
            subtype="PCM_16",
        )

        info = sf.info(temporary_path)

        if info.samplerate != TARGET_SAMPLE_RATE:
            raise RuntimeError("Output sample rate verification failed")

        if info.channels != 1:
            raise RuntimeError("Output channel count verification failed")

        if info.subtype != "PCM_16":
            raise RuntimeError("Output PCM format verification failed")

        if info.frames <= 0:
            raise RuntimeError("Output WAV is empty")

        os.replace(temporary_path, output_path)

    finally:
        if temporary_path.exists():
            temporary_path.unlink()

    return output_path
