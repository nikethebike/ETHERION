"""Short-lived history shared by the interactive CLI input modes."""

from collections import deque
from contextlib import aclosing

from etherion_contracts import Message, MessageRole
from etherion_engine import ContextBuilder, LlamaCppProvider

from .streaming_pipeline import StreamingSpeechPipeline


class Dialogue:
    MAX_TURNS = 6
    # Conservative allowance for history on the documented 2048-token server.
    # Leave space for the system prompt, chat template and generated reply.
    HISTORY_BYTES = 800

    def __init__(self, provider: LlamaCppProvider, pipeline: StreamingSpeechPipeline):
        self._provider = provider
        self._pipeline = pipeline
        self._turns = deque(maxlen=self.MAX_TURNS)
        self._builder = ContextBuilder(
            store=self,
            max_messages=2 * self.MAX_TURNS + 1,
            system_prompt=(
                "You are Эфирион, a calm, discreet personal assistant. "
                "Answer in the user's language in short spoken sentences. Avoid markdown. "
                "In Russian use polite вы. Address the user naturally as сэр or господин, "
                "without repeating the title in every sentence. Answer direct questions promptly. "
                "Never claim an action was completed without confirmation."
            ),
        )

    def clear(self) -> None:
        self._turns.clear()

    def get_messages(self, conversation_id: str, limit: int | None = None) -> tuple[Message, ...]:
        history = tuple(
            message for turn in self._turns for message in turn
            if message.conversation_id == conversation_id
        )
        return history if limit is None else history[-limit:]

    async def reply(self, question: str) -> None:
        user = Message(role=MessageRole.USER, content=question, conversation_id="voice-cli")
        context = self._builder.build(user)
        parts = []

        async def fragments():
            async with aclosing(self._provider.stream(context)) as stream:
                async for fragment in stream:
                    parts.append(fragment)
                    print(fragment, end="", flush=True)
                    yield fragment
            print(flush=True)

        # Only commit a complete pair once playback has finished successfully.
        await self._pipeline.run(fragments())
        answer = "".join(parts).strip()
        if answer:
            assistant = Message(role=MessageRole.ASSISTANT, content=answer, conversation_id=user.conversation_id)
            self._turns.append((user, assistant))
            while sum(len(m.content.encode("utf-8")) for t in self._turns for m in t) > self.HISTORY_BYTES:
                self._turns.popleft()
