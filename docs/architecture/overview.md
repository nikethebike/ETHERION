# ETHERION Architecture

## Vision

ETHERION is a modular AI platform designed to operate locally,
with a custom language model and a unified voice and text experience.

## Main components

1. Desktop application — user interface and interaction.
2. Engine — model inference and conversation orchestration.
3. Voice — wake word, voice activity detection, speech recognition and synthesis.
4. Memory — conversation history and persistent knowledge.
5. Agent — planning, tools and controlled computer interaction.
6. Training — tokenizer, datasets, model training and evaluation.

## Initial deployment

Windows 11 desktop computer.

## Hardware baseline

- CPU: Intel Core i5-10400F
- RAM: 16 GB
- GPU: NVIDIA RTX 2060 SUPER, 8 GB VRAM

## Architectural rule

The language model, application interface, voice processing and agent
capabilities must remain separate modules with explicit interfaces.
