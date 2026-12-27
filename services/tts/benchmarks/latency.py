"""Offline latency comparison. Run from services/tts with python -m benchmarks.latency."""

import argparse
import hashlib
import json
import os
import platform
import time
from functools import partial
from pathlib import Path

import psutil
import soundfile as sf
import torch

from tts_engine import TTSEngine

PHRASES = ("Привет!", "Сегодня я расскажу тебе о звёздах.")


def measure(engine, profile, text, seed):
    torch.manual_seed(seed)
    torch.cuda.synchronize()
    torch.cuda.reset_peak_memory_stats()
    start = time.perf_counter()
    path = engine.generate(text, profile)
    torch.cuda.synchronize()
    elapsed = time.perf_counter() - start
    audio = sf.info(path)
    return {
        "text": text, "seed": seed, "seconds": round(elapsed, 3),
        "audio_seconds": round(audio.duration, 3),
        "rtf": round(elapsed / audio.duration, 3),
        "peak_mib": round(torch.cuda.max_memory_allocated() / 2**20),
        "reserved_mib": round(torch.cuda.max_memory_reserved() / 2**20),
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "wav": str(path),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", default="etherion_male_02")
    parser.add_argument("--rounds", default=2, type=int)
    parser.add_argument("--greedy-clone", action="store_true")
    parser.add_argument("--full-text-clone", action="store_true")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with TTSEngine(output_dir=args.out.parent) as engine:
        start = time.perf_counter()
        engine.prepare(args.profile)
        torch.cuda.synchronize()
        report = {"profile": args.profile, "gpu": torch.cuda.get_device_name(),
                  "torch": torch.__version__, "load_seconds": round(time.perf_counter() - start, 3),
                  "runs": []}
        report["environment"] = {
            "cpu": platform.processor(),
            "logical_cpus": os.cpu_count(),
            "ram_mib": round(psutil.virtual_memory().total / 2**20),
            "vram_mib": round(torch.cuda.get_device_properties(0).total_memory / 2**20),
            "cuda": torch.version.cuda,
            "python": platform.python_version(),
            "graph_mode": os.getenv("ETHERION_TTS_CUDA_GRAPHS", "auto"),
        }
        if args.full_text_clone:
            engine._model.generate_voice_clone = partial(
                engine._model.generate_voice_clone, non_streaming_mode=True,
            )
        report["full_text_clone"] = args.full_text_clone
        if args.greedy_clone:
            engine._model.generate_voice_clone = partial(
                engine._model.generate_voice_clone, do_sample=False, subtalker_dosample=False
            )
        report["greedy_clone"] = args.greedy_clone
        predictor = engine._model.model.talker.code_predictor
        original = predictor.generate
        timings = []

        def timed(**kwargs):
            start = time.perf_counter()
            result = original(**kwargs)
            timings.append(time.perf_counter() - start)
            return result

        predictor.generate = timed
        try:
            for index in range(-1, args.rounds):
                for text in PHRASES[:1] if index < 0 else PHRASES:
                    timings.clear()
                    row = measure(engine, args.profile, text, 12345 + max(index, 0))
                    row.update(round=index, predictor_calls=len(timings),
                               predictor_host_seconds=round(sum(timings), 3))
                    row["captured"] = bool(engine._graph and engine._graph.graph is not None)
                    row["decoder"] = bool(engine._decoder and engine._decoder.graph is not None)
                    if row["decoder"]:
                        row["relative_error"] = engine._decoder.relative_error
                    report["runs"].append(row)
                    print(json.dumps(row, ensure_ascii=False), flush=True)
                    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        finally:
            predictor.generate = original


if __name__ == "__main__":
    main()
