from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4


class MessageRole(str, Enum):
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"


@dataclass(frozen=True, slots=True)
class Message:
    role: MessageRole
    content: str
    conversation_id: str
    id: str = field(default_factory=lambda: str(uuid4()))
    created_at: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    metadata: dict[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.role, MessageRole):
            raise ValueError("role must be a MessageRole")

        if not isinstance(self.content, str) or not self.content.strip():
            raise ValueError("content must be a non-empty string")

        for name, value in (
            ("id", self.id),
            ("conversation_id", self.conversation_id),
        ):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string")

        if not isinstance(self.created_at, datetime):
            raise ValueError("created_at must be a datetime")

        if self.created_at.tzinfo is None:
            raise ValueError("created_at must be timezone-aware")

        if not isinstance(self.metadata, dict):
            raise ValueError("metadata must be a dictionary")

        if not all(isinstance(key, str) for key in self.metadata):
            raise ValueError("metadata keys must be strings")
