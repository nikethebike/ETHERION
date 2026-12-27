"""Speak a streamed llama.cpp reply using the bundled Qwen TTS worker."""

import argparse
import asyncio
from contextlib import suppress
from itertools import cycle
from pathlib import Path
from urllib.parse import urlsplit

from etherion_conversation import MemoryStore
from etherion_engine import LlamaCppProvider, ProviderError
from services.agent import hardware
from services.agent.system import SystemSession, TemperatureAlerts
from services.agent.desktop import APPS, DesktopSession
from services.agent.file_scope import FileRefusal
from services.agent.files import FileSession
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


async def watch_temperatures(dialogue, alerts):
    missing = set()
    while True:
        try:
            values = await asyncio.to_thread(hardware.temperature_snapshot)
            for name in ("процессор", "видеокарта"):
                limit = alerts.cpu if name == "процессор" else alerts.gpu
                if limit and not any(k.startswith(name) and v is not None for k, v in values.items()):
                    if name not in missing:
                        print(f"Датчик недоступен — {name}.", flush=True)
                        missing.add(name)
                else:
                    missing.discard(name)
            before = alerts.hot.copy()
            message = alerts.update(values)
            if message and not await dialogue.warn(message):
                alerts.hot = before
        except (OSError, ImportError, RuntimeError, ProviderError) as error:
            print(f"Ошибка мониторинга — {error}", flush=True)
        await asyncio.sleep(30)


async def speak(
    prompt: str | None, base_url: str, model: str, profile: str,
    stream_audio: bool = False, *, microphone: bool = False, check_wake: bool = False,
    press_to_talk: bool = False, barge_in: bool = False, no_memory: bool = False,
    apps: set[str] | None = None, media: bool = False, folders: list[Path] | None = None,
    monitor=False, power=False, warn_cpu=None, warn_gpu=None,
) -> None:
    system = None
    if monitor or power:
        try:
            import win32security
            if monitor:
                import psutil
        except ImportError as error:
            raise SystemExit("Install services/voice/requirements-system.txt") from error
        system = SystemSession(DATA_DIR / "logs" / "desktop.jsonl", monitor=monitor, power=power)
    files = None
    if folders and not check_wake:
        try:
            files = FileSession(folders, DATA_DIR / "logs" / "desktop.jsonl")
        except (OSError, ValueError, FileRefusal) as error:
            raise SystemExit(f"Недоступная папка: {error}") from error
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
        dialogue = Dialogue(provider, pipeline, memory=memory, desktop=desktop, media=media_session,
                            files=files, system=system)
        if microphone or press_to_talk:
            replies = cycle(await prepare_acknowledgements(synth)) if microphone else None

            farewell = None

            async def sign_off() -> None:
                nonlocal farewell
                dialogue.cancel_pending()
                async with dialogue.speech_lock:
                    if farewell is None:
                        farewell, = await prepare_acknowledgements(synth, (FAREWELL,))
                    await output.play(farewell)

            async def respond(request: str) -> bool | None:
                if not request and replies is not None:
                    async with dialogue.speech_lock:
                        await output.play(next(replies))
                    return
                if request.casefold().rstrip(".!?") == "начни новый диалог":
                    dialogue.clear()
                    print("История очищена.", flush=True)
                    async with dialogue.speech_lock:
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
                watcher = None
                if monitor and (warn_cpu or warn_gpu):
                    watcher = asyncio.create_task(watch_temperatures(dialogue, TemperatureAlerts(warn_cpu, warn_gpu)))
                try:
                    await listen(
                        source, recognizer, respond, barge_in=barge_in, on_standby=sign_off,
                        on_stop=dialogue.cancel_pending,
                    )
                finally:
                    if watcher:
                        watcher.cancel()
                        with suppress(asyncio.CancelledError):
                            await watcher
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
    parser.add_argument("--allow-folder", action="append", type=Path,
                        help="Grant file commands access to a local folder. Repeat for more folders.")
    parser.add_argument("--monitor", action="store_true", help="Read system metrics on demand")
    parser.add_argument("--power", action="store_true", help="Allow confirmed shutdown, restart and sleep")
    parser.add_argument("--warn-cpu", type=int, metavar="C", help="CPU warning threshold with --monitor --listen")
    parser.add_argument("--warn-gpu", type=int, metavar="C", help="GPU warning threshold with --monitor --listen")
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
    for threshold in (args.warn_cpu, args.warn_gpu):
        if threshold is not None and not (args.listen and args.monitor and 1 <= threshold <= 125):
            parser.error("Temperature warnings require --listen --monitor and a threshold from 1 to 125 °C")
    if (args.apps or args.media or args.allow_folder or args.monitor or args.power) and args.check_wake:
        parser.error("--check-wake cannot run desktop actions")
    if args.barge_in and not args.listen:
        parser.error("--barge-in requires --listen")
    try:
        asyncio.run(speak(
            args.prompt, args.base_url, args.model, args.profile, args.stream_audio,
            microphone=args.listen, check_wake=args.check_wake, press_to_talk=args.push_to_talk,
            barge_in=args.barge_in, no_memory=args.no_memory,
            apps=set(args.allow_app or APPS) if args.apps else None, media=args.media, folders=args.allow_folder,
            monitor=args.monitor, power=args.power, warn_cpu=args.warn_cpu, warn_gpu=args.warn_gpu,
        ))
    except KeyboardInterrupt:
        print()
