import asyncio

import pytest

from etherion_contracts import Event
from etherion_engine import EventBus


def test_event_is_delivered_to_subscriber():
    async def scenario():
        bus = EventBus()
        received = []

        async def handler(event):
            received.append(event)

        bus.subscribe("request.received", handler)

        event = Event(name="request.received")
        errors = await bus.publish(event)

        assert errors == ()
        assert received == [event]

    asyncio.run(scenario())


def test_event_is_delivered_to_all_subscribers():
    async def scenario():
        bus = EventBus()
        received = []

        async def first(event):
            received.append("first")

        async def second(event):
            received.append("second")

        bus.subscribe("request.received", first)
        bus.subscribe("request.received", second)

        await bus.publish(Event(name="request.received"))

        assert received == ["first", "second"]

    asyncio.run(scenario())


def test_unrelated_event_is_not_delivered():
    async def scenario():
        bus = EventBus()
        received = []

        async def handler(event):
            received.append(event)

        bus.subscribe("system.started", handler)

        await bus.publish(Event(name="request.received"))

        assert received == []

    asyncio.run(scenario())


def test_unsubscribe_stops_delivery():
    async def scenario():
        bus = EventBus()
        received = []

        async def handler(event):
            received.append(event)

        unsubscribe = bus.subscribe("request.received", handler)

        assert unsubscribe() is True
        assert unsubscribe() is False

        await bus.publish(Event(name="request.received"))

        assert received == []
        assert bus.subscriber_count("request.received") == 0

    asyncio.run(scenario())


def test_subscriber_error_does_not_stop_other_subscribers():
    async def scenario():
        bus = EventBus()
        received = []

        async def failing_handler(event):
            raise RuntimeError("subscriber failed")

        async def working_handler(event):
            received.append(event)

        bus.subscribe("request.received", failing_handler)
        bus.subscribe("request.received", working_handler)

        errors = await bus.publish(Event(name="request.received"))

        assert len(errors) == 1
        assert isinstance(errors[0], RuntimeError)
        assert str(errors[0]) == "subscriber failed"
        assert len(received) == 1

    asyncio.run(scenario())


def test_event_correlation_id_is_preserved():
    async def scenario():
        bus = EventBus()
        received = []

        async def handler(event):
            received.append(event.correlation_id)

        bus.subscribe("request.started", handler)

        await bus.publish(
            Event(
                name="request.started",
                correlation_id="request-123",
            )
        )

        assert received == ["request-123"]

    asyncio.run(scenario())


def test_subscriber_count():
    bus = EventBus()

    async def handler(event):
        pass

    bus.subscribe("system.started", handler)
    bus.subscribe("system.started", handler)

    assert bus.subscriber_count("system.started") == 2


def test_invalid_event_name_is_rejected():
    bus = EventBus()

    async def handler(event):
        pass

    with pytest.raises(ValueError, match="event_name"):
        bus.subscribe("", handler)


def test_invalid_published_value_is_rejected():
    async def scenario():
        bus = EventBus()

        with pytest.raises(ValueError, match="event must be an Event"):
            await bus.publish("not-an-event")

    asyncio.run(scenario())
