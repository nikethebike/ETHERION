# Qwen3 speech synthesis

[Russian guide](README.ru.md) | [Project overview](../../README.en.md)

The voice client runs a persistent Python worker on demand. The worker uses a separate environment because the TTS and main tokenizers have incompatible version constraints. The worker, profiles, tests and tooling live in this repository.

## Windows setup

Install uv and use a CUDA-capable NVIDIA GPU for synthesis. From the repository root, run the following in PowerShell.

```powershell
.\scripts\powershell\setup-tts.ps1
.\.venv\Scripts\python.exe -m services.voice.src.check_tts
.\.venv\Scripts\python.exe -m services.voice.src.check_tts --profile etherion_male_02 --text "Проверка синтеза речи."
```

The script builds services/tts/.venv with CPython 3.12.13 and the pinned Windows CUDA 12.6 dependencies. The two checks use the main project interpreter. The first requests worker status. The second uses VoiceDesign without a personal recording and verifies a mono 16 kHz PCM16 WAV without playback. The model loads on the first synthesis request. Qwen may download weights from Hugging Face on first use. Set HF_HUB_OFFLINE=1 to require cached weights.

## Speak a streamed reply

Start an OpenAI-compatible llama.cpp server with your local GGUF file. This example keeps the language model on CPU to leave GPU memory for speech synthesis.

```powershell
llama-server -m "path\to\Qwen3-8B-Q4_K_M.gguf" --alias etherion-qwen3-8b -ngl 0 -c 2048 --host 127.0.0.1 --port 8080
```

With cached TTS weights, run the following in a second terminal at the repository root.

```powershell
$env:HF_HUB_OFFLINE = "1"
.\.venv\Scripts\python.exe -m services.voice.src.stream_reply --profile etherion_male_02 "Почему звёзды мерцают?"
```

Omit the prompt for a conversation with recent turns kept in memory. Enter `/clear` to reset context, or `/exit` or a blank line to finish. Omit `--profile etherion_male_02` to use the default cloned voice after preparing its reference recording.

The command plays sound on the default output device. Use --base-url, --model or --profile to select a different local endpoint, model alias or voice. The command prepares the voice model, prints text as it arrives, and synthesizes complete sentences in order. For long unpunctuated passages it splits near 240 characters, preferring a space. It reads a final fragment without punctuation when the server sends [DONE]. Short answers may finish generating before the first audio buffer is ready. Press Ctrl+C to cancel playback and the current request.

For microphone-free testing, run the root pytest suite. To include the local server test, set ETHERION_RUN_LIVE_TESTS=1. That test uses a simulated synthesizer and output device.

## CUDA acceleration and partial audio

For VoiceDesign, add `--stream-audio` to the CLI to send 16 kHz PCM packets over the worker pipe without intermediate WAV files. The first 16 frames hold 1.28 seconds of audio, with two frames of lookahead. On long utterances the remainder after the first 300 frames is available at the end of synthesis. Streaming also allows splitting longer sentences at clause boundaries. Cloned voices send PCM packets once each complete phrase has been synthesized and checked. Omit the option for WAV output.

The 1.7B VoiceDesign model uses CUDA graphs by default. Set `ETHERION_TTS_CUDA_GRAPHS` to `0` for standard Qwen, `predictor` for the code predictor alone or `1` for both graphs. Restart the worker after changing the setting. The first generation incurs capture overhead. FP16 rounding can change the output in full mode. See [measurements and reproduction steps](../../docs/development/tts-performance.md).

## Local data

Set ETHERION_DATA_DIR to an absolute directory to override the data root. On Windows the worker first looks for an existing ETHERION-DATA directory at the root of the project drive. Otherwise it uses ETHERION-DATA in the user home directory.

- If models/huggingface exists under the data root, the worker uses it as the default Hugging Face cache. Explicit HF_HOME and HF_HUB_CACHE settings take priority.
- Generated audio goes to voices/generated under the data root. ETHERION_TTS_OUTPUT_DIR overrides the output location.
- Short replies for the default voice are cached under `cache/wake` in the data directory.
- The default `etherion_clone_02` voice uses `voices/cloned/etherion_clone_test.wav` under the data root. A missing recording raises an error.
- The etherion_male_02 and eleonora_female_02 profiles use VoiceDesign. Their example WAV files are optional.
- The etherion_clone_01 profile needs voices/sourse/sample_24k.wav and its matching transcript. The spelling of sourse preserves the existing filesystem layout. Only use recordings you have permission to use.
- Worker status lists profiles with the required reference audio. Model weights and GPU readiness are checked during synthesis.
- ETHERION_TTS_PYTHON and ETHERION_TTS_WORKER override the bundled interpreter and worker independently. Remove old overrides to use the bundled service.

## Development

Run the service tests with its own interpreter. Model calls are mocked. Run diagnostic and benchmark modules from the service directory so they can import the worker modules.

```powershell
Push-Location services/tts
.\.venv\Scripts\python.exe -m unittest discover -s tests
.\.venv\Scripts\python.exe -m benchmarks.benchmark_tts
Pop-Location
```

The benchmark performs real inference. Some diagnostic scripts generate or replace WAV files. Keep recordings, cached models and generated audio outside Git.
