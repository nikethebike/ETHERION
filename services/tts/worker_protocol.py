from __future__ import annotations

import json
from typing import Any


PROTOCOL_VERSION = 1

SUPPORTED_COMMANDS = frozenset({
    "status",
    "prepare",
    "stream",
    "synthesize",
    "shutdown",
})


class WorkerProtocolError(ValueError):
    """Raised when a worker message violates the protocol."""


def parse_message(raw: str) -> dict[str, Any]:
    if not isinstance(raw, str) or not raw.strip():
        raise WorkerProtocolError("Message must not be empty.")

    try:
        message = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise WorkerProtocolError(
            f"Invalid JSON: {exc.msg}"
        ) from exc

    if not isinstance(message, dict):
        raise WorkerProtocolError("Message must be a JSON object.")

    command = message.get("command")

    if not isinstance(command, str) or command not in SUPPORTED_COMMANDS:
        raise WorkerProtocolError(
            f"Unsupported command: {command!r}"
        )

    if command in {"synthesize", "stream"}:
        text = message.get("text")

        if not isinstance(text, str) or not text.strip():
            raise WorkerProtocolError(
                "Synthesis text must not be empty."
            )

        if len(text) > 5000:
            raise WorkerProtocolError(
                "Synthesis text exceeds 5000 characters."
            )

    if command in {"prepare", "synthesize", "stream"}:
        profile_id = message.get("profile_id")
        if not isinstance(profile_id, str) or not profile_id.strip():
            raise WorkerProtocolError(
                "A valid profile_id is required."
            )

    return message


def make_response(
    request_id: str | None,
    *,
    success: bool,
    data: dict[str, Any] | None = None,
    error: str | None = None,
) -> dict[str, Any]:
    response: dict[str, Any] = {
        "protocol_version": PROTOCOL_VERSION,
        "request_id": request_id,
        "success": success,
    }

    if success:
        response["data"] = data or {}
    else:
        response["error"] = error or "Unknown worker error."

    return response


def encode_message(message: dict[str, Any]) -> str:
    return json.dumps(
        message,
        ensure_ascii=False,
        separators=(",", ":"),
    )
