# Разработка и обратная связь

Проект публикуется с сохранением всех прав за автором. Порядок использования исходников описан в [LICENSE](LICENSE). Перед подготовкой внешнего изменения согласуйте его с автором. Для сообщения об ошибке или предложения функции достаточно [создать задачу](https://github.com/nikethebike/ETHERION/issues/new/choose).

Не прикрепляйте к публичным задачам записи голоса, личные диалоги, токены и полные журналы без проверки. Для уязвимостей используйте [отдельный порядок](SECURITY.md).

## Быстрые тесты

Выполните установку основного Python-окружения из [README](README.md). Для следующего набора не нужны модели, микрофон и GPU.

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/contracts tests/conversation tests/engine tests/voice
```

После изменения исходников локальных пакетов переустановите их в режиме разработки.

```powershell
uv pip install --python .venv/Scripts/python.exe -e ./packages/contracts -e ./services/conversation -e ./services/engine
```

## Обучение и полный набор тестов

Для Windows с CUDA 12.6 установите зависимости обучения в основную среду. Оставьте TTS в отдельной среде Python 3.12.

```powershell
$packages = Get-Content requirements-lock.txt
$common = $packages | Where-Object { $_ -notmatch '\+cu126$' }
$cuda = $packages | Where-Object { $_ -match '\+cu126$' }
uv pip install --python .venv/Scripts/python.exe --no-deps $common
uv pip install --python .venv/Scripts/python.exe --no-deps --index-url https://download.pytorch.org/whl/cu126 $cuda
uv pip check --python .venv/Scripts/python.exe
.\.venv\Scripts\python.exe -m pytest -q
```

Для отдельного набора TTS сначала выполните [настройку сервиса](services/tts/README.ru.md).

```powershell
Push-Location services/tts
try {
    .\.venv\Scripts\python.exe -m unittest discover -s tests
} finally {
    Pop-Location
}
```

## Проверки с локальными моделями

Запустите [llama.cpp](README.md) и выберите нужную проверку. По умолчанию оба теста пропускаются. Ни один из них не воспроизводит звук через динамики.

| Переменная со значением `1` | Тест | Что требуется |
|---|---|---|
| `ETHERION_RUN_LIVE_TESTS` | `tests/voice/test_streaming_pipeline_live.py` | Сервер llama.cpp. Синтезатор и устройство вывода имитируются |
| `ETHERION_RUN_AUDIO_BENCHMARK` | `tests/voice/test_stream_audio_live.py` | Сервер, настроенный TTS, GPU, веса Base и образец `etherion_clone_02` |

[Замеры задержки](docs/development/tts-performance.md) · [Ручная проверка микрофона](docs/development/voice-input.md) · [Воспроизведение через динамики](services/tts/README.ru.md)

## Перед коммитом

1. Добавьте тест, который воспроизводит изменённое поведение.
2. Обновите русскую и английскую инструкции, если изменились команды или параметры.
3. Проверьте `git diff --check` и `git diff --cached --stat`. Исключите пользовательские данные, веса, виртуальные окружения и временные файлы.
