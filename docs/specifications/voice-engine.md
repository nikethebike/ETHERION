# ETHERION Voice Engine Specification

**Document ID:** ETHERION-SPEC-VOICE-001
**Version:** 0.1.0
**Status:** Draft
**Module:** Voice Engine

## 1. Purpose

Voice Engine provides local speech input and speech output for ETHERION.

It is an independent subsystem. It must not depend on a specific ASR, VAD,
or TTS implementation.

This document describes the target architecture and the CLI on `main`. The tagged v0.1.0-alpha.1 preview accepts typed requests.
The CLI supports wake phrases. In push-to-talk mode Enter starts capture for one utterance.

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
- Process audio as a continuous stream of fixed-size PCM frames.
- Detect voice activity and identify speech boundaries.
- Avoid forwarding unnecessary silence to ASR.
- Emit speech-started and speech-ended events.
- Preserve pre-roll audio preceding confirmed speech.
- Support configurable thresholds, timing parameters, and noise adaptation.
- Allow the detection backend to be replaced without changing the voice pipeline.

Initial implementation: Energy VAD.

Energy VAD uses:
- RMS audio level measurement in dBFS.
- Adaptive noise-floor estimation.
- Separate speech-start and continuation thresholds.
- Hysteresis and duration-based confirmation.
- Pre-roll buffering.
- Silence-based speech termination.
- Maximum segment duration.

Initial configuration:
- Frame duration: 20 ms.
- Noise calibration: 500 ms.
- Pre-roll: 200 ms.
- Speech-start confirmation: 60 ms.
- Minimum speech duration: 100 ms.
- Silence termination: 600 ms.
- Maximum segment duration: 30 seconds.

Energy VAD detects audio activity based on signal levels. It does not provide semantic speech recognition and cannot reliably distinguish human speech from music, television, or other sustained noise.

The initial calibration uses the median signal level. If sustained speech or loud noise dominates the calibration window, it may be learned as the noise floor and remain undetected until quieter audio allows the noise estimate to adapt.

When the maximum segment duration is reached, the detector emits SPEECH_ENDED and resets its segment state. Continued speech can be detected as a new segment after the normal confirmation period.

Future backend candidate: Silero VAD.

Alternative VAD backends must implement the same streaming interface.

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

- process_frame(frame: bytes) -> tuple[VADEvent, ...]
- reset() -> None
- flush() -> tuple[VADEvent, ...]

Events:
- SPEECH_STARTED: speech activity has been confirmed.
- SPEECH_ENDED: speech segment has ended; the event carries the completed AudioBuffer.

The detector processes one PCM frame per call.

The implementation must preserve the configured audio format and frame size.

The interface must remain independent of the selected VAD backend.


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
- Text input does not open the microphone. With `--push-to-talk` each Enter keypress starts one capture.
- `--listen` and `--check-wake` keep listening in standby until the user exits. `--barge-in` also keeps the microphone active during spoken replies.
- Microphone audio is processed in memory. Synthesized WAV files and cached wake replies may remain on disk.
- Background speech may be accepted during the eight-second follow-up window. The CLI does not authenticate the speaker.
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

The current GPU for performance tests is an NVIDIA RTX 2060 SUPER with 8 GB
of VRAM. The rest of the test machine is temporary. Record the test environment
for each run and repeat measurements when the hardware changes. Report the
speech synthesis time separately from end-to-end response latency.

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

## 11. Implementation status

The v0.1.0-alpha.1 tag includes voice contracts, session state, audio capture, VAD,
a persistent Qwen3-TTS worker, sentence-based streaming and audio playback.
The CLI accepts text. Microphone capture and VAD are tested separately.

The `main` branch adds optional Russian ASR after VAD. The CLI
accepts “Эфирион” or “Марк” at the start of a phrase. Saying just the name
opens an eight-second follow-up window after the acknowledgement. The
window restarts after each successful spoken answer. A standalone sign-off
such as “Спасибо, достаточно” returns to wake-only listening locally.
The CLI retains completed turns in memory until reset or exit. Explicit notes and style preferences persist separately in local SQLite. Use `--no-memory` to skip them. With
`--listen --barge-in`, a new wake phrase cancels the active reply after
utterance recognition. Headphones are recommended because the microphone
stays open. Experimental echo suppression uses recent speaker PCM to remove
up to two delayed, scaled copies before VAD. Real-room performance is unverified.
Optional voice progress narration remains planned. See the [roadmap](../development/roadmap.md).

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
- Browser client with microphone access and audio playback.
- Windows device agent.
- Linux device agent.
- Mobile clients.
- Remote authorized devices.
- Multiple microphones and playback devices.
- Multiple voice profiles.
- Multiple languages.

These capabilities must not be presented as implemented until they are delivered.
