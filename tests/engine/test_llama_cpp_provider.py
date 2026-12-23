import asyncio
import json
from unittest.mock import patch

import pytest

from etherion_contracts import Message, MessageRole
from etherion_engine import (
    ContextBuilder,
    ConversationContext,
    LlamaCppProvider,
    ProviderConnectionError,
    ProviderResponseError,
)


def make_context():
    user_message = Message(
        role=MessageRole.USER,
        content="Привет, ETHERION!",
        conversation_id="test-conversation",
    )

    return ContextBuilder(
        system_prompt="Ты ETHERION, локальный ИИ-ассистент.",
    ).build(user_message)


def make_response(content="Привет! Я готов к работе."):
    return {
        "model": "etherion-qwen3-8b",
        "choices": [
            {
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": content,
                },
                "finish_reason": "stop",
            }
        ],
        "usage": {
            "prompt_tokens": 20,
            "completion_tokens": 15,
            "total_tokens": 35,
        },
    }


def test_provider_generates_assistant_message():
    async def scenario():
        provider = LlamaCppProvider()

        with patch.object(
            provider,
            "_send_request",
            return_value=make_response(),
        ):
            result = await provider.generate(make_context())

        assert isinstance(result, Message)
        assert result.role is MessageRole.ASSISTANT
        assert result.content == "Привет! Я готов к работе."
        assert result.conversation_id == "test-conversation"

    asyncio.run(scenario())


def test_provider_is_compatible_with_runtime_handler():
    async def scenario():
        provider = LlamaCppProvider()

        with patch.object(
            provider,
            "_send_request",
            return_value=make_response(),
        ):
            result = await provider(make_context())

        assert result.role is MessageRole.ASSISTANT
        assert result.content == "Привет! Я готов к работе."

    asyncio.run(scenario())


def test_provider_sends_context_and_configuration():
    async def scenario():
        provider = LlamaCppProvider(
            model="etherion-qwen3-8b",
            temperature=0.3,
            max_tokens=512,
            enable_thinking=False,
        )

        captured = {}

        def fake_send(payload):
            captured.update(payload)
            return make_response()

        with patch.object(provider, "_send_request", side_effect=fake_send):
            await provider.generate(make_context())

        assert captured["model"] == "etherion-qwen3-8b"
        assert captured["temperature"] == 0.3
        assert captured["max_tokens"] == 512
        assert captured["stream"] is False
        assert captured["chat_template_kwargs"]["enable_thinking"] is False

        messages = captured["messages"]

        assert messages[0]["role"] == "system"
        assert messages[0]["content"] == "Ты ETHERION, локальный ИИ-ассистент."
        assert messages[1]["role"] == "user"
        assert messages[1]["content"] == "Привет, ETHERION!"

    asyncio.run(scenario())


def test_provider_preserves_conversation_history():
    async def scenario():
        first = Message(
            role=MessageRole.USER,
            content="Первый вопрос",
            conversation_id="history-test",
        )
        assistant = Message(
            role=MessageRole.ASSISTANT,
            content="Первый ответ",
            conversation_id="history-test",
        )
        current = Message(
            role=MessageRole.USER,
            content="Второй вопрос",
            conversation_id="history-test",
        )

        context = ConversationContext(
            current_message=current,
            messages=(first, assistant, current),
        )

        provider = LlamaCppProvider()
        captured = {}

        def fake_send(payload):
            captured.update(payload)
            return make_response()

        with patch.object(provider, "_send_request", side_effect=fake_send):
            await provider.generate(context)

        assert [item["role"] for item in captured["messages"]] == [
            "user",
            "assistant",
            "user",
        ]

        assert [item["content"] for item in captured["messages"]] == [
            "Первый вопрос",
            "Первый ответ",
            "Второй вопрос",
        ]

    asyncio.run(scenario())


def test_provider_rejects_empty_response():
    async def scenario():
        provider = LlamaCppProvider()

        with patch.object(
            provider,
            "_send_request",
            return_value=make_response(""),
        ):
            with pytest.raises(ProviderResponseError, match="empty"):
                await provider.generate(make_context())

    asyncio.run(scenario())


def test_provider_rejects_missing_choices():
    async def scenario():
        provider = LlamaCppProvider()

        with patch.object(
            provider,
            "_send_request",
            return_value={"choices": []},
        ):
            with pytest.raises(ProviderResponseError, match="choices"):
                await provider.generate(make_context())

    asyncio.run(scenario())


def test_provider_rejects_invalid_message_role():
    async def scenario():
        provider = LlamaCppProvider()
        response = make_response()
        response["choices"][0]["message"]["role"] = "user"

        with patch.object(
            provider,
            "_send_request",
            return_value=response,
        ):
            with pytest.raises(ProviderResponseError, match="role"):
                await provider.generate(make_context())

    asyncio.run(scenario())


def test_provider_preserves_usage_metadata():
    async def scenario():
        provider = LlamaCppProvider()

        with patch.object(
            provider,
            "_send_request",
            return_value=make_response(),
        ):
            result = await provider.generate(make_context())

        assert result.metadata["provider"] == "llama.cpp"
        assert result.metadata["model"] == "etherion-qwen3-8b"
        assert result.metadata["finish_reason"] == "stop"
        assert result.metadata["usage"]["prompt_tokens"] == 20

    asyncio.run(scenario())


def test_provider_propagates_connection_error():
    async def scenario():
        provider = LlamaCppProvider()

        with patch.object(
            provider,
            "_send_request",
            side_effect=ProviderConnectionError("server unavailable"),
        ):
            with pytest.raises(ProviderConnectionError):
                await provider.generate(make_context())

    asyncio.run(scenario())


def test_provider_configuration_validation():
    with pytest.raises(ValueError, match="base_url"):
        LlamaCppProvider(base_url="localhost:8080")

    with pytest.raises(ValueError, match="model"):
        LlamaCppProvider(model="")

    with pytest.raises(ValueError, match="timeout"):
        LlamaCppProvider(timeout=0)

    with pytest.raises(ValueError, match="temperature"):
        LlamaCppProvider(temperature=3)

    with pytest.raises(ValueError, match="max_tokens"):
        LlamaCppProvider(max_tokens=0)

    with pytest.raises(ValueError, match="enable_thinking"):
        LlamaCppProvider(enable_thinking=1)


def test_provider_rejects_invalid_context():
    async def scenario():
        provider = LlamaCppProvider()

        with pytest.raises(ValueError, match="ConversationContext"):
            await provider.generate("invalid")

    asyncio.run(scenario())
