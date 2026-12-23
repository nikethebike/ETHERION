from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import uuid4


@dataclass(frozen=True, slots=True)
class Event:
    name: str
    payload: dict[str, object] = field(default_factory=dict)
    id: str = field(default_factory=lambda: str(uuid4()))
    correlation_id: str | None = None
    occurred_at: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("name must be a non-empty string")

        if not isinstance(self.id, str) or not self.id.strip():
            raise ValueError("id must be a non-empty string")

        if self.correlation_id is not None:
            if (
                not isinstance(self.correlation_id, str)
                or not self.correlation_id.strip()
            ):
                raise ValueError(
                    "correlation_id must be None or a non-empty string"
                )

        if not isinstance(self.payload, dict):
            raise ValueError("payload must be a dictionary")

        if not all(isinstance(key, str) for key in self.payload):
            raise ValueError("payload keys must be strings")

        if not isinstance(self.occurred_at, datetime):
            raise ValueError("occurred_at must be a datetime")

        if self.occurred_at.tzinfo is None:
            raise ValueError("occurred_at must be timezone-aware")
