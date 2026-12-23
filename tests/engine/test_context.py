import pytest

from etherion_contracts import Message, MessageRole
from etherion_conversation import ConversationStore
from etherion_engine import ContextBuilder


def make_message(content, role=MessageRole.USER):
    return Message(
        role=role,
        content=content,
        conversation_id="context-test",
    )


def test_context_contains_current_message_without_store():
    message = make_message("Hello")

    context = ContextBuilder().build(message)

    assert context.current_message == message
    assert context.messages == (message,)


def test_context_loads_conversation_history(tmp_path):
    store = ConversationStore(tmp_path / "context.db")

    first = make_message("First")
    second = make_message("Second", MessageRole.ASSISTANT)
    third = make_message("Third")

    store.add_message(first)
    store.add_message(second)
    store.add_message(third)

    context = ContextBuilder(store=store).build(third)

    assert context.messages == (first, second, third)


def test_context_does_not_duplicate_current_message(tmp_path):
    store = ConversationStore(tmp_path / "context.db")
    message = make_message("Already stored")

    store.add_message(message)

    context = ContextBuilder(store=store).build(message)

    assert context.messages == (message,)


def test_context_respects_message_limit(tmp_path):
    store = ConversationStore(tmp_path / "context.db")

    messages = [make_message(f"Message {i}") for i in range(5)]

    for message in messages:
        store.add_message(message)

    context = ContextBuilder(
        store=store,
        max_messages=3,
    ).build(messages[-1])

    assert context.messages == tuple(messages[-3:])


def test_context_adds_system_prompt_before_history(tmp_path):
    store = ConversationStore(tmp_path / "context.db")
    message = make_message("Hello")

    store.add_message(message)

    context = ContextBuilder(
        store=store,
        system_prompt="You are ETHERION.",
    ).build(message)

    assert context.messages[0].role is MessageRole.SYSTEM
    assert context.messages[0].content == "You are ETHERION."
    assert context.messages[1] == message


def test_system_prompt_does_not_consume_history_limit(tmp_path):
    store = ConversationStore(tmp_path / "context.db")
    messages = [make_message(f"Message {i}") for i in range(4)]

    for message in messages:
        store.add_message(message)

    context = ContextBuilder(
        store=store,
        system_prompt="System instructions",
        max_messages=2,
    ).build(messages[-1])

    assert len(context.messages) == 3
    assert context.messages[0].role is MessageRole.SYSTEM
    assert context.messages[1:] == tuple(messages[-2:])


def test_context_rejects_invalid_limit():
    with pytest.raises(ValueError, match="max_messages"):
        ContextBuilder(max_messages=0)


def test_context_rejects_empty_system_prompt():
    with pytest.raises(ValueError, match="system_prompt"):
        ContextBuilder(system_prompt=" ")
