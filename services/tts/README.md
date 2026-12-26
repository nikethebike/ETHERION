# Qwen3 speech synthesis

The voice client runs a persistent Python worker on demand. The worker uses a separate environment because the TTS and main tokenizers have incompatible version constraints. The worker, profiles, tests and tooling live in this repository.

## Windows setup

Install uv and use a CUDA-capable NVIDIA GPU for synthesis. From the repository root, run the following in PowerShell.

```powershell
.\scripts\powershell\setup-tts.ps1
.\.venv\Scripts\python.exe -m services.voice.src.check_tts
.\.venv\Scripts\python.exe -m services.voice.src.check_tts --text "Hello from ETHERION"
```

The script builds services/tts/.venv with CPython 3.12.13 and the pinned Windows CUDA 12.6 dependencies. The two checks use the main project interpreter. The first requests worker status. The second runs the default voice through the worker and verifies a mono 16 kHz PCM16 WAV without playback. The model loads on the first synthesis request. Qwen may download weights from Hugging Face on first use. Set HF_HUB_OFFLINE=1 to require cached weights.

## Local data

Set ETHERION_DATA_DIR to an absolute directory to override the data root. On Windows the worker first looks for an existing ETHERION-DATA directory at the root of the project drive. Otherwise it uses ETHERION-DATA in the user home directory.

- If models/huggingface exists under the data root, the worker uses it as the default Hugging Face cache. Explicit HF_HOME and HF_HUB_CACHE settings take priority.
- Generated audio goes to voices/generated under the data root. ETHERION_TTS_OUTPUT_DIR overrides the output location.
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
