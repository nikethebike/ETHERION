# ETHERION

[HNDS web interface](docs/development/web.md) · Voice, chat and Orbit

Open Orbit with “Марк, открой глобус”. CesiumJS uses local Natural Earth II textures offline. With online search enabled, the browser requests imagery from Esri and terrain from Re:Earth for the visible area. The local server fetches station orbits from CelesTrak and earthquake data from USGS. Enabling aircraft sends the selected map center to ADSB.lol.

**A local voice assistant for Windows.** Speak in Russian or type a question. ETHERION streams the reply from llama.cpp, speaks it with Qwen3-TTS and remembers recent turns during the session.

[Русский](README.md) · [Change log](CHANGELOG.md) · [Tasks](TODO.md) · [Roadmap](docs/development/roadmap.md) · [Usage rights](LICENSE)

The web client can display a narrated research view. Topic lookup via Wikipedia and Google News is enabled by default for supported questions. Uncheck “Поиск в интернете” for local-only use.

This guide covers **`main`**. The latest tag, [v0.1.0-alpha.1](https://github.com/nikethebike/ETHERION/tree/v0.1.0-alpha.1), accepts typed questions. Microphone conversations are available on `main`.

## What works

- Local Russian recognition with EnergyVAD and Zipformer on CPU. Wake phrases are “Эфирион” and “Марк”.
- Four speech profiles, optional interruption and experimental echo suppression. VoiceDesign can start playback while a phrase is being synthesized. Cloned voices send audio after the phrase is complete.
- The CLI retains up to six complete turns within an 800-byte UTF-8 budget in memory. Explicit personal notes, preferred form of address and response length persist in local SQLite. Web and Windows desktop clients are planned.

The training workspace includes data preparation, BPE tokenizer training, an experimental decoder-only Transformer and checkpoint recovery. The demo uses external model weights.

## Windows quick start

Install Git, [uv](https://github.com/astral-sh/uv) and [llama.cpp](https://github.com/ggml-org/llama.cpp). Speech synthesis requires an NVIDIA GPU with a compatible CUDA driver. Obtain a local [Qwen3-8B GGUF](https://huggingface.co/Qwen/Qwen3-8B-GGUF).

```powershell
git clone https://github.com/nikethebike/ETHERION.git
Set-Location ETHERION
uv venv --python 3.13 .venv
uv pip install --python .venv/Scripts/python.exe ./packages/contracts ./services/conversation ./services/engine sounddevice==0.5.6 "numpy>=1.26" pytest==9.2.0
.\scripts\powershell\setup-tts.ps1
.\.venv\Scripts\python.exe -m services.voice.src.check_tts
```

The status check lists available voices without playing audio. The first synthesis may download weights. To require cached models, set `$env:HF_HUB_OFFLINE = "1"`.

### Ask a question

Start the local server with the path to your GGUF file. This example leaves GPU memory available for TTS.

```powershell
llama-server -m "D:\AI\Models\Qwen3-8B\Qwen3-8B-Q4_K_M.gguf" --alias etherion-qwen3-8b -ngl 0 -c 2048 --host 127.0.0.1 --port 8080
```

In a second PowerShell window at the repository root, try a voice that needs no personal recording.

```powershell
.\.venv\Scripts\python.exe -m services.voice.src.stream_reply --profile etherion_male_02 "Почему звёзды мерцают?"
```

Omit the question for interactive text input. Enter `/clear` to clear history or `/exit` to quit. The default profile `etherion_clone_02` requires `voices/cloned/etherion_clone_test.wav` under ETHERION-DATA. The recording stays local. See the [speech setup guide](services/tts/README.md).

### Check the microphone

The check only needs the main Python environment. Install the recognizer and download the Russian model once.

```powershell
uv pip install --python .venv/Scripts/python.exe -r services/voice/requirements-asr.txt
.\.venv\Scripts\python.exe -m services.voice.src.setup_asr
.\.venv\Scripts\python.exe -m services.voice.src.stream_reply --check-wake
```

Say “Марк” and look for a printed acknowledgement. Press `Ctrl+C` to exit.

### Talk to ETHERION

With the model server and TTS ready, choose one command. Add `--profile etherion_male_02` if you do not have the default voice recording.

```powershell
# Wake phrase
.\.venv\Scripts\python.exe -m services.voice.src.stream_reply --listen --stream-audio

# Wake phrase with interruption
.\.venv\Scripts\python.exe -m services.voice.src.stream_reply --listen --barge-in --stream-audio

# Press Enter to record a single question
.\.venv\Scripts\python.exe -m services.voice.src.stream_reply --push-to-talk --stream-audio
```

In `--listen` mode, say “Марк, объясни радугу”. Start a follow-up within eight seconds of each reply without repeating the name. Background speech can also be accepted during this window. Say “Спасибо, достаточно” to return to standby or “Марк, начни новый диалог” to clear the conversation.

Standby keeps listening for wake phrases. With `--barge-in` the microphone also stays open during playback. Say “Марк, остановись” to interrupt. Use headphones while echo suppression is experimental. Press `Ctrl+C` to exit.

## Windows applications

Desktop control is opt-in. Add `--apps --allow-app calculator` to an interactive CLI command to restrict actions to Calculator. Say “Марк, открой калькулятор” to launch it. Repeat `--allow-app` to allow more applications. With `--apps` alone, the CLI supports Calculator, Notepad, File Explorer and VS Code. Closing a window requires “Подтверждаю закрытие” in the same session. [Commands and limitations in Russian](docs/development/desktop-actions.md).

Install the [optional Windows audio dependencies](docs/development/media.md) and add `--media` to control volume, playback and the default output. Try “Марк, куда идёт звук?” or “Переключи звук на наушники”.

Repeat `--allow-folder` for each trusted local folder to enable [file commands](docs/development/files.md). Moves and recycling require spoken confirmation.

Add `--monitor` to read [Windows metrics](docs/development/system.md) and optionally configure temperature alerts. Power commands require a separate `--power` flag and explicit confirmation.

## Personal memory

Use “Запомни, мой любимый цвет зелёный” to save a fact, “Что ты помнишь обо мне?” to review it, “Исправь мой любимый цвет на синий” to update it and “Забудь мой любимый цвет” to delete it. In voice standby, start with “Марк” or “Эфирион”. Use “Отвечай кратко” for concise answers or “Отвечай как обычно” to reset that preference.

The CLI stores explicit notes in `memory/personal.sqlite3` under the data root, separate from the temporary conversation. Clearing a chat keeps these notes. Use `--no-memory` to disable access. Personal memory is disabled for non-loopback model endpoints. The database is unencrypted and shared by anyone using this data directory. [Memory guide in Russian](docs/development/personal-memory.md).

## Project resources

[Development](CONTRIBUTING.md) · [Architecture](docs/architecture/overview.md) · [Voice specification](docs/specifications/voice-engine.md) · [Data quality](docs/architecture/semantic-quality-engine.md) · [Security](SECURITY.md)

Copyright © 2026 NikeTheBike (nikethebike). All rights reserved. See [LICENSE](LICENSE) and [third-party components](THIRD_PARTY.md).
