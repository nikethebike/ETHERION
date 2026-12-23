from dataclasses import dataclass
from typing import Protocol

from etherion_contracts import Message, MessageRole


class ConversationHistory(Protocol):
    def get_messages(
        self,
        conversation_id: str,
        limit: int | None = None,
    ) -> tuple[Message, ...]:
        ...


@dataclass(frozen=True, slots=True)
class ConversationContext:
    current_message: Message
    messages: tuple[Message, ...]

    @property
    def content(self) -> str:
        return self.current_message.content

    @property
    def role(self) -> MessageRole:
        return self.current_message.role

    @property
    def conversation_id(self) -> str:
        return self.current_message.conversation_id

    @property
    def id(self) -> str:
        return self.current_message.id


class ContextBuilder:
    """Builds a bounded model context from conversation history."""

    def __init__(
        self,
        store: ConversationHistory | None = None,
        system_prompt: str | None = None,
        max_messages: int = 20,
    ) -> None:
        if max_messages < 1:
            raise ValueError("max_messages must be a positive integer")

        if system_prompt is not None:
            if not isinstance(system_prompt, str) or not system_prompt.strip():
                raise ValueError("system_prompt must be a non-empty string or None")

        self._store = store
        self._system_prompt = system_prompt
        self._max_messages = max_messages

    def build(self, message: Message) -> ConversationContext:
        if not isinstance(message, Message):
            raise ValueError("message must be a Message")

        history: tuple[Message, ...] = ()

        if self._store is not None:
            history = self._store.get_messages(
                message.conversation_id,
                limit=self._max_messages,
            )

        if not any(item.id == message.id for item in history):
            history = (*history, message)

        history = history[-self._max_messages:]

        if self._system_prompt is not None:
            system_message = Message(
                role=MessageRole.SYSTEM,
                content=self._system_prompt,
                conversation_id=message.conversation_id,
                id=f"system-{message.conversation_id}",
            )
            context_messages = (system_message, *history)
        else:
            context_messages = history

        return ConversationContext(
            current_message=message,
            messages=context_messages,
        )
