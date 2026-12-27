"""Experimental playback-reference echo suppression for 16 kHz PCM."""

import threading
import time
from collections import deque

import numpy as np


class EchoSuppressor:
    """Match delayed speaker audio and subtract up to two scaled copies."""

    def __init__(self):
        self._lock = threading.Lock()
        self._chunks = deque(maxlen=40)
        self._position = 0
        self._path = []
        self._last_write = None

    def reference(self, pcm: bytes) -> None:
        # Called from the blocking playback thread, in chunks of at most 20 ms.
        with self._lock:
            now = time.monotonic()
            self._position += len(pcm) // 2
            self._chunks.append((now, pcm))
            self._last_write = now
            while self._chunks[0][0] < now - 0.65:
                self._chunks.popleft()

    def process(self, pcm: bytes) -> bytes:
        with self._lock:
            if self._last_write is None or time.monotonic() - self._last_write > 0.65:
                self._chunks.clear()
                self._path.clear()
                return pcm
            position = self._position
            data = b"".join(chunk for _, chunk in self._chunks)

        signal = np.frombuffer(pcm, "<i2").astype(np.float32)
        # Pad the edges for frames crossing playback start or end.
        reference = np.pad(np.frombuffer(data, "<i2").astype(np.float32), len(signal) - 1)
        sums = np.concatenate(([0.0], np.cumsum(reference ** 2, dtype=np.float64)))
        energy = sums[len(signal):] - sums[:-len(signal)]
        norm = np.sqrt(np.maximum(energy, 1))
        size = len(signal)
        start = position - len(data) // 2 - size + 1
        power = float(signal @ signal)
        previous = signal.copy()
        predicted = []
        for offset, gain in self._path:
            index = offset - start
            if 0 <= index < len(energy):
                previous -= gain * reference[index:index + size]
                predicted.append((offset + size, gain))
        self._path = predicted
        if power < size * 4:
            return pcm

        # Estimate the strongest paths on echo-dominated frames. Fit both
        # gains together so that the reflection does not bias the direct gain.
        residual = signal
        indices = []
        for _ in range(2):
            dots = np.correlate(reference, residual, mode="valid")
            scores = np.abs(dots) / norm
            index = int(np.argmax(scores))
            if scores[index] < 0.80 * float(residual @ residual) ** 0.5:
                break
            if index in indices or energy[index] < size:
                break
            indices.append(index)
            basis = np.stack([reference[i:i + size] for i in indices], axis=1)
            fit = np.linalg.lstsq(basis, signal, rcond=None)[0]
            if np.max(np.abs(fit)) > 2:
                indices.pop()
                break
            gains = fit
            residual = signal - basis @ gains
            if float(residual @ residual) < size:
                break

        if indices and float(residual @ residual) < float(previous @ previous):
            if float(residual @ residual) < 0.02 * power:
                self._path = [(start + i + size, g) for i, g in zip(indices, gains)]
            result = residual
        elif float(previous @ previous) < power:
            result = previous
        else:
            return pcm
        return np.rint(result).clip(-32768, 32767).astype("<i2").tobytes()
