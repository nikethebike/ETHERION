from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class Conversation:
    id: str
    title: str | None
    created_at: datetime
    updated_at: datetime
    message_count: int
