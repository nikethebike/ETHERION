import pytest

from etherion_contracts import Message, MessageRole
from etherion_engine import (
    ContextBudgetExceeded,
    ContextBuilder,
    TokenBudgetManager,
    TokenizerAdapter,
)


class CharacterCounter:
    def count(self, text: str) -> int:
        return len(text)


def make_message(content, role=MessageRole.USER, message_id=None):
    kwargs = {"id": message_id} if message_id else {}

    return Message(
        role=role,
        content=content,
        conversation_id="budget-test",
        **kwargs,
    )


def make_context(messages):
    return ContextBuilder().build(messages[-1]).__class__(
        current_message=messages[-1],
        messages=tuple(messages),
    )


def make_manager(
    max_context=100,
    output=20,
    per_message=0,
    reply_overhead=0,
):
    return TokenBudgetManager(
        token_counter=CharacterCounter(),
        max_context_tokens=max_context,
        reserved_output_tokens=output,
        tokens_per_message=per_message,
        reply_overhead_tokens=reply_overhead,
    )


def test_budget_keeps_all_messages_when_they_fit():
    messages = [
        make_message("Earlier"),
        make_message("Current", message_id="current"),
    ]

    result = make_manager().fit(make_context(messages))

    assert result.context.messages == tuple(messages)
    assert result.dropped_message_ids == ()
    assert result.input_tokens <= result.available_input_tokens


def test_budget_drops_oldest_messages_first():
    messages = [
        make_message("oldest"),
        make_message("middle"),
        make_message("current", message_id="current"),
    ]

    result = make_manager(
        max_context=30,
        output=5,
    ).fit(make_context(messages))

    assert result.context.messages == tuple(messages[-2:])
    assert result.dropped_message_ids == (messages[0].id,)


def test_budget_preserves_system_and_current_messages():
    messages = [
        make_message("rules", MessageRole.SYSTEM, "system"),
        make_message("old history"),
        make_message("now", message_id="current"),
    ]

    result = make_manager(
        max_context=25,
        output=5,
    ).fit(make_context(messages))

    assert result.context.messages == (
        messages[0],
        messages[2],
    )
    assert messages[1].id in result.dropped_message_ids


def test_budget_raises_when_mandatory_messages_do_not_fit():
    current = make_message(
        "this request is too long",
        message_id="current",
    )

    with pytest.raises(ContextBudgetExceeded):
        make_manager(
            max_context=10,
            output=5,
        ).fit(make_context([current]))


def test_budget_reserves_output_tokens():
    current = make_message("hello", message_id="current")

    result = make_manager(
        max_context=30,
        output=10,
    ).fit(make_context([current]))

    assert result.available_input_tokens == 20
    assert result.reserved_output_tokens == 10
    assert result.input_tokens <= 20


def test_budget_rejects_invalid_context():
    with pytest.raises(ValueError, match="ConversationContext"):
        make_manager().fit("invalid")


@pytest.mark.parametrize(
    "kwargs",
    [
        {"max_context_tokens": 0, "reserved_output_tokens": 0},
        {"max_context_tokens": 10, "reserved_output_tokens": 10},
        {"max_context_tokens": 10, "reserved_output_tokens": -1},
        {
            "max_context_tokens": 10,
            "reserved_output_tokens": 1,
            "tokens_per_message": -1,
        },
    ],
)
def test_budget_rejects_invalid_configuration(kwargs):
    with pytest.raises(ValueError):
        TokenBudgetManager(CharacterCounter(), **kwargs)


def test_tokenizer_adapter_counts_encoded_ids():
    class FakeEncoding:
        ids = [1, 2, 3]

    class FakeTokenizer:
        def encode(self, text, add_special_tokens=True):
            assert text == "hello"
            assert add_special_tokens is False
            return FakeEncoding()

    assert TokenizerAdapter(FakeTokenizer()).count("hello") == 3


def test_tokenizer_adapter_rejects_non_string_input():
    class FakeTokenizer:
        def encode(self, text, add_special_tokens=True):
            return type(
                "Encoding",
                (),
                {"ids": []},
            )()

    adapter = TokenizerAdapter(FakeTokenizer())

    with pytest.raises(ValueError, match="text"):
        adapter.count(123)
