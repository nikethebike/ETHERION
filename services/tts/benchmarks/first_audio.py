"""Measure streaming latency and compare emitted PCM with the same full waveform."""

import time

import numpy as np
import torch

from benchmarks.latency import PHRASES
from stream_audio import AudioChunks, pcm16
from tts_engine import TTSEngine


def probe(engine, text, profile_id):
    model = engine._model.model
    chunks = []

    def emit(pcm):
        chunks.append((time.perf_counter() - start, pcm))

    sink = AudioChunks(model, emit)
    handle = model.talker.register_forward_hook(sink.collect)
    try:
        torch.manual_seed(12345)
        start = time.perf_counter()
        wave, rate = engine._synthesize(text, profile_id)
    finally:
        handle.remove()
    sink.finish(wave, rate)
    finished = time.perf_counter() - start
    reference = np.frombuffer(pcm16(wave, rate), dtype="<i2")
    assembled = np.frombuffer(b"".join(packet for _, packet in chunks), dtype="<i2")
    assert assembled.shape == reference.shape
    difference = np.abs(reference.astype(np.int32) - assembled) / 32768
    available_until = chunks[0][0]
    gaps = []
    for ready, packet in chunks:
        gaps.append(max(0, ready - available_until))
        available_until = max(ready, available_until) + len(packet) / 32000
    print("Packet arrival and duration in seconds:",
          [(round(t, 3), round(len(packet) / 32000, 3)) for t, packet in chunks])
    print("Max estimated buffer starvation (seconds):", round(max(gaps), 3))
    print("Max absolute difference from full-scale PCM:", float(difference.max()))
    print("Decoder relative error:", getattr(engine._decoder, "relative_error", None))
    print("RTF:", round(finished / (len(wave) / rate), 3))


if __name__ == "__main__":
    with TTSEngine() as engine:
        voice = "etherion_male_02"
        torch.manual_seed(12345)
        engine.generate(PHRASES[0], voice)
        probe(engine, PHRASES[1], voice)
        probe(engine, "Сегодня я расскажу тебе о звёздах и о том, почему они мерцают в ночном небе.", voice)
