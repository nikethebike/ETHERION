"""PCM packetization for Qwen3-TTS and incremental VoiceDesign decoding."""

import numpy as np
import torch
import torchaudio.functional as AF


def pcm16(wave, sample_rate):
    """Resample before slicing so the filter sees both sides of each join."""
    if sample_rate != 24000 or wave.ndim != 1 or not np.isfinite(wave).all():
        raise ValueError("Expected finite 24 kHz mono samples")
    audio = AF.resample(torch.from_numpy(wave), sample_rate, 16000)
    return (audio.numpy() * 32768).clip(-32768, 32767).astype("<i2").tobytes()


class AudioChunks:
    """Emit 16 frames at a time with two additional frames of lookahead."""

    stride = 16
    lookahead = 2
    frame_bytes = 1280 * 2  # 80 ms at 16 kHz, int16

    def __init__(self, model, emit):
        self.model = model
        self.emit = emit
        self.codes = []
        self.committed = 0

    def collect(self, _module, _args, output):
        frame = output.hidden_states[-1]
        if frame is None:
            return
        if len(self.codes) >= 300:
            return
        self.codes.append(frame)
        if len(self.codes) != self.committed + self.stride + self.lookahead:
            return

        # Respect Qwen's 300-frame decoder windows and 25-frame left context.
        # Let the standard full decoder deliver the tail of very long replies.
        window = torch.cat(self.codes, dim=0)
        waves, rate = self.model.speech_tokenizer.decode([{"audio_codes": window}])
        audio = pcm16(waves[0], rate)
        start = self.committed * self.frame_bytes
        end = start + self.stride * self.frame_bytes
        if len(audio) < end:
            raise ValueError("TTS decoder returned a short frame")
        self.emit(audio[start:end])
        self.committed += self.stride

    def finish(self, wave, rate):
        audio = pcm16(wave, rate)
        start = self.committed * self.frame_bytes
        if start > len(audio):
            raise ValueError("TTS stream exceeded final waveform length")
        for offset in range(start, len(audio), self.stride * self.frame_bytes):
            self.emit(audio[offset:offset + self.stride * self.frame_bytes])
