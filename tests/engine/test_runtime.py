import asyncio

import pytest

from etherion_contracts import Message, MessageRole
from etherion_engine import (
    EtherionRuntime,
    EventBus,
    RuntimeRequest,
    RuntimeState,
    TokenBudgetManager,
)


def make_user_message(content="Hello", conversation_id="conversation-1"):
    return Message(
        role=MessageRole.USER,
        content=content,
        conversation_id=conversation_id,
    )


def make_assistant_message(content="Hello back", conversation_id="conversation-1"):
    return Message(
        role=MessageRole.ASSISTANT,
        content=content,
        conversation_id=conversation_id,
    )


def test_runtime_completes_request():
    async def scenario():
        async def handler(message):
            return make_assistant_message(conversation_id=message.conversation_id)

        runtime = EtherionRuntime(handler)
        request = RuntimeRequest(make_user_message())

        result = await runtime.submit(request)

        assert result.request_id == request.id
        assert result.state is RuntimeState.COMPLETED
        assert result.response.role is MessageRole.ASSISTANT
        assert runtime.get_state(request.id) is RuntimeState.COMPLETED

    asyncio.run(scenario())


def test_runtime_publishes_lifecycle_events():
    async def scenario():
        bus = EventBus()
        received = []

        async def observer(event):
            received.append(event)

        for name in (
            "request.received",
            "request.started",
            "request.completed",
        ):
            bus.subscribe(name, observer)

        async def handler(message):
            return make_assistant_message(conversation_id=message.conversation_id)

        runtime = EtherionRuntime(handler, bus)
        request = RuntimeRequest(make_user_message())

        await runtime.submit(request)

        assert [event.name for event in received] == [
            "request.received",
            "request.started",
            "request.completed",
        ]
        assert all(event.correlation_id == request.id for event in received)
        assert all(event.payload["request_id"] == request.id for event in received)

    asyncio.run(scenario())


def test_runtime_handles_handler_failure():
    async def scenario():
        async def handler(message):
            raise RuntimeError("model unavailable")

        runtime = EtherionRuntime(handler)
        request = RuntimeRequest(make_user_message())

        result = await runtime.submit(request)

        assert result.state is RuntimeState.FAILED
        assert result.error == "model unavailable"
        assert runtime.get_state(request.id) is RuntimeState.FAILED

    asyncio.run(scenario())


def test_runtime_rejects_non_message_response():
    async def scenario():
        async def handler(message):
            return "invalid response"

        runtime = EtherionRuntime(handler)
        result = await runtime.submit(RuntimeRequest(make_user_message()))

        assert result.state is RuntimeState.FAILED
        assert "handler must return a Message" in result.error

    asyncio.run(scenario())


def test_runtime_rejects_wrong_role_response():
    async def scenario():
        async def handler(message):
            return make_user_message(content="Not an assistant response")

        runtime = EtherionRuntime(handler)
        result = await runtime.submit(RuntimeRequest(make_user_message()))

        assert result.state is RuntimeState.FAILED
        assert "assistant role" in result.error

    asyncio.run(scenario())


def test_runtime_rejects_wrong_conversation_response():
    async def scenario():
        async def handler(message):
            return make_assistant_message(conversation_id="other-conversation")

        runtime = EtherionRuntime(handler)
        result = await runtime.submit(RuntimeRequest(make_user_message()))

        assert result.state is RuntimeState.FAILED
        assert "conversation_id" in result.error

    asyncio.run(scenario())


def test_runtime_rejects_duplicate_request_id():
    async def scenario():
        async def handler(message):
            return make_assistant_message(conversation_id=message.conversation_id)

        runtime = EtherionRuntime(handler)
        request = RuntimeRequest(make_user_message())

        await runtime.submit(request)

        with pytest.raises(ValueError, match="already submitted"):
            await runtime.submit(request)

    asyncio.run(scenario())


def test_runtime_isolates_parallel_requests():
    async def scenario():
        async def handler(message):
            await asyncio.sleep(0.01)
            return make_assistant_message(
                content=f"Reply to: {message.content}",
                conversation_id=message.conversation_id,
            )

        runtime = EtherionRuntime(handler)

        first = RuntimeRequest(make_user_message("First"))
        second = RuntimeRequest(make_user_message("Second"))

        results = await asyncio.gather(
            runtime.submit(first),
            runtime.submit(second),
        )

        assert all(result.state is RuntimeState.COMPLETED for result in results)
        assert results[0].response.content == "Reply to: First"
        assert results[1].response.content == "Reply to: Second"

    asyncio.run(scenario())


def test_runtime_cancels_active_request():
    async def scenario():
        started = asyncio.Event()

        async def handler(message):
            started.set()
            await asyncio.Event().wait()

        runtime = EtherionRuntime(handler)
        request = RuntimeRequest(make_user_message())

        task = asyncio.create_task(runtime.submit(request))
        await started.wait()

        assert await runtime.cancel(request.id) is True

        with pytest.raises(asyncio.CancelledError):
            await task

        assert runtime.get_state(request.id) is RuntimeState.CANCELLED
        assert await runtime.cancel(request.id) is False

    asyncio.run(scenario())


def test_runtime_ignores_subscriber_failure():
    async def scenario():
        bus = EventBus()

        async def broken_observer(event):
            raise RuntimeError("observer failure")

        bus.subscribe("request.completed", broken_observer)

        async def handler(message):
            return make_assistant_message(conversation_id=message.conversation_id)

        runtime = EtherionRuntime(handler, bus)
        result = await runtime.submit(RuntimeRequest(make_user_message()))

        assert result.state is RuntimeState.COMPLETED

    asyncio.run(scenario())


