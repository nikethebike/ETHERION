# ETHERION

**Локальный ИИ-ассистент для Windows с потоковой озвучкой ответов на русском языке.**

[English](README.en.md) · [Что изменилось](CHANGELOG.md) · [Задачи](TODO.md) · [План развития](docs/development/roadmap.md) · [Права](LICENSE)

**v0.1.0-alpha.1** · Предварительная версия для разработчиков. Введите вопрос в консоли. ETHERION покажет ответ по мере генерации и передаст законченные фразы в Qwen3-TTS. На прогретой модели воспроизведение может начаться до того, как языковая модель закончит ответ.

```mermaid
flowchart LR
    A[Вопрос в консоли] --> B[llama.cpp]
    B -->|Поток текста| C[Разбиение на фразы]
    C --> D[Qwen3-TTS]
    D -->|PCM16 · 16 кГц| E[Динамики]
```

## Что работает

| Компонент | Состояние |
|---|---|
| Ядро | Контекст, события, ограничение числа токенов, провайдер llama.cpp |
| История | Хранилище SQLite. Консольная озвучка обрабатывает вопросы независимо |
| Голос | Захват аудио, обнаружение речи, три профиля TTS, воспроизведение и остановка |
| Собственная модель | Есть инструменты подготовки данных, BPE-токенизатор, прототип Transformer и обучение с сохранением состояния |

Для диалога в этой версии используется внешняя локальная модель. Собственная модель пока экспериментальная. Распознавание речи, активация голосом и настольное приложение запланированы. На коротком ответе текст может появиться целиком до начала речи. Между фразами возможны паузы.

## Быстрый старт

Для примера нужны Windows 11, PowerShell, Git, [uv](https://github.com/astral-sh/uv), [llama.cpp](https://github.com/ggml-org/llama.cpp) и видеокарта NVIDIA с поддержкой CUDA для TTS. Подготовьте [модель Qwen3-8B в формате GGUF](https://huggingface.co/Qwen/Qwen3-8B-GGUF). Веса моделей в репозиторий не входят.

### 1. Установите компоненты

Выполните из новой папки. Если репозиторий уже клонирован и основное окружение настроено, перейдите к проверке TTS.

```powershell
git clone https://github.com/nikethebike/ETHERION.git
Set-Location ETHERION
uv venv --python 3.13 .venv
uv pip install --python .venv/Scripts/python.exe ./packages/contracts ./services/conversation ./services/engine sounddevice==0.5.6 pytest==9.2.0
.\scripts\powershell\setup-tts.ps1
.\.venv\Scripts\python.exe -m services.voice.src.check_tts
```

Ядро использует Python 3.13, а синтезатор работает в отдельном окружении Python 3.12. Проверка выводит доступные профили без воспроизведения звука. Для первого синтеза может понадобиться интернет для загрузки весов. [Русское руководство по TTS](services/tts/README.ru.md) описывает кэш, голоса и автономный режим.

### 2. Запустите языковую модель

Укажите путь к своему GGUF. В этом примере llama.cpp работает на процессоре, чтобы оставить видеопамять для TTS.

```powershell
llama-server -m "D:\AI\Models\Qwen3-8B\Qwen3-8B-Q4_K_M.gguf" --alias etherion-qwen3-8b -ngl 0 -c 2048 --host 127.0.0.1 --port 8080
```

### 3. Задайте вопрос

Во втором окне PowerShell из корня проекта выполните команду. Звук пойдёт на устройство вывода по умолчанию.

```powershell
.\.venv\Scripts\python.exe -m services.voice.src.stream_reply "Почему звёзды мерцают?"
```

Без аргумента команда оставляет синтезатор загруженным для следующих вопросов. Введите `/exit` для выхода или нажмите `Ctrl+C`, чтобы прервать ответ.

## Проверка и разработка

- [Установка для разработки и тесты](CONTRIBUTING.md)
- [Архитектура](docs/architecture/overview.md) · [Спецификация голоса, EN](docs/specifications/voice-engine.md) · [Качество данных, EN](docs/architecture/semantic-quality-engine.md)
- [Сообщить об ошибке](https://github.com/nikethebike/ETHERION/issues/new/choose) · [Безопасность](SECURITY.md)

## Права

© 2026 NikeTheBike (nikethebike). Все права защищены. [Условия использования](LICENSE) · [Сторонние компоненты](THIRD_PARTY.md)
