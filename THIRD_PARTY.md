# Сторонние компоненты

[Уведомление об авторских правах ETHERION](LICENSE) относится к собственному коду и документации. Список ниже помогает найти исходные условия для основных внешних компонентов.

| Компонент | Для чего используется | Условия и источники |
|---|---|---|
| Ayuntamiento de Madrid | Дорожные датчики, преобразование координат ETRS89 в WGS84 и группировка | [Данные](https://informo.madrid.es/informo/tmadrid/pm.xml) · [Обозначения](https://datos.madrid.es/dataset/208223-0-trafico-intensidad-tramas/resource/208223-2-trafico-intensidad-tramas/download/208223-2-trafico-intensidad-tramas.pdf) |
| U.S. Customs and Border Protection и FEMA | Статусы КПП, время ожидания и координаты | [CBP](https://bwt.cbp.gov/) · [FEMA](https://gis.fema.gov/arcgis/rest/services/Partner/BorderPorts_CBP/FeatureServer/0) |
| NASA FIRMS, NASA LANCE / EOSDIS | Термоточки VIIRS NOAA-20, фильтрация и агрегация на карте | [Данные FIRMS](https://firms.modaps.eosdis.nasa.gov/active_fire/) |
| © OpenStreetMap contributors | Расположение светофоров через Overpass | [ODbL и атрибуция](https://www.openstreetmap.org/copyright) |
| Statens vegvesen | Снимки и опубликованные HLS-потоки дорожных камер Норвегии | [Каталог и условия NLOD](https://dataut.vegvesen.no/dataset/webkamera) |
| Powered by TfL Open Data | Лондонские дорожные камеры JamCam | [Условия TfL](https://tfl.gov.uk/corporate/terms-and-conditions/transport-data-service) |
| hls.js | Воспроизведение HLS | [Apache 2.0](https://github.com/video-dev/hls.js/blob/master/LICENSE) |
| Fintraffic / Digitraffic | Каталог дорожных камер Финляндии, фотографии и температура воздуха. Названия станций отформатированы, снимки и замеры сопоставлены по времени | [Источник](https://www.digitraffic.fi/en/road-traffic/#weather-cameras) · [Условия](https://www.digitraffic.fi/en/terms-of-service/) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| GeoNames | Локальный индекс населённых пунктов для «Орбиты» | [Выгрузки GeoNames](https://download.geonames.org/export/dump/) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · [Описание изменений](services/voice/src/data/README.md) |
| Vue, TypeScript, Vite, Playwright, Lucide | Веб-клиент и тесты | [Список пакетов](apps/web/package.json), [версии и лицензии](apps/web/package-lock.json) |
| Manrope, Inter, IBM Plex Mono | Локальные шрифты HNDS | [Fontsource](https://fontsource.org/), файлы лицензий включены в сборку |
| aiohttp | Локальный API | [Проект](https://github.com/aio-libs/aiohttp) |
| psutil и pywin32 | Показатели компьютера, WMI и управление питанием | [psutil](https://github.com/giampaolo/psutil), [pywin32](https://github.com/mhammond/pywin32) |
| Send2Trash и pywin32 | Корзина Windows | [Send2Trash](https://github.com/arsenetar/send2trash), [pywin32](https://github.com/mhammond/pywin32) |
| pycaw и comtypes | Громкость и выбор выхода Windows | [pycaw](https://github.com/AndreMiras/pycaw), [comtypes](https://github.com/enthought/comtypes) |
| PyWinRT | Управление медиасеансом Windows | [Проект](https://github.com/pywinrt/pywinrt), [версии пакетов](services/voice/requirements-media.txt) |
| llama.cpp | Локальный сервер генерации текста | [Репозиторий и лицензия](https://github.com/ggml-org/llama.cpp/blob/master/LICENSE) |
| Qwen3-8B GGUF | Модель для примера запуска | [Карточка модели](https://huggingface.co/Qwen/Qwen3-8B-GGUF) |
| Qwen3-TTS | Библиотека синтеза речи | [Репозиторий](https://github.com/QwenLM/Qwen3-TTS) |
| Qwen3-TTS VoiceDesign и Base | Голоса по описанию и образцу | [VoiceDesign 1.7B](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign) · [Base 0.6B](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-0.6B-Base) |
| PyTorch | Обучение и вычисления при синтезе | [Лицензия](https://github.com/pytorch/pytorch/blob/main/LICENSE) |
| sherpa-onnx и Zipformer RU | Локальное распознавание речи | [Код](https://github.com/k2-fsa/sherpa-onnx) · [Модели](https://k2-fsa.github.io/sherpa/onnx/pretrained_models/offline-transducer/zipformer-transducer-models.html) · [Зависимости ASR](services/voice/requirements-asr.txt) |
| python-sounddevice и PortAudio | Запись и воспроизведение | [sounddevice](https://github.com/spatialaudio/python-sounddevice) · [PortAudio](https://www.portaudio.com/license.html) |

Полные списки закреплённых версий находятся в [основном файле зависимостей](requirements-lock.txt) и [файле TTS](services/tts/requirements-lock.txt). При подготовке сборки проверьте условия именно тех версий, которые в неё входят.

Веса моделей, исходные записи голосов и обучающие корпуса поставляются отдельно. Для клонирования голоса используйте только записи, на которые у вас есть разрешение. Для обучающих материалов сохраняйте сведения об источнике и условиях использования.
