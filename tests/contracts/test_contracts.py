from datetime import datetime, timezone

import pytest

from etherion_contracts import Event, Message, MessageRole


def test_message_creation_uses_generated_id_and_utc_timestamp():
    message = Message(
        role=MessageRole.USER,
        content="Привет, ETHERION",
        conversation_id="conversation-1",
    )

    assert message.id
    assert message.role is MessageRole.USER
    assert message.created_at.tzinfo is not None
    assert message.created_at.utcoffset().total_seconds() == 0


def test_message_accepts_explicit_metadata():
    message = Message(
        role=MessageRole.ASSISTANT,
        content="Здравствуйте",
        conversation_id="conversation-1",
        metadata={"source": "voice"},
    )

    assert message.metadata == {"source": "voice"}


@pytest.mark.parametrize(
    ("kwargs", "error"),
    [
        (
            {"role": "user", "content": "Hello", "conversation_id": "c1"},
            "role must be a MessageRole",
        ),
        (
            {"role": MessageRole.USER, "content": " ", "conversation_id": "c1"},
            "content must be a non-empty string",
        ),
        (
            {"role": MessageRole.USER, "content": "Hello", "conversation_id": ""},
            "conversation_id must be a non-empty string",
        ),
        (
            {
                "role": MessageRole.USER,
                "content": "Hello",
                "conversation_id": "c1",
                "created_at": datetime(2026, 1, 1),
            },
            "created_at must be timezone-aware",
        ),
    ],
)
def test_message_validation(kwargs, error):
    with pytest.raises(ValueError, match=error):
        Message(**kwargs)


def test_event_creation_uses_generated_id_and_utc_timestamp():
    event = Event(
        name="request.received",
        correlation_id="request-1",
        payload={"source": "voice"},
    )

    assert event.id
    assert event.name == "request.received"
    assert event.correlation_id == "request-1"
    assert event.occurred_at.tzinfo is not None
    assert event.occurred_at.utcoffset().total_seconds() == 0


def test_event_can_be_created_without_correlation_id():
    event = Event(name="system.started")

    assert event.correlation_id is None
    assert event.payload == {}


@pytest.mark.parametrize(
    ("kwargs", "error"),
    [
        (
            {"name": ""},
            "name must be a non-empty string",
        ),
        (
            {"name": "request.received", "correlation_id": ""},
            "correlation_id must be None or a non-empty string",
        ),
        (
            {"name": "request.received", "payload": []},
            "payload must be a dictionary",
        ),
        (
            {
                "name": "request.received",
                "occurred_at": datetime(2026, 1, 1),
            },
            "occurred_at must be timezone-aware",
        ),
    ],
)
def test_event_validation(kwargs, error):
    with pytest.raises(ValueError, match=error):
        Event(**kwargs)
