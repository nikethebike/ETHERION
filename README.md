# ETHERION

**A local-first personal AI assistant, built from the ground up.**

ETHERION is an independent AI project focused on private, local operation, a custom language model, natural voice interaction, persistent memory, and controlled computer automation.

The long-term goal is to build a unified personal AI system that runs on user-controlled hardware without depending on cloud AI services.

> **Project status: Early development**
>
> The project is under active development. Core infrastructure and the initial language-model training pipeline are being built. Audio capture, VAD and local speech synthesis are implemented. Full voice conversations, desktop and agent capabilities are in development or planned.

## Core principles

- **Local-first:** inference and personal data processing should run locally.
- **Privacy:** user data remains under user control.
- **Own language model:** the primary language model is being developed from random initialization.
- **Modularity:** independent components communicate through explicit interfaces.
- **Voice and text:** one unified conversational experience.
- **Controlled automation:** operating-system and tool access follows explicit permissions.
- **Transparency:** development status and limitations are documented honestly.

## Current implementation

The repository currently contains:

- BPE tokenizer training pipeline.
- Dataset preparation, normalization, deduplication, and validation.
- Dataset encoding and quality assessment tools.
- Decoder-only Transformer prototype.
- Training engine with validation, checkpointing, and resume support.
- Automated tests for the implemented components.

The Transformer is currently a randomly initialized prototype. It is not yet a trained conversational language model.

## Planned components

| Component | Purpose | Status |
|---|---|---|
| Core Engine | Conversation orchestration | Planned |
| Language Model | Custom LLM and inference | Prototype |
| Memory | Persistent memory and retrieval | Planned |
| Voice Engine | Local ASR, VAD and neural TTS | VAD and TTS implemented, ASR planned |
| Desktop | Native desktop application | Planned |
| Agent Platform | Planning and controlled tools | Planned |
| Security | Permissions, device trust and audit | Planned |

## Technology

| Area | Technology |
|---|---|
| AI and training | Python, PyTorch |
| Tokenization | Hugging Face Tokenizers |
| System layer | Rust |
| Desktop interface | Tauri 2, Vue 3, TypeScript |
| Initial storage | SQLite |
| Speech processing | Local ASR, VAD and neural TTS |

Technologies listed for planned components are architectural choices, not claims of completed implementation.

## Voice direction

See [Qwen3-TTS setup and verification](services/tts/README.md) for the bundled speech worker, voice profiles and local data settings.

ETHERION is designed for Russian and English as its primary languages.

The voice subsystem is intended to support:

- Local speech recognition.
- Voice activity detection.
- Natural neural speech synthesis.
- Push-to-Talk interaction.
- Wake phrase activation.
- Streaming speech and interruption handling.

Third-party open-source speech models may be integrated as replaceable local components. The primary ETHERION language model remains a separate project.

## Development philosophy

ETHERION is being developed incrementally. Each subsystem must have clear interfaces, tests, documented dependencies, and explicit security boundaries.

The project prioritizes reliability, privacy, and long-term maintainability over premature feature expansion.

---

**ETHERION — A personal AI system under your control.**