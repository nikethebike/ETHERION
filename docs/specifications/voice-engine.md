# ETHERION Voice Engine Specification

**Document ID:** ETHERION-SPEC-VOICE-001
**Version:** 0.1.0
**Status:** Draft
**Module:** Voice Engine

## 1. Purpose

Voice Engine provides local speech input and speech output for ETHERION.

It is an independent subsystem. It must not depend on a specific ASR, VAD,
or TTS implementation.

The initial release focuses on push-to-talk interaction. Wake-word detection,
continuous listening, and advanced voice conversations are future capabilities.

## 2. Design Principles

- Local-first processing. No mandatory cloud speech services.
- Replaceable speech models through adapters.
- Explicit microphone activation and permission checks.
- No persistent audio recording by default.
- Bounded CPU, RAM, and GPU resource usage.
- Asynchronous processing and cancellation support.
- Clear separation between audio processing and ETHERION Core.
- Observable progress without exposing private internal reasoning.
- Graceful handling of missing devices, unavailable models, and resource limits.

## 3. Architecture

Voice Engine consists of the following components:

### 3.1 Audio Capture

Responsibilities:
- Discover available input devices.
- Select and validate an input device.
- Capture microphone audio after explicit activation.
- Provide audio frames to the pipeline.
- Stop capture immediately when the session is cancelled.

Initial interaction mode: Push-to-Talk.

### 3.2 Audio Processing

Responsibilities:
- Convert incoming audio to the canonical internal format.
- Validate sample rate, channel count, and sample representation.
- Resample audio when required.
- Normalize audio only when necessary.

Canonical input format:
- Sample rate: 16000 Hz.
- Channels: 1 (mono).
- Representation: signed 16-bit PCM.
- Internal frame representation: documented PCM byte buffers.

Capture devices may use different formats. Conversion belongs to this layer.

### 3.3 Voice Activity Detection (VAD)

Responsibilities:
- Detect speech and non-speech segments.
- Identify speech boundaries.
- Avoid forwarding unnecessary silence to ASR.
- Support configurable thresholds and timing parameters.

VAD is an optional replaceable component.

Initial candidate: Silero VAD.

### 3.4 Automatic Speech Recognition (ASR)

Responsibilities:
- Convert speech audio into text.
- Return recognized text and available metadata.
- Support Russian and English.
- Support both complete-utterance and streaming recognition where available.
- Report recognition errors separately from empty results.

Initial candidate: GigaAM-v4.

Alternative candidate: Whisper.

ASR models must be accessed through a common adapter interface.

### 3.5 Voice Pipeline

Responsibilities:
- Coordinate capture, processing, VAD, ASR, Core, TTS, and playback.
- Manage voice session lifecycle.
- Propagate cancellation.
- Prevent overlapping sessions unless explicitly supported.
- Handle component failures.
- Publish safe progress events.

The pipeline communicates with ETHERION Core through an explicit interface.

It must not implement conversational intelligence itself.

### 3.6 Text-to-Speech (TTS)

Responsibilities:
- Convert response text into speech.
- Support Russian and English.
- Provide generated audio in a documented format.
- Support cancellation during generation.
- Support streaming output when available.

Initial candidate: Qwen3-TTS 0.6B.

The final ETHERION voice should be original: natural, composed, clear, masculine, and professional.

### 3.7 Audio Playback

Responsibilities:
- Play generated speech.
- Manage playback state.
- Support immediate interruption.
- Release audio resources after playback.
- Report device and playback errors.

The user must be able to interrupt ETHERION while it is speaking.

## 4. Session Lifecycle

A voice session follows this lifecycle:

1. IDLE
2. CAPTURING
3. PROCESSING
4. TRANSCRIBING
5. WAITING_FOR_CORE
6. SYNTHESIZING
7. PLAYING
8. COMPLETED

A session may also transition to:

- CANCELLED
- FAILED

Invalid transitions must be rejected.

Every session must have a unique identifier.

A cancelled session must not continue producing audio or submit a delayed response.

## 5. Component Contracts

Each component must expose a stable interface independent of its implementation.

### Audio Capture

- start()
- read_frame()
- stop()
- get_device_info()

### VAD

- process_frame()
- reset()
- close()

### ASR

- transcribe()
- transcribe_stream() — optional capability
- get_capabilities()
- close()

### TTS

- synthesize()
- synthesize_stream() — optional capability
- get_capabilities()
- close()

### Playback

- play()
- stop()
- pause() — optional capability
- get_state()

### Pipeline

- start_session()
- cancel_session()
- get_session_state()
- shutdown()

Exact method signatures and data types will be defined in implementation contracts.

Optional capabilities must be declared explicitly. The pipeline must not assume
that every model supports streaming.

## 6. Core Integration

Voice Engine sends recognized text to ETHERION Core as a normal user message.

Core returns a response through a defined interface.

Voice Engine is responsible for speech input and output, not for deciding
what the assistant should think or do.

The Core interface must support:
- Session correlation.
- Cancellation.
- Response text.
- Optional safe progress events.
- Error reporting.

Voice progress narration may announce activities such as:
- "Распознаю речь."
- "Обрабатываю запрос."
- "Подготавливаю ответ."

Private internal reasoning and hidden chain-of-thought must never be exposed
as spoken output.

## 7. Privacy and Security

- Microphone capture requires explicit activation.
- Initial version uses push-to-talk.
- No always-on microphone monitoring.
- No audio retention by default.
- Temporary audio buffers must be released after processing.
- Logs must not contain raw audio or sensitive recognized text by default.
- Device access must be controlled by the local application.
- Model downloads and execution must use trusted, audited sources.
- Voice Engine must not receive secrets or unrestricted system permissions.

## 8. Resource Management

Voice Engine must cooperate with the ETHERION Resource Manager.

Requirements:
- Configurable CPU and GPU execution.
- Configurable memory limits.
- No automatic loading of every speech model.
- Models are loaded only when needed.
- Models can be unloaded when idle.
- GPU memory usage must be observable.
- Failures caused by insufficient resources must be reported clearly.

Target hardware for initial development:
- NVIDIA RTX 2060 SUPER, 8 GB VRAM.
- 16 GB system RAM.
- Intel Core i5-10400F.

These are development constraints, not guaranteed performance targets.

## 9. Error Handling

The following failures must be handled explicitly:

- Microphone not found.
- Microphone permission denied.
- Unsupported audio format.
- Audio capture failure.
- VAD initialization failure.
- ASR model unavailable.
- ASR inference failure.
- Core unavailable.
- TTS model unavailable.
- TTS inference failure.
- Playback device unavailable.
- Insufficient RAM or VRAM.
- Session timeout.
- User cancellation.

A component failure must not crash the entire ETHERION Core.

## 10. Testing Strategy

Tests are divided into:

### Unit Tests
- Audio format validation.
- Audio frame handling.
- Session state transitions.
- Cancellation.
- Adapter contracts.
- Error propagation.
- Configuration validation.

### Integration Tests
- Capture to ASR.
- ASR to Core interface.
- Core response to TTS.
- TTS to playback.
- Full push-to-talk pipeline.

### Hardware Tests
- Real microphone capture.
- Russian speech recognition.
- English speech recognition.
- Speech synthesis quality.
- Playback interruption.
- CPU, RAM, and VRAM measurements.

Tests must support mock components and must not require a physical microphone
or downloaded model for ordinary CI execution.

## 11. Initial Release Scope

Voice Engine v0.1 includes:
- Architecture and contracts.
- Configuration.
- Session lifecycle.
- Mock implementations.
- Unit tests.

Voice Engine v0.2 is expected to add:
- Real microphone capture.
- Audio processing.
- VAD integration.
- ASR integration.

Later releases:
- TTS and playback.
- Full conversational voice pipeline.
- Streaming interaction and interruption.
- Wake phrase "Эфирион".
- Optional voice progress narration.

## 12. Acceptance Criteria

The initial foundation is accepted when:

- The architecture is documented.
- Component contracts are defined.
- Session lifecycle is validated.
- Configuration is validated.
- Mock-based tests pass.
- Voice Engine remains independent of specific speech models.
- Existing ETHERION tests remain green.

## 13. Future Compatibility

The architecture must allow future integration with:

- Desktop application.
- Windows device agent.
- Linux device agent.
- Mobile clients.
- Remote authorized devices.
- Multiple microphones and playback devices.
- Multiple voice profiles.
- Multiple languages.

These capabilities must not be presented as implemented until they are delivered.
