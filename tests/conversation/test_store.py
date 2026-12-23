import pytest
import sqlite3

from etherion_contracts import Message, MessageRole
from etherion_conversation import ConversationStore


def make_message(
    content="Hello",
    role=MessageRole.USER,
    conversation_id="conversation-1",
    metadata=None,
):
    return Message(
        role=role,
        content=content,
        conversation_id=conversation_id,
        metadata=metadata or {},
    )


def test_create_and_get_conversation(tmp_path):
    store = ConversationStore(tmp_path / "conversations.db")

    conversation = store.create_conversation(
        "conversation-1",
        title="First conversation",
    )

    loaded = store.get_conversation("conversation-1")

    assert loaded == conversation
    assert loaded.title == "First conversation"
    assert loaded.message_count == 0


def test_add_message_creates_conversation_automatically(tmp_path):
    store = ConversationStore(tmp_path / "conversations.db")
    message = make_message()

    store.add_message(message)

    conversation = store.get_conversation("conversation-1")

    assert conversation is not None
    assert conversation.message_count == 1


def test_message_round_trip(tmp_path):
    store = ConversationStore(tmp_path / "conversations.db")
    message = make_message(
        content="Привет, ETHERION!",
        metadata={"source": "voice", "confidence": 0.98},
    )

    store.add_message(message)
    loaded = store.get_messages("conversation-1")

    assert len(loaded) == 1
    assert loaded[0] == message
    assert loaded[0].metadata == message.metadata


def test_history_preserves_message_order(tmp_path):
    store = ConversationStore(tmp_path / "conversations.db")

    messages = [
        make_message("First"),
        make_message("Second", role=MessageRole.ASSISTANT),
        make_message("Third"),
    ]

    for message in messages:
        store.add_message(message)

    loaded = store.get_messages("conversation-1")

    assert [message.content for message in loaded] == [
        "First",
        "Second",
        "Third",
    ]


def test_history_limit_returns_latest_messages_in_order(tmp_path):
    store = ConversationStore(tmp_path / "conversations.db")

    for index in range(5):
        store.add_message(make_message(f"Message {index}"))

    loaded = store.get_messages("conversation-1", limit=2)

    assert [message.content for message in loaded] == [
        "Message 3",
        "Message 4",
    ]


def test_full_history_is_preserved_when_limited_read_is_used(tmp_path):
    store = ConversationStore(tmp_path / "conversations.db")

    for index in range(5):
        store.add_message(make_message(f"Message {index}"))

    assert len(store.get_messages("conversation-1", limit=2)) == 2
    assert len(store.get_messages("conversation-1")) == 5


def test_data_survives_reopening_database(tmp_path):
    database = tmp_path / "conversations.db"
    message = make_message("Persistent message")

    first_store = ConversationStore(database)
    first_store.add_message(message)

    second_store = ConversationStore(database)
    loaded = second_store.get_messages("conversation-1")

    assert loaded == (message,)


def test_list_conversations(tmp_path):
    store = ConversationStore(tmp_path / "conversations.db")

    store.create_conversation("conversation-1", "First")
    store.create_conversation("conversation-2", "Second")

    conversations = store.list_conversations()

    assert len(conversations) == 2
    assert {item.id for item in conversations} == {
        "conversation-1",
        "conversation-2",
    }


def test_unknown_conversation_returns_none(tmp_path):
    store = ConversationStore(tmp_path / "conversations.db")

    assert store.get_conversation("missing") is None
    assert store.get_messages("missing") == ()


def test_duplicate_message_id_is_rejected(tmp_path):
    store = ConversationStore(tmp_path / "conversations.db")
    message = make_message()

    store.add_message(message)

    with pytest.raises(sqlite3.IntegrityError):
        store.add_message(message)


def test_invalid_history_limit_is_rejected(tmp_path):
    store = ConversationStore(tmp_path / "conversations.db")

    with pytest.raises(ValueError):
        store.get_messages("conversation-1", limit=0)


def test_invalid_conversation_limit_is_rejected(tmp_path):
    store = ConversationStore(tmp_path / "conversations.db")

    with pytest.raises(ValueError):
        store.list_conversations(limit=0)


def test_invalid_message_is_rejected(tmp_path):
    store = ConversationStore(tmp_path / "conversations.db")

    with pytest.raises(ValueError, match="Message"):
        store.add_message("not a message")
