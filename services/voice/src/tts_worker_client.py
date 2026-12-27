from __future__ import annotations

import asyncio
import base64
import json
import os
import uuid
from collections import deque
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any


PROTOCOL_VERSION = 1


class TTSWorkerError(RuntimeError):
    """Base error for TTS worker communication."""


class TTSWorkerStartError(TTSWorkerError):
    """The TTS worker process could not be started."""


class TTSWorkerProtocolError(TTSWorkerError):
    """The worker returned an invalid protocol message."""


class TTSWorkerConfigError(TTSWorkerError):
    """The TTS worker configuration is invalid."""


@dataclass(frozen=True, slots=True)
class TTSWorkerConfig:
    python_executable: Path
    worker_script: Path
    startup_timeout_seconds: float = 30.0
    request_timeout_seconds: float = 240.0
    shutdown_timeout_seconds: float = 10.0

    def __post_init__(self) -> None:
        for name in ("python_executable", "worker_script"):
            value = getattr(self, name)

            if not isinstance(value, Path):
                raise ValueError(f"{name} must be a pathlib.Path")

            if not str(value).strip():
                raise ValueError(f"{name} must not be empty")

        for name in (
            "startup_timeout_seconds",
            "request_timeout_seconds",
            "shutdown_timeout_seconds",
        ):
            value = getattr(self, name)

            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"{name} must be a number")

            if value <= 0:
                raise ValueError(f"{name} must be positive")

    @classmethod
    def from_environment(cls) -> TTSWorkerConfig:
        service = Path(__file__).resolve().parents[2] / "tts"
        interpreter = "Scripts/python.exe" if os.name == "nt" else "bin/python"
        python_executable = os.getenv("ETHERION_TTS_PYTHON") or service / ".venv" / interpreter
        worker_script = os.getenv("ETHERION_TTS_WORKER") or service / "worker.py"

        return cls(
            python_executable=Path(python_executable).expanduser().absolute(),
            worker_script=Path(worker_script).expanduser().absolute(),
        )


class QwenTTSWorkerClient:
    """Manage a persistent Qwen TTS worker over newline-delimited JSON."""

    def __init__(self, config: TTSWorkerConfig | None = None) -> None:
        self._config = config or TTSWorkerConfig.from_environment()
        self._process: asyncio.subprocess.Process | None = None
        self._stderr_task: asyncio.Task[None] | None = None
        self._stderr_lines: deque[str] = deque(maxlen=50)
        self._lock = asyncio.Lock()

    @property
    def is_running(self) -> bool:
        return (
            self._process is not None
            and self._process.returncode is None
        )

    @property
    def stderr_tail(self) -> tuple[str, ...]:
        return tuple(self._stderr_lines)

    async def start(self) -> None:
        async with self._lock:
            await self._start_unlocked()

    async def status(self) -> dict[str, Any]:
        async with self._lock:
            await self._start_unlocked()
            return await self._request_unlocked("status")

    async def prepare(self, profile_id: str) -> None:
        """Warm up a profile without creating audio."""
        async with self._lock:
            await self._start_unlocked()
            await self._request_unlocked("prepare", profile_id=profile_id)

    @staticmethod
    def _validate_speech(text: str, profile_id: str) -> None:
        if not isinstance(text, str) or not text.strip():
            raise ValueError("text must not be empty")

        if len(text) > 5000:
            raise ValueError("text must not exceed 5000 characters")

        if not isinstance(profile_id, str) or not profile_id.strip():
            raise ValueError("profile_id must not be empty")

    async def stream(self, text: str, profile_id: str, emit: Callable[[bytes], Awaitable[None]]) -> None:
        self._validate_speech(text, profile_id)
        async with self._lock:
            await self._start_unlocked()
            await self._request_unlocked("stream", text=text, profile_id=profile_id, emit=emit)

    async def synthesize(
        self,
        text: str,
        profile_id: str,
    ) -> Path:
        self._validate_speech(text, profile_id)
        async with self._lock:
            await self._start_unlocked()
            data = await self._request_unlocked(
                "synthesize",
                text=text,
                profile_id=profile_id,
            )

        audio_path = data.get("audio_path")

        if not isinstance(audio_path, str) or not audio_path.strip():
            raise TTSWorkerProtocolError(
                "Worker response does not contain a valid audio_path."
            )

        path = Path(audio_path)

        if not path.is_absolute():
            raise TTSWorkerProtocolError(
                "Worker returned a non-absolute audio_path."
            )

        return path

    async def close(self) -> None:
        async with self._lock:
            process = self._process

            if process is None:
                return

            if process.returncode is None:
                try:
                    await self._request_unlocked("shutdown")
                    await asyncio.wait_for(
                        process.wait(),
                        timeout=self._config.shutdown_timeout_seconds,
                    )
                except (TTSWorkerError, asyncio.TimeoutError):
                    await self._terminate_unlocked(process)
            else:
                await self._finish_process_unlocked()

            await self._finish_process_unlocked()

    async def __aenter__(self) -> QwenTTSWorkerClient:
        await self.start()
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        await self.close()

    async def _start_unlocked(self) -> None:
        if self.is_running:
            return

        if self._process is not None:
            await self._finish_process_unlocked()

        python_executable = self._config.python_executable
        worker_script = self._config.worker_script

        if not python_executable.is_file():
            raise TTSWorkerStartError(
                f"TTS Python executable not found: {python_executable}"
            )

        if not worker_script.is_file():
            raise TTSWorkerStartError(
                f"TTS worker script not found: {worker_script}"
            )

        try:
            self._process = await asyncio.create_subprocess_exec(
                str(python_executable),
                str(worker_script),
                cwd=str(worker_script.parent),
                env={**os.environ, "PYTHONIOENCODING": "utf-8"},
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                limit=1024 * 1024,
            )
        except (OSError, ValueError) as exc:
            self._process = None
            raise TTSWorkerStartError(
                f"Could not start TTS worker: {exc}"
            ) from exc

        self._stderr_lines.clear()
        self._stderr_task = asyncio.create_task(
            self._drain_stderr(self._process)
        )

    async def _request_unlocked(
        self,
        command: str,
        emit: Callable[[bytes], Awaitable[None]] | None = None,
        **payload: Any,
    ) -> dict[str, Any]:
        process = self._process
        if process is None or process.stdin is None or process.stdout is None:
            raise TTSWorkerStartError(
                "TTS worker pipes are not available."
            )

        request_id = uuid.uuid4().hex
        request = {
            "command": command,
            "request_id": request_id,
            **payload,
        }

        try:
            encoded = json.dumps(
                request,
                ensure_ascii=False,
                separators=(",", ":"),
            ).encode("utf-8") + b"\n"

            process.stdin.write(encoded)
            await process.stdin.drain()

            received = False
            while True:
                raw_response = await asyncio.wait_for(
                    process.stdout.readline(),
                    timeout=self._config.request_timeout_seconds,
                )
                data = await self._parse_response(process, raw_response, request_id)
                if emit is None:
                    return data
                if data.get("done") is True and received:
                    return data
                try:
                    chunk = base64.b64decode(data["pcm"], validate=True)
                    if not chunk or len(chunk) % 2:
                        raise ValueError("Invalid PCM16 length")
                except (KeyError, TypeError, ValueError) as exc:
                    raise TTSWorkerProtocolError("Invalid streaming audio packet") from exc
                await emit(chunk)
                received = True

        except asyncio.CancelledError:
            # A late reply would otherwise be consumed by the next request.
            await self._terminate_unlocked(process)
            raise

        except asyncio.TimeoutError as exc:
            await self._terminate_unlocked(process)
            raise TTSWorkerError(
                f"TTS worker request timed out: {command}"
            ) from exc

        except (BrokenPipeError, ConnectionError, OSError) as exc:
            await self._terminate_unlocked(process)
            raise TTSWorkerStartError(
                "Connection to TTS worker was lost."
            ) from exc

        except Exception:
            # Callback failures and invalid packets can leave unread frames.
            if emit is not None and self._process is process:
                await self._terminate_unlocked(process)
            raise

    async def _parse_response(self, process, raw_response: bytes, request_id: str) -> dict[str, Any]:
        if not raw_response:
            return_code = process.returncode
            stderr = "\n".join(self._stderr_lines)

            await self._finish_process_unlocked()

            raise TTSWorkerStartError(
                "TTS worker exited without a response. "
                f"Exit code: {return_code}. "
                f"Worker log: {stderr or 'empty'}"
            )

        try:
            response = json.loads(raw_response.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            await self._terminate_unlocked(process)
            raise TTSWorkerProtocolError(
                "TTS worker returned invalid JSON."
            ) from exc

        if not isinstance(response, dict):
            await self._terminate_unlocked(process)
            raise TTSWorkerProtocolError(
                "TTS worker response must be a JSON object."
            )

        if response.get("protocol_version") != PROTOCOL_VERSION:
            await self._terminate_unlocked(process)
            raise TTSWorkerProtocolError(
                "TTS worker protocol version mismatch."
            )

        if response.get("request_id") != request_id:
            await self._terminate_unlocked(process)
            raise TTSWorkerProtocolError(
                "TTS worker response request_id mismatch."
            )

        success = response.get("success")

        if not isinstance(success, bool):
            await self._terminate_unlocked(process)
            raise TTSWorkerProtocolError(
                "TTS worker response has no valid success flag."
            )

        if not success:
            error = response.get("error")

            if not isinstance(error, str) or not error.strip():
                error = "Unknown TTS worker error."

            raise TTSWorkerError(error)

        data = response.get("data")

        if not isinstance(data, dict):
            await self._terminate_unlocked(process)
            raise TTSWorkerProtocolError(
                "TTS worker response data must be an object."
            )

        return data

    async def _drain_stderr(
        self,
        process: asyncio.subprocess.Process,
    ) -> None:
        if process.stderr is None:
            return

        while True:
            line = await process.stderr.readline()

            if not line:
                break

            self._stderr_lines.append(
                line.decode("utf-8", errors="replace").rstrip()
            )

    async def _terminate_unlocked(
        self,
        process: asyncio.subprocess.Process,
    ) -> None:
        if process.returncode is None:
            try:
                process.terminate()
            except ProcessLookupError:
                pass

            try:
                await asyncio.wait_for(
                    process.wait(),
                    timeout=self._config.shutdown_timeout_seconds,
                )
            except asyncio.TimeoutError:
                try:
                    process.kill()
                except ProcessLookupError:
                    pass

                await process.wait()

        await self._finish_process_unlocked()

    async def _finish_process_unlocked(self) -> None:
        task = self._stderr_task
        self._stderr_task = None

        if task is not None:
            try:
                await asyncio.wait_for(
                    task,
                    timeout=2.0,
                )
            except asyncio.TimeoutError:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)

        self._process = None