def test_runtime_rejects_invalid_request():
    async def scenario():
        async def handler(message):
            return make_assistant_message(conversation_id=message.conversation_id)

        runtime = EtherionRuntime(handler)

        with pytest.raises(ValueError, match="RuntimeRequest"):
            await runtime.submit("invalid")

    asyncio.run(scenario())

def test_runtime_persists_user_and_assistant_messages(tmp_path):
    from etherion_conversation import ConversationStore

    async def scenario():
        store = ConversationStore(tmp_path / "runtime.db")

        async def handler(message):
            return make_assistant_message(
                content="Persisted reply",
                conversation_id=message.conversation_id,
            )

        runtime = EtherionRuntime(
            handler,
            conversation_store=store,
        )

        user_message = make_user_message("Persist this")
        request = RuntimeRequest(user_message)

        result = await runtime.submit(request)

        history = store.get_messages(user_message.conversation_id)

        assert result.state is RuntimeState.COMPLETED
        assert result.response is not None
        assert len(history) == 2
        assert history[0].role is MessageRole.USER
        assert history[0].content == "Persist this"
        assert history[1].role is MessageRole.ASSISTANT
        assert history[1].content == "Persisted reply"

    asyncio.run(scenario())


def test_runtime_persists_user_message_when_handler_fails(tmp_path):
    from etherion_conversation import ConversationStore

    async def scenario():
        store = ConversationStore(tmp_path / "runtime.db")

        async def handler(message):
            raise RuntimeError("model unavailable")

        runtime = EtherionRuntime(
            handler,
            conversation_store=store,
        )

        user_message = make_user_message("Remember this request")
        result = await runtime.submit(RuntimeRequest(user_message))

        history = store.get_messages(user_message.conversation_id)

        assert result.state is RuntimeState.FAILED
        assert len(history) == 1
        assert history[0].role is MessageRole.USER
        assert history[0].content == "Remember this request"

    asyncio.run(scenario())


def test_runtime_does_not_persist_invalid_assistant_response(tmp_path):
    from etherion_conversation import ConversationStore

    async def scenario():
        store = ConversationStore(tmp_path / "runtime.db")

        async def handler(message):
            return make_user_message(
                content="Invalid role",
                conversation_id=message.conversation_id,
            )

        runtime = EtherionRuntime(
            handler,
            conversation_store=store,
        )

        user_message = make_user_message()
        result = await runtime.submit(RuntimeRequest(user_message))

        history = store.get_messages(user_message.conversation_id)

        assert result.state is RuntimeState.FAILED
        assert len(history) == 1
        assert history[0].role is MessageRole.USER

    asyncio.run(scenario())


class LengthTokenCounter:
    def count(self, text):
        return len(text)



def test_runtime_passes_full_context_when_budget_allows(tmp_path):
    from etherion_conversation import ConversationStore

    async def scenario():
        store = ConversationStore(tmp_path / "budget-full.db")
        conversation_id = "budget-full"

        previous = make_user_message("previous", conversation_id)
        store.add_message(previous)

        received_contexts = []

        async def handler(context):
            received_contexts.append(context)
            return make_assistant_message(
                conversation_id=context.conversation_id
            )

        manager = TokenBudgetManager(
            token_counter=LengthTokenCounter(),
            max_context_tokens=1000,
            reserved_output_tokens=100,
        )

        runtime = EtherionRuntime(
            handler,
            conversation_store=store,
            token_budget_manager=manager,
        )

        current = make_user_message("current", conversation_id)
        result = await runtime.submit(RuntimeRequest(current))

        assert result.state is RuntimeState.COMPLETED
        assert len(received_contexts) == 1
        assert received_contexts[0].messages == (previous, current)

    asyncio.run(scenario())


def test_runtime_trims_old_history_before_handler(tmp_path):
    from etherion_conversation import ConversationStore

    async def scenario():
        store = ConversationStore(tmp_path / "budget-trim.db")
        conversation_id = "budget-trim"

        oldest = make_user_message("x", conversation_id)
        recent = make_assistant_message("y", conversation_id)

        store.add_message(oldest)
        store.add_message(recent)

        received_contexts = []

        async def handler(context):
            received_contexts.append(context)
            return make_assistant_message(
                conversation_id=context.conversation_id
            )

        manager = TokenBudgetManager(
            token_counter=LengthTokenCounter(),
            max_context_tokens=32,
            reserved_output_tokens=5,
        )

        runtime = EtherionRuntime(
            handler,
            conversation_store=store,
            token_budget_manager=manager,
        )

        current = make_user_message("z", conversation_id)
        result = await runtime.submit(RuntimeRequest(current))

        assert result.state is RuntimeState.COMPLETED
        assert len(received_contexts) == 1
        assert received_contexts[0].messages == (recent, current)
        assert oldest.id not in {
            message.id for message in received_contexts[0].messages
        }

    asyncio.run(scenario())


def test_runtime_fails_when_mandatory_context_exceeds_budget():
    async def scenario():
        handler_called = False

        async def handler(context):
            nonlocal handler_called
            handler_called = True
            return make_assistant_message(
                conversation_id=context.conversation_id
            )

        manager = TokenBudgetManager(
            token_counter=LengthTokenCounter(),
            max_context_tokens=20,
            reserved_output_tokens=5,
        )

        runtime = EtherionRuntime(
            handler,
            token_budget_manager=manager,
        )

        request = RuntimeRequest(
            make_user_message("x" * 100)
        )

        result = await runtime.submit(request)

        assert result.state is RuntimeState.FAILED
        assert "Mandatory context requires" in result.error
        assert handler_called is False
        assert runtime.get_state(request.id) is RuntimeState.FAILED

    asyncio.run(scenario())
