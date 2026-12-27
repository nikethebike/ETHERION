"""Gate locally transcribed speech before invoking the assistant."""

import asyncio
import re
from collections.abc import Awaitable, Callable
from contextlib import aclosing

from .asr import NoSpeech
from .audio_input import SoundDeviceAudioInput
from .contracts import SpeechRecognizer
from .vad import EnergyVAD

# Zipformer also transcribes the unstressed и in Эфирион as е.
_NAME = re.compile(r"^[\s«\"“]*(?:эф[ие]рион|марк)(?=$|[\s,.!?…:;»\"”])", re.I)
FOLLOW_UP_SECONDS = 8
_STOP_COMMANDS = {"стоп", "остановись"}
_STANDBY_COMMANDS = {
    "спасибо", "достаточно", "спасибо достаточно", "режим ожидания",
    "перейди в режим ожидания",
    "режем ожидания",  # Zipformer variant observed on the spoken command.
}


def _intent_text(request: str) -> str:
    return " ".join(re.findall(r"\w+", request.casefold()))


def command(text: str, *, addressed: bool = False) -> str | None:
    """None ignores the utterance. An empty command requests acknowledgement."""
    match = _NAME.match(text)
    if match:
        return text[match.end():].lstrip(' ,.!?…:;»"”\t\r\n—–').strip()
    return text.strip() if addressed else None


async def listen(
    microphone: SoundDeviceAudioInput,
    recognizer: SpeechRecognizer,
    respond: Callable[[str], Awaitable[bool | None]],
    *,
    barge_in: bool = False,
    on_standby: Callable[[], Awaitable[None]] | None = None,
    on_stop: Callable[[], None] | None = None,
) -> None:
    detector = EnergyVAD()
    loop = asyncio.get_running_loop()
    ready_at = None

    async def answer(request: str) -> None:
        nonlocal ready_at
        if await respond(request) is not False:
            ready_at = loop.time()
            print(f"Можно продолжить без имени в течение {FOLLOW_UP_SECONDS} с.", flush=True)

    while True:
        active = None
        if ready_at is None:
            print("Жду «Эфирион» или «Марк»…", flush=True)
        async with asyncio.TaskGroup() as replies, aclosing(microphone.utterances(detector)) as segments:
            async for started, audio in segments:
                # A segment that began during playback still requires a name,
                # even if transcription completes after the reply ends.
                addressed = ready_at is not None and 0 <= started - ready_at <= FOLLOW_UP_SECONDS
                try:
                    result = await recognizer.transcribe(audio)
                except NoSpeech:
                    continue
                request = command(result.text, addressed=addressed)
                if request is None:
                    continue

                if active is not None and not active.done():
                    active.cancel()
                    # Release the audio device and model stream before replying.
                    await asyncio.wait({active})
                    print("\nОтвет прерван.", flush=True)
                ready_at = None
                intent = _intent_text(request)
                if intent in _STOP_COMMANDS:
                    if on_stop is not None:
                        on_stop()
                    print("Жду «Эфирион» или «Марк»…", flush=True)
                    continue
                standby = intent in _STANDBY_COMMANDS
                if standby or not barge_in or not request:
                    break
                active = replies.create_task(answer(request))
            else:
                if active is not None:
                    active.cancel()
                return

        # Keep acknowledgements and sign-offs out of the microphone.
        if standby:
            if on_standby is not None:
                await on_standby()
        else:
            await answer(request)


async def push_to_talk(
    microphone: SoundDeviceAudioInput,
    recognizer: SpeechRecognizer,
    respond: Callable[[str], Awaitable[bool | None]],
) -> None:
    """Open the microphone for one utterance per Enter keypress."""
    while True:
        try:
            action = input("Enter — записать фразу, /exit — выйти > ").strip()
        except EOFError:
            return
        if action == "/exit":
            return
        if action:
            continue

        print("Настраиваю микрофон…", flush=True)
        capture = microphone.utterances(
            EnergyVAD(), on_ready=lambda: print("Говорите…", flush=True)
        )
        async with aclosing(capture) as segments:
            try:
                async with asyncio.timeout(30):
                    _, audio = await anext(segments)
            except TimeoutError:
                print("Время записи истекло.")
                continue
            except StopAsyncIteration:
                return

        try:
            result = await recognizer.transcribe(audio)
        except NoSpeech:
            print("Речь не распознана.")
            continue
        request = command(result.text, addressed=True)
        if request:
            await respond(request)
