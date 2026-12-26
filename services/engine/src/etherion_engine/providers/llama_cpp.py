from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator, Mapping

import httpx2
from typing import Protocol
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from etherion_contracts import Message, MessageRole

from ..context import ConversationContext


class ProviderError(RuntimeError):
    """Base exception for model provider failures."""


class ProviderConnectionError(ProviderError):
    """Raised when the model server cannot be reached."""


class ProviderResponseError(ProviderError):
    """Raised when the model server returns an invalid response."""


class ModelProvider(Protocol):
    def stream(self, context: ConversationContext) -> AsyncIterator[str]:
        """Stream assistant text fragments from the model."""
        ...

    async def generate(self, context: ConversationContext) -> Message:
        """Generate an assistant message from a conversation context."""
        ...


class LlamaCppProvider:
    """OpenAI-compatible provider for llama.cpp server."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8080",
        model: str = "etherion-qwen3-8b",
        timeout: float = 120.0,
        temperature: float = 0.3,
        max_tokens: int = 1024,
        enable_thinking: bool = False,
        api_key: str | None = None,
    ) -> None:
        if not isinstance(base_url, str) or not base_url.startswith(
            ("http://", "https://")
        ):
            raise ValueError("base_url must be an HTTP or HTTPS URL")

        if not isinstance(model, str) or not model.strip():
            raise ValueError("model must be a non-empty string")

        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)):
            raise ValueError("timeout must be a positive number")

        if timeout <= 0:
            raise ValueError("timeout must be a positive number")

        if isinstance(temperature, bool) or not isinstance(
            temperature, (int, float)
        ):
            raise ValueError("temperature must be a number")

        if not 0 <= temperature <= 2:
            raise ValueError("temperature must be between 0 and 2")

        if isinstance(max_tokens, bool) or not isinstance(max_tokens, int):
            raise ValueError("max_tokens must be a positive integer")

        if max_tokens < 1:
            raise ValueError("max_tokens must be a positive integer")

        if not isinstance(enable_thinking, bool):
            raise ValueError("enable_thinking must be a boolean")

        if api_key is not None:
            if not isinstance(api_key, str) or not api_key.strip():
                raise ValueError("api_key must be a non-empty string or None")

        self._base_url = base_url.rstrip("/")
        self._model = model
        self._timeout = float(timeout)
        self._temperature = float(temperature)
        self._max_tokens = max_tokens
        self._enable_thinking = enable_thinking
        self._api_key = api_key

    async def __call__(self, context: ConversationContext) -> Message:
        return await self.generate(context)

    async def stream(self, context: ConversationContext) -> AsyncIterator[str]:
        """Stream assistant text fragments from llama.cpp using SSE."""
        if not isinstance(context, ConversationContext):
            raise ValueError("context must be a ConversationContext")

        payload = {
            "model": self._model,
            "messages": [
                {
                    "role": message.role.value,
                    "content": message.content,
                }
                for message in context.messages
            ],
            "temperature": self._temperature,
            "max_tokens": self._max_tokens,
            "stream": True,
            "chat_template_kwargs": {
                "enable_thinking": self._enable_thinking,
            },
        }

        headers = {
            "Accept": "text/event-stream",
            "Content-Type": "application/json",
        }

        if self._api_key is not None:
            headers["Authorization"] = f"Bearer {self._api_key}"

        try:
            async with httpx2.AsyncClient(timeout=self._timeout) as client:
                async with client.stream(
                    "POST",
                    f"{self._base_url}/v1/chat/completions",
                    json=payload,
                    headers=headers,
                ) as response:
                    try:
                        response.raise_for_status()
                    except httpx2.HTTPStatusError as error:
                        await response.aread()
                        details = response.text
                        raise ProviderResponseError(
                            f"Model server returned HTTP "
                            f"{response.status_code}: {details[:1000]}"
                        ) from error

                    async for line in response.aiter_lines():
                        if not line or not line.startswith("data:"):
                            continue

                        data = line[5:].strip()

                        if data == "[DONE]":
                            return

                        try:
                            event = json.loads(data)
                        except json.JSONDecodeError as error:
                            raise ProviderResponseError(
                                "Model server returned invalid streaming JSON"
                            ) from error

                        if not isinstance(event, dict):
                            raise ProviderResponseError(
                                "Streaming event must be a JSON object"
                            )

                        if "error" in event:
                            raise ProviderResponseError(
                                f"Model server streaming error: "
                                f"{event['error']}"
                            )

                        choices = event.get("choices")

                        if not isinstance(choices, list):
                            raise ProviderResponseError(
                                "Streaming event does not contain choices"
                            )

                        if not choices:
                            continue

                        choice = choices[0]
                        if not isinstance(choice, dict):
                            raise ProviderResponseError(
                                "Streaming event contains an invalid choice"
                            )

                        delta = choice.get("delta", {})
                        if not isinstance(delta, dict):
                            raise ProviderResponseError(
                                "Streaming event contains an invalid delta"
                            )

                        content = delta.get("content")

                        if content is None:
                            continue

                        if not isinstance(content, str):
                            raise ProviderResponseError(
                                "Streaming content must be a string"
                            )

                        if content:
                            yield content

                    raise ProviderResponseError("Model stream closed before [DONE]")

        except ProviderResponseError:
            raise

        except httpx2.RequestError as error:
            raise ProviderConnectionError(
                f"Could not connect to model server: {error}"
            ) from error

    async def generate(self, context: ConversationContext) -> Message:
        if not isinstance(context, ConversationContext):
            raise ValueError("context must be a ConversationContext")

        payload = {
            "model": self._model,
            "messages": [
                {
                    "role": message.role.value,
                    "content": message.content,
                }
                for message in context.messages
            ],
            "temperature": self._temperature,
            "max_tokens": self._max_tokens,
            "stream": False,
            "chat_template_kwargs": {
                "enable_thinking": self._enable_thinking,
            },
        }

        response = await asyncio.to_thread(
            self._send_request,
            payload,
        )

        return self._parse_response(response, context)

    def _send_request(self, payload: dict[str, object]) -> dict[str, object]:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")

        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

        if self._api_key is not None:
            headers["Authorization"] = f"Bearer {self._api_key}"

        request = Request(
            url=f"{self._base_url}/v1/chat/completions",
            data=body,
            headers=headers,
            method="POST",
        )

        try:
            with urlopen(request, timeout=self._timeout) as response:
                raw_response = response.read()

        except HTTPError as error:
            details = error.read().decode("utf-8", errors="replace")
            raise ProviderResponseError(
                f"Model server returned HTTP {error.code}: {details[:1000]}"
            ) from error

        except (URLError, TimeoutError, OSError) as error:
            raise ProviderConnectionError(
                f"Could not connect to model server: {error}"
            ) from error

        try:
            decoded = json.loads(raw_response.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise ProviderResponseError(
                "Model server returned invalid JSON"
            ) from error

        if not isinstance(decoded, dict):
            raise ProviderResponseError(
                "Model server response must be a JSON object"
            )

        return decoded

    def _parse_response(
        self,
        response: Mapping[str, object],
        context: ConversationContext,
    ) -> Message:
        choices = response.get("choices")

        if not isinstance(choices, list) or not choices:
            raise ProviderResponseError(
                "Model response does not contain choices"
            )

        choice = choices[0]

        if not isinstance(choice, dict):
            raise ProviderResponseError(
                "Model response contains an invalid choice"
            )

        message = choice.get("message")

        if not isinstance(message, dict):
            raise ProviderResponseError(
                "Model response does not contain an assistant message"
            )

        if message.get("role") != MessageRole.ASSISTANT.value:
            raise ProviderResponseError(
                "Model response has an invalid message role"
            )

        content = message.get("content")

        if not isinstance(content, str) or not content.strip():
            raise ProviderResponseError(
                "Model returned an empty assistant response"
            )

        metadata: dict[str, object] = {
            "provider": "llama.cpp",
            "model": response.get("model", self._model),
            "finish_reason": choice.get("finish_reason"),
        }

        usage = response.get("usage")
        if isinstance(usage, dict):
            metadata["usage"] = usage

        return Message(
            role=MessageRole.ASSISTANT,
            content=content.strip(),
            conversation_id=context.conversation_id,
            metadata=metadata,
        )
