# ETHERION

**A local AI assistant for Windows that speaks streamed replies.**

[Русский](README.md) · [Release notes](CHANGELOG.md) · [Tasks](TODO.md) · [Usage rights](LICENSE)

**v0.1.0-alpha.1** is a developer preview. Type a question and watch llama.cpp stream the answer. ETHERION queues complete sentences for Qwen3-TTS and plays mono 16 kHz audio in order. With a warm worker, playback can start while text is still arriving. Short replies may finish generating first, and slow synthesis can cause pauses.

The core includes context management, token budgets, events and SQLite conversation storage. The CLI keeps recent turns in memory until exit. Use `--push-to-talk` to record one question per Enter keypress or `--listen` for hands-free activation. Optional local Russian speech recognition supports “Эфирион” and “Марк” at the start of an utterance. After each spoken reply you have eight seconds to start a follow-up without the wake phrase. Say “Спасибо, достаточно” to return to standby. See the [microphone setup](README.md#4-включите-голосовой-ввод-по-желанию). Add `--barge-in` to `--listen` to interrupt replies with a wake phrase. Playback-reference echo suppression is experimental. The microphone stays open during playback, so use headphones. Web and desktop clients are planned.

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

The default voice `etherion_clone_02` requires `voices/cloned/etherion_clone_test.wav` under ETHERION-DATA. The recording stays local. To run without it, explicitly choose `--profile etherion_male_02`. Follow the [speech setup guide](services/tts/README.md) to start the model server, select a voice and run the CLI. The first synthesis may download weights. To require cached models, set `$env:HF_HUB_OFFLINE = "1"`.

## Project resources

[Development](CONTRIBUTING.md) · [Architecture](docs/architecture/overview.md) · [Voice specification](docs/specifications/voice-engine.md) · [Data quality](docs/architecture/semantic-quality-engine.md) · [Security](SECURITY.md)

Copyright © 2026 NikeTheBike (nikethebike). All rights reserved. See [LICENSE](LICENSE) and [third-party components](THIRD_PARTY.md).
