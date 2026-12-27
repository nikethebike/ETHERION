from __future__ import annotations

import base64
import json
import sys
from contextlib import redirect_stdout
from typing import Any

with redirect_stdout(sys.stderr):
    from tts_engine import TTSEngine, TTSEngineError
    from voice_profiles import VoiceProfileError, load_profiles
    from audio_normalizer import normalize_wav_to_16khz_pcm16

from worker_protocol import (
    WorkerProtocolError,
    encode_message,
    make_response,
    parse_message,
)


class TTSWorker:
    def __init__(self) -> None:
        self.engine = TTSEngine()
        self.profiles = load_profiles()
        self.running = True
        self.output = sys.stdout

    def handle(self, message: dict[str, Any]) -> dict[str, Any]:
        command = message["command"]
        request_id = message.get("request_id")

        if command == "status":
            return make_response(
                request_id,
                success=True,
                data={
                    "worker": "ready",
                    "model_loaded": self.engine.loaded,
                    "available_profiles": sorted(
                        key for key, profile in self.profiles.items()
                        if profile.generation_method != "voice_clone" or profile.audio_path.is_file()
                    ),
                },
            )

        if command == "prepare":
            self.engine.prepare(message["profile_id"])
            return make_response(request_id, success=True, data={"model_loaded": True})

        if command == "stream":
            def emit(pcm):
                packet = make_response(
                    request_id, success=True,
                    data={"pcm": base64.b64encode(pcm).decode("ascii")},
                )
                print(encode_message(packet), file=self.output, flush=True)

            self.engine.stream(message["text"], message["profile_id"], emit)
            return make_response(request_id, success=True, data={"done": True})

        if command == "synthesize":
            profile_id = message["profile_id"]

            if profile_id not in self.profiles:
                raise TTSEngineError(
                    f"Unknown profile: {profile_id}"
                )

            generated_path = self.engine.generate(
                message["text"],
                profile_id,
            )

            normalized_path = normalize_wav_to_16khz_pcm16(
                generated_path
            )

            return make_response(
                request_id,
                success=True,
                data={
                    "profile_id": profile_id,
                    "audio_path": str(normalized_path.resolve()),
                },
            )

        if command == "shutdown":
            self.running = False
            return make_response(
                request_id,
                success=True,
                data={"worker": "shutting_down"},
            )

        raise WorkerProtocolError(
            f"Unsupported command: {command}"
        )

    def close(self) -> None:
        with redirect_stdout(sys.stderr):
            self.engine.close()

    def run(self) -> int:
        print(
            "ETHERION TTS Worker started.",
            file=sys.stderr,
            flush=True,
        )

        try:
            for raw_line in sys.stdin:
                raw_line = raw_line.strip()

                if not raw_line:
                    continue

                request_id = None

                try:
                    candidate = json.loads(raw_line)
                    if isinstance(candidate, dict):
                        value = candidate.get("request_id")
                        if isinstance(value, str):
                            request_id = value
                except json.JSONDecodeError:
                    pass

                try:
                    message = parse_message(raw_line)
                    request_id = message.get("request_id")

                    with redirect_stdout(sys.stderr):
                        response = self.handle(message)

                except (
                    WorkerProtocolError,
                    TTSEngineError,
                    VoiceProfileError,
                ) as exc:
                    response = make_response(
                        request_id,
                        success=False,
                        error=str(exc),
                    )

                except Exception as exc:
                    print(
                        f"Unexpected worker error: {exc}",
                        file=sys.stderr,
                        flush=True,
                    )
                    response = make_response(
                        request_id,
                        success=False,
                        error="Internal worker error.",
                    )

                print(
                    encode_message(response),
                    flush=True,
                )

                if not self.running:
                    break

            return 0

        finally:
            self.close()


def main() -> int:
    try:
        worker = TTSWorker()
        return worker.run()
    except (TTSEngineError, VoiceProfileError) as exc:
        print(f"Worker startup failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
