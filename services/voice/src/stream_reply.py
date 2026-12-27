"""Speak a streamed llama.cpp reply using the bundled Qwen TTS worker."""

import argparse
import asyncio
from itertools import cycle
from urllib.parse import urlsplit

from etherion_conversation import MemoryStore
from etherion_engine import LlamaCppProvider, ProviderError
from services.agent.desktop import APPS, DesktopSession
from services.agent.media import MediaSession, load_names
from services.tts.tts_paths import DATA_DIR

from .acknowledgements import FAREWELL, PHRASES, prepare_acknowledgements
from .asr import RussianRecognizer
from .audio_input import SoundDeviceAudioInput
from .audio_output import SoundDeviceAudioOutput
from .dialogue import Dialogue
from .listener import listen, push_to_talk
from .streaming_pipeline import StreamingSpeechPipeline
from .tts_synthesizer import DEFAULT_PROFILE_ID, QwenSpeechSynthesizer
from .tts_worker_client import QwenTTSWorkerClient


async def speak(
    prompt: str | None, base_url: str, model: str, profile: str,
    stream_audio: bool = False, *, microphone: bool = False, check_wake: bool = False,
    press_to_talk: bool = False, barge_in: bool = False, no_memory: bool = False,
    apps: set[str] | None = None, media: bool = False,
) -> None:
    desktop = None
    if apps is not None and not check_wake:
        from services.agent.windows import WindowsDesktop

        desktop = DesktopSession(WindowsDesktop(), apps, DATA_DIR / "logs" / "desktop.jsonl")
        print("Разрешённые приложения:", ", ".join(sorted(desktop.allowed)), flush=True)
    echo = None
    if barge_in:
        from .echo import EchoSuppressor

        echo = EchoSuppressor()
    if microphone or check_wake or press_to_talk:
        recognizer = RussianRecognizer()
        source = SoundDeviceAudioInput(filter_frame=echo.process) if echo else SoundDeviceAudioInput()
        if check_wake:
            phrases = cycle(PHRASES)

            async def report(request: str) -> None:
                print("Команда принята" if request else next(phrases), flush=True)

            async def report_standby() -> None:
                print(FAREWELL, flush=True)

            await listen(source, recognizer, report, on_standby=report_standby)
            return

    output = SoundDeviceAudioOutput(reference=echo.reference) if echo else SoundDeviceAudioOutput()
    media_session = None
    if media:
        try:
            from services.agent.windows_media import WindowsMedia
        except ImportError as error:
            raise SystemExit("Install services/voice/requirements-media.txt to use --media") from error
        media_session = MediaSession(
            WindowsMedia(output.prepare_route), DATA_DIR / "logs" / "desktop.jsonl",
            names=load_names(DATA_DIR / "config" / "audio-outputs.json"),
        )
    provider = LlamaCppProvider(base_url=base_url, model=model)

    async with QwenTTSWorkerClient() as client:
        await client.prepare(profile)
        synth = QwenSpeechSynthesizer(client, profile_id=profile, stream_audio=stream_audio)
        pipeline = StreamingSpeechPipeline(synth, output, split_clauses=stream_audio)
        memory = None
        if not no_memory and urlsplit(base_url).hostname in {"localhost", "127.0.0.1", "::1"}:
            memory = MemoryStore(DATA_DIR / "memory" / "personal.sqlite3")
        else:
            print("Долговременная память отключена.", flush=True)
        dialogue = Dialogue(provider, pipeline, memory=memory, desktop=desktop, media=media_session)
        if microphone or press_to_talk:
            replies = cycle(await prepare_acknowledgements(synth)) if microphone else None

            farewell = None

            async def sign_off() -> None:
                nonlocal farewell
                dialogue.cancel_pending()
                if farewell is None:
                    farewell, = await prepare_acknowledgements(synth, (FAREWELL,))
                await output.play(farewell)

            async def respond(request: str) -> bool | None:
                if not request and replies is not None:
                    await output.play(next(replies))
                    return
                if request.casefold().rstrip(".!?") == "начни новый диалог":
                    dialogue.clear()
                    print("История очищена.", flush=True)
                    await output.play(await synth.synthesize("Начинаем новый диалог, сэр."))
                    return
                try:
                    await dialogue.reply(request)
                except ProviderError:
                    print("Не удалось получить ответ. Проверьте сервер llama.cpp.", flush=True)
                    return False

            if press_to_talk:
                await push_to_talk(source, recognizer, respond)
            else:
                await listen(
                    source, recognizer, respond, barge_in=barge_in, on_standby=sign_off,
                    on_stop=dialogue.cancel_pending,
                )
            return

        if prompt is not None:
            await dialogue.reply(prompt)
            return

        while True:
            try:
                question = input("ETHERION > ").strip()
            except EOFError:
                return
            if not question or question == "/exit":
                return
            if question == "/clear":
                dialogue.clear()
                print("История очищена.")
                continue
            await dialogue.reply(question)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("prompt", nargs="?", help="Omit for multiple requests")
    mode.add_argument("--listen", action="store_true", help="Listen for Эфирион or Марк")
    mode.add_argument("--push-to-talk", action="store_true", help="Press Enter to record one question")
    mode.add_argument("--check-wake", action="store_true", help="Check activation without LLM or TTS")
    parser.add_argument("--barge-in", action="store_true",
                        help="Keep listening during replies with --listen (use headphones)")
    parser.add_argument("--media", action="store_true", help="Enable Windows playback, volume and output routing")
    parser.add_argument("--apps", action="store_true", help="Enable registered Windows desktop actions")
    parser.add_argument("--allow-app", action="append", choices=sorted(APPS),
                        help="Restrict --apps to these applications. Repeat to select more than one.")
    parser.add_argument("--no-memory", action="store_true", help="Disable personal memory for this session")
    parser.add_argument("--base-url", default="http://127.0.0.1:8080")
    parser.add_argument("--model", default="etherion-qwen3-8b")
    parser.add_argument("--profile", default=DEFAULT_PROFILE_ID)
    parser.add_argument("--stream-audio", action="store_true",
                        help="Send PCM directly, with early decoding for VoiceDesign")
    args = parser.parse_args()
    if args.allow_app and not args.apps:
        parser.error("--allow-app requires --apps")
    if (args.apps or args.media) and args.check_wake:
        parser.error("--check-wake cannot run desktop actions")
    if args.barge_in and not args.listen:
        parser.error("--barge-in requires --listen")
    try:
        asyncio.run(speak(
            args.prompt, args.base_url, args.model, args.profile, args.stream_audio,
            microphone=args.listen, check_wake=args.check_wake, press_to_talk=args.push_to_talk,
            barge_in=args.barge_in, no_memory=args.no_memory,
            apps=set(args.allow_app or APPS) if args.apps else None, media=args.media,
        ))
    except KeyboardInterrupt:
        print()
