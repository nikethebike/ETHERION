import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from enum import Enum
from typing import Protocol
from uuid import uuid4

from etherion_contracts import Event, Message

from .context import ContextBuilder, ConversationContext
from .token_budget import TokenBudgetManager


class MessageStore(Protocol):
    def add_message(self, message: Message) -> Message:
        ...


class RuntimeState(str, Enum):
    RECEIVED = "received"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass(frozen=True, slots=True)
class RuntimeRequest:
    message: Message
    id: str = field(default_factory=lambda: str(uuid4()))

    def __post_init__(self) -> None:
        if not isinstance(self.message, Message):
            raise ValueError("message must be a Message")

        if not isinstance(self.id, str) or not self.id.strip():
            raise ValueError("id must be a non-empty string")


@dataclass(frozen=True, slots=True)
class RuntimeResult:
    request_id: str
    state: RuntimeState
    response: Message | None = None
    error: str | None = None


RequestHandler = Callable[[ConversationContext], Awaitable[Message]]


class EtherionRuntime:
    """Coordinates request processing independently of the model provider."""

    def __init__(
        self,
        handler: RequestHandler,
        event_bus=None,
        conversation_store: MessageStore | None = None,
        context_builder: ContextBuilder | None = None,
        token_budget_manager: TokenBudgetManager | None = None,
    ) -> None:
        if not callable(handler):
            raise ValueError("handler must be callable")

        self._handler = handler
        self._event_bus = event_bus
        self._conversation_store = conversation_store
        self._context_builder = context_builder or ContextBuilder(
            store=conversation_store
        )
        self._token_budget_manager = token_budget_manager
        self._states: dict[str, RuntimeState] = {}
        self._tasks: dict[str, asyncio.Task[RuntimeResult]] = {}

    def get_state(self, request_id: str) -> RuntimeState | None:
        return self._states.get(request_id)

    async def submit(self, request: RuntimeRequest) -> RuntimeResult:
        if not isinstance(request, RuntimeRequest):
            raise ValueError("request must be a RuntimeRequest")

        if request.id in self._states:
            raise ValueError(f"request already submitted: {request.id}")

        self._states[request.id] = RuntimeState.RECEIVED

        task = asyncio.current_task()
        if task is not None:
            self._tasks[request.id] = task

        try:
            await self._publish(
                "request.received",
                request,
                {"conversation_id": request.message.conversation_id},
            )

            if self._conversation_store is not None:
                self._conversation_store.add_message(request.message)

            self._states[request.id] = RuntimeState.PROCESSING

            await self._publish(
                "request.started",
                request,
                {"state": RuntimeState.PROCESSING.value},
            )

            context = self._context_builder.build(request.message)

            if self._token_budget_manager is not None:
                budgeted = self._token_budget_manager.fit(context)
                context = budgeted.context

                await self._publish(
                    "request.context_budgeted",
                    request,
                    {
                        "input_tokens": budgeted.input_tokens,
                        "available_input_tokens": budgeted.available_input_tokens,
                        "reserved_output_tokens": budgeted.reserved_output_tokens,
                        "dropped_message_count": len(budgeted.dropped_message_ids),
                    },
                )

            response = await self._handler(context)

            if not isinstance(response, Message):
                raise TypeError("handler must return a Message")

            if response.role.value != "assistant":
                raise ValueError("handler response must have assistant role")

            if response.conversation_id != request.message.conversation_id:
                raise ValueError(
                    "handler response conversation_id must match request"
                )

            if self._conversation_store is not None:
                self._conversation_store.add_message(response)

            self._states[request.id] = RuntimeState.COMPLETED

            await self._publish(
                "request.completed",
                request,
                {"response_id": response.id},
            )

            return RuntimeResult(
                request_id=request.id,
                state=RuntimeState.COMPLETED,
                response=response,
            )

        except asyncio.CancelledError:
            self._states[request.id] = RuntimeState.CANCELLED

            await self._publish(
                "request.cancelled",
                request,
                {"state": RuntimeState.CANCELLED.value},
            )
            raise

        except Exception as error:
            self._states[request.id] = RuntimeState.FAILED

            await self._publish(
                "request.failed",
                request,
                {
                    "error_type": type(error).__name__,
                    "error": str(error),
                },
            )

            return RuntimeResult(
                request_id=request.id,
                state=RuntimeState.FAILED,
                error=str(error),
            )

        finally:
            self._tasks.pop(request.id, None)

    async def cancel(self, request_id: str) -> bool:
        task = self._tasks.get(request_id)

        if task is None or task.done():
            return False

        task.cancel()
        return True

    async def _publish(
        self,
        event_name: str,
        request: RuntimeRequest,
        payload: dict[str, object],
    ) -> None:
        if self._event_bus is None:
            return

        event = Event(
            name=event_name,
            payload={
                "request_id": request.id,
                **payload,
            },
            correlation_id=request.id,
        )

        await self._event_bus.publish(event)
