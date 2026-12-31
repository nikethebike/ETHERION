# Сторонние компоненты

[Уведомление об авторских правах ETHERION](LICENSE) относится к собственному коду и документации. Список ниже помогает найти исходные условия для основных внешних компонентов.

| Компонент | Для чего используется | Условия и источники |
|---|---|---|
| CesiumJS | Глобус и загрузка слоёв ion. При сборке обращение Knockout к глобальному объекту через eval заменено на globalThis для совместимости с CSP. | [Apache 2.0](https://github.com/CesiumGS/cesium/blob/main/LICENSE.md) · [Cesium ion](https://cesium.com/ion/) |
| Гидрометцентр России и УкрГМЦ | Сводки и прогнозы гидрологических явлений | [Росгидромет](https://meteoinfo.ru/) · [Ежедневный обзор УкрГМЦ](https://www.meteo.gov.ua/ua/Shchodenna-hidrolohichna-situaciya) · [Предупреждения](https://www.meteo.gov.ua/ua/Hidrolohichni-poperedzhennya) |
| pdfplumber и Beautiful Soup | Извлечение таблиц PDF и текста HTML | [pdfplumber](https://github.com/jsvine/pdfplumber) · [Beautiful Soup](https://www.crummy.com/software/BeautifulSoup/) |
| IAEA PRIS и Global Energy Monitor | Годовая выработка по странам и каталог энергоблоков | [PRIS](https://pris-stats.iaea.org/) · [Global Nuclear Power Tracker](https://globalenergymonitor.org/projects/global-nuclear-power-tracker/) |
| OpenRailwayMap | Железнодорожный слой | [Стиль CC BY-SA 2.0](https://creativecommons.org/licenses/by-sa/2.0/) · [Условия использования](https://wiki.openstreetmap.org/wiki/OpenRailwayMap/API) |
| © OpenStreetMap contributors | Геоданные путей и выборка площадок в stadiums.json и orbitWorld.ts | [ODbL 1.0](https://www.openstreetmap.org/copyright) · [Overpass](https://overpass-api.de/) |
| MassDOT / MBTA | Положения пригородных поездов | [GTFS-RT Vehicle Positions](https://github.com/mbta/gtfs-documentation/blob/master/reference/gtfs-realtime.md) |
| Acácio M, Catry I, Soriano-Redondo A, Silva JP, Atkinson PW, Franco AMA | Выборка GPS двух белых аистов из White Stork Juveniles 2020_part.csv | [Movebank Data Repository](https://doi.org/10.5441/001/1.137cn005) · [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| KiwiSDR и AetherSDR | Каталог публичных приёмников и приём AM | [Каталог и условия доступа](https://github.com/aethersdr/AetherSDR/blob/main/docs/kiwisdr-public-directory.md) · [KiwiSDR](https://kiwisdr.com/) |
| TeleGeography | Схематичные трассы кабелей | [Submarine Cable Map](https://www.submarinecablemap.com/) · [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| Google Public Data | Координаты стран, преобразованные в JSON с порядком долгота, широта | [countries.csv](https://developers.google.com/public-data/docs/canonical/countries_csv) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| Georgia Tech IODA, RIPE NCC, Cloudflare | Индикаторы доступности и маршрутизации | [IODA](https://api.ioda.inetintel.cc.gatech.edu/v2/) · [RIPEstat](https://stat.ripe.net/) · [Radar](https://radar.cloudflare.com/) |
| Региональные RSS | Заголовки, даты и ссылки на оригиналы. Права принадлежат издателям. | [interfax.ru](https://www.interfax.ru/rss) · [kommersant.ru](https://www.kommersant.ru/rss/news.xml) · [lenta.ru](https://lenta.ru/rss/news) · [fontanka.ru](https://www.fontanka.ru/rss-feeds/rss.xml) · [ngs.ru](https://ngs.ru/rss-feeds/rss.xml) · [74.ru](https://74.ru/rss-feeds/rss.xml) · [161.ru](https://161.ru/rss-feeds/rss.xml) · [e1.ru](https://www.e1.ru/rss-feeds/rss.xml) · [pravda.com.ua](https://www.pravda.com.ua/rss/) · [ukrinform.ua](https://www.ukrinform.ua/rss/block-lastnews) · [ukrinform.ua](https://www.ukrinform.ua/rss/rubric-regions) · [032.ua](https://www.032.ua/rss) · [057.ua](https://www.057.ua/rss) · [048.ua](https://www.048.ua/rss) · [44.ua](https://www.44.ua/rss) · [056.ua](https://www.056.ua/rss) |
| GDELT Project | Координаты событий, заголовки и ссылки на публикации | [GDELT 2.0 Events](https://data.gdeltproject.org/gdeltv2/lastupdate.txt) · [GKG PAGE_TITLE](https://blog.gdeltproject.org/gkg-2-0-now-includes-page-titles/) |
| Google Public DNS | Разрешение домена по запросу | [DNS over HTTPS](https://developers.google.com/speed/public-dns/docs/doh/json) |
| NOAA GFS и GOES-R GLM | Прогнозные поля и наблюдения вспышек молний | [GFS](https://registry.opendata.aws/noaa-gfs-bdp-pds/) · [GOES](https://registry.opendata.aws/noaa-goes/) |
| NIFC / WFIGS | Периметры природных пожаров США | [Interagency Perimeters](https://services3.arcgis.com/T4QMspbfLg3qTGWY/arcgis/rest/services/WFIGS_Interagency_Perimeters/FeatureServer/0) |
| h5py и d3-contour | Чтение GLM и построение изолиний | [h5py](https://github.com/h5py/h5py) · [d3-contour](https://github.com/d3/d3-contour) |
| Copernicus Atmosphere Monitoring Service (CAMS) через Open-Meteo | Модельные концентрации и AQI | [Air Quality API и атрибуция](https://open-meteo.com/en/docs/air-quality-api) |
| OpenAQ и поставщики измерений | Наблюдения станций в выбранной области | [Latest API](https://docs.openaq.org/resources/latest) · [Станции и поставщики](https://explore.openaq.org/) |
| Radio Browser | Метаданные станций и адреса интернет-потоков | [Документация API](https://docs.radio-browser.info/). Права на вещание и логотипы принадлежат правообладателям |
| TRXdeck, Receiverbook, KiwiSDR, Radio-Locator, Shortwave DB, LyngSat | Внешние проигрыватели и каталоги | [WebSDR](https://trxdeck.com/websdr) · [Receiverbook](https://www.receiverbook.de/map) · [KiwiSDR](https://rx.linkfanel.net/) · [Radio-Locator](https://radio-locator.com/) · [Shortwave DB](https://www.shortwavedb.org/) · [LyngSat](https://www.lyngsat.com/freeradio/) |
| AudD | Опциональное распознавание музыки по фрагменту | [Документация](https://docs.audd.io/) |
| Microsoft Planetary Computer | Поиск STAC и получение спектральных каналов для сравнения дат | [USGS Landsat Collection 2 Level-2](https://planetarycomputer.microsoft.com/dataset/landsat-c2-l2) · [Copernicus Sentinel-2 L2A](https://planetarycomputer.microsoft.com/dataset/sentinel-2-l2a) |
| Ayuntamiento de Madrid | Дорожные датчики, преобразование координат ETRS89 в WGS84 и группировка | [Данные](https://informo.madrid.es/informo/tmadrid/pm.xml) · [Обозначения](https://datos.madrid.es/dataset/208223-0-trafico-intensidad-tramas/resource/208223-2-trafico-intensidad-tramas/download/208223-2-trafico-intensidad-tramas.pdf) |
| U.S. Customs and Border Protection и FEMA | Статусы КПП, время ожидания и координаты | [CBP](https://bwt.cbp.gov/) · [FEMA](https://gis.fema.gov/arcgis/rest/services/Partner/BorderPorts_CBP/FeatureServer/0) |
| NASA FIRMS, NASA LANCE / EOSDIS | Термоточки VIIRS NOAA-20, фильтрация и агрегация на карте | [Данные FIRMS](https://firms.modaps.eosdis.nasa.gov/active_fire/) |
| © OpenStreetMap contributors | Расположение светофоров через Overpass | [ODbL и атрибуция](https://www.openstreetmap.org/copyright) |
| [OpenFreeMap](https://openfreemap.org/) · © [OpenMapTiles](https://openmaptiles.org/) | Векторные тайлы и подписи | [© OpenStreetMap contributors · ODbL](https://www.openstreetmap.org/copyright) |
| @mapbox/vector-tile, @mapbox/point-geometry, pbf | Разбор векторных тайлов в браузере | [Пакеты](apps/web/package-lock.json), лицензии поставляются в dist/assets |
| Statens vegvesen | Снимки и опубликованные HLS-потоки дорожных камер Норвегии | [Каталог и условия NLOD](https://dataut.vegvesen.no/dataset/webkamera) |
| Powered by TfL Open Data | Лондонские дорожные камеры JamCam | [Условия TfL](https://tfl.gov.uk/corporate/terms-and-conditions/transport-data-service) |
| hls.js | Воспроизведение HLS | [Apache 2.0](https://github.com/video-dev/hls.js/blob/master/LICENSE) |
| Fintraffic / Digitraffic | Каталог дорожных камер Финляндии, фотографии и температура воздуха. Названия станций отформатированы, снимки и замеры сопоставлены по времени | [Источник](https://www.digitraffic.fi/en/road-traffic/#weather-cameras) · [Условия](https://www.digitraffic.fi/en/terms-of-service/) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| GeoNames | Мировой и региональный индексы населённых пунктов, карточки стран и территорий для «Орбиты» | [Выгрузки GeoNames](https://download.geonames.org/export/dump/) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · [Описание изменений](services/voice/src/data/README.md) |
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
