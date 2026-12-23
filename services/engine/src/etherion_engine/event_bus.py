from collections.abc import Awaitable, Callable
from uuid import uuid4

from etherion_contracts import Event


EventHandler = Callable[[Event], Awaitable[None]]
Unsubscribe = Callable[[], bool]


class EventBus:
    """In-process asynchronous event dispatcher."""

    def __init__(self) -> None:
        self._subscribers: dict[str, dict[str, EventHandler]] = {}

    def subscribe(self, event_name: str, handler: EventHandler) -> Unsubscribe:
        if not isinstance(event_name, str) or not event_name.strip():
            raise ValueError("event_name must be a non-empty string")

        if not callable(handler):
            raise ValueError("handler must be callable")

        subscription_id = str(uuid4())

        self._subscribers.setdefault(event_name, {})[
            subscription_id
        ] = handler

        def unsubscribe() -> bool:
            subscribers = self._subscribers.get(event_name)

            if subscribers is None:
                return False

            removed = subscribers.pop(subscription_id, None) is not None

            if not subscribers:
                self._subscribers.pop(event_name, None)

            return removed

        return unsubscribe

    async def publish(self, event: Event) -> tuple[Exception, ...]:
        if not isinstance(event, Event):
            raise ValueError("event must be an Event")

        subscribers = tuple(
            self._subscribers.get(event.name, {}).values()
        )

        errors: list[Exception] = []

        for handler in subscribers:
            try:
                await handler(event)
            except Exception as error:
                errors.append(error)

        return tuple(errors)

    def subscriber_count(self, event_name: str) -> int:
        return len(self._subscribers.get(event_name, {}))
