from dataclasses import dataclass
from typing import Protocol

from etherion_contracts import Message, MessageRole

from .context import ConversationContext


class TokenCounter(Protocol):
    def count(self, text: str) -> int:
        ...


class TokenizerAdapter:
    """Adapter for Hugging Face tokenizers.Tokenizer."""

    def __init__(self, tokenizer) -> None:
        if not callable(getattr(tokenizer, "encode", None)):
            raise ValueError("tokenizer must provide an encode method")
        self._tokenizer = tokenizer

    def count(self, text: str) -> int:
        if not isinstance(text, str):
            raise ValueError("text must be a string")
        return len(
            self._tokenizer.encode(
                text,
                add_special_tokens=False,
            ).ids
        )


@dataclass(frozen=True, slots=True)
class BudgetedContext:
    context: ConversationContext
    input_tokens: int
    available_input_tokens: int
    reserved_output_tokens: int
    dropped_message_ids: tuple[str, ...]


class ContextBudgetExceeded(ValueError):
    """Mandatory messages cannot fit into the configured token budget."""


class TokenBudgetManager:
    """Fits a conversation context into a model-specific token budget."""

    def __init__(
        self,
        token_counter: TokenCounter,
        max_context_tokens: int,
        reserved_output_tokens: int,
        tokens_per_message: int = 4,
        reply_overhead_tokens: int = 2,
    ) -> None:
        if not callable(getattr(token_counter, "count", None)):
            raise ValueError("token_counter must provide a count method")

        values = (
            ("max_context_tokens", max_context_tokens),
            ("reserved_output_tokens", reserved_output_tokens),
            ("tokens_per_message", tokens_per_message),
            ("reply_overhead_tokens", reply_overhead_tokens),
        )

        for name, value in values:
            if (
                not isinstance(value, int)
                or isinstance(value, bool)
                or value < 0
            ):
                raise ValueError(f"{name} must be a non-negative integer")

        if max_context_tokens < 1:
            raise ValueError("max_context_tokens must be positive")

        if reserved_output_tokens >= max_context_tokens:
            raise ValueError(
                "reserved_output_tokens must be smaller than max_context_tokens"
            )

        self._token_counter = token_counter
        self._max_context_tokens = max_context_tokens
        self._reserved_output_tokens = reserved_output_tokens
        self._tokens_per_message = tokens_per_message
        self._reply_overhead_tokens = reply_overhead_tokens

    def fit(self, context: ConversationContext) -> BudgetedContext:
        if not isinstance(context, ConversationContext):
            raise ValueError("context must be a ConversationContext")

        available = (
            self._max_context_tokens - self._reserved_output_tokens
        )

        mandatory = [
            message
            for message in context.messages
            if (
                message.role is MessageRole.SYSTEM
                or message.id == context.current_message.id
            )
        ]

        optional = [
            message
            for message in context.messages
            if (
                message.role is not MessageRole.SYSTEM
                and message.id != context.current_message.id
            )
        ]

        used = self._reply_overhead_tokens + sum(
            self._message_cost(message)
            for message in mandatory
        )

        if used > available:
            raise ContextBudgetExceeded(
                f"Mandatory context requires {used} tokens, "
                f"but only {available} are available"
            )

        selected_ids = {message.id for message in mandatory}
        dropped_ids = []

        # Keep the newest contiguous history that fits.
        for index in range(len(optional) - 1, -1, -1):
            message = optional[index]
            cost = self._message_cost(message)

            if used + cost > available:
                dropped_ids.extend(
                    item.id for item in optional[:index + 1]
                )
                break

            selected_ids.add(message.id)
            used += cost

        ordered = tuple(
            message
            for message in context.messages
            if message.id in selected_ids
        )

        fitted_context = ConversationContext(
            current_message=context.current_message,
            messages=ordered,
        )

        return BudgetedContext(
            context=fitted_context,
            input_tokens=used,
            available_input_tokens=available,
            reserved_output_tokens=self._reserved_output_tokens,
            dropped_message_ids=tuple(dropped_ids),
        )

    def _message_cost(self, message: Message) -> int:
        serialized = f"{message.role.value}\n{message.content}"

        return (
            self._tokens_per_message
            + self._token_counter.count(serialized)
        )
