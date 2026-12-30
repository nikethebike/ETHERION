"""City mentions in public Russian and Ukrainian RSS headlines."""
import asyncio
import html
import re
import time
from email.utils import parsedate_to_datetime
from functools import lru_cache
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET

import aiohttp

from .orbit_places import lookup

FEEDS = (
    "https://www.interfax.ru/rss",
    "https://www.pravda.com.ua/rss/",
    "https://www.kommersant.ru/rss/news.xml",
    "https://www.ukrinform.ua/rss/block-lastnews",
    "https://lenta.ru/rss/news",
    "https://www.ukrinform.ua/rss/rubric-regions",
    "https://www.fontanka.ru/rss-feeds/rss.xml",
    "https://www.032.ua/rss",
    "https://ngs.ru/rss-feeds/rss.xml",
    "https://www.057.ua/rss",
    "https://74.ru/rss-feeds/rss.xml",
    "https://www.048.ua/rss",
    "https://161.ru/rss-feeds/rss.xml",
    "https://www.44.ua/rss",
    "https://www.e1.ru/rss-feeds/rss.xml",
    "https://www.056.ua/rss",
)

# Only match whole words in titles. The publisher's address is not an event location.
CITIES = """
Москва Москве Москвы Москву Москвой Москві Москви
Санкт-Петербург Петербург Петербурге Петербурга Петербургу Петербурзі
Нижний_Новгород Нижнем_Новгороде Нижнего_Новгорода
Ростов-на-Дону Ростове-на-Дону Ростова-на-Дону
Великий_Новгород Великом_Новгороде Великого_Новгорода
Казань Казани Казанью
Пермь Перми
Тюмень Тюмени
Уфа Уфе Уфы Уфу
Самара Самаре Самары Самару
Тула Туле Тулы Тулу
Рязань Рязани
Тверь Твери
Вологда Вологде Вологды
Пенза Пензе Пензы
Чита Чите Читы
Махачкала Махачкале Махачкалы
Сочи
Улан-Удэ
Ярославль Ярославле Ярославля
Ставрополь Ставрополе Ставрополя
Грозный Грозном Грозного
Орёл Орле
Киев Киеве Киева Київ Києві Києва Києву
Харьков Харькове Харькова Харків Харкові Харкова Харковом
Львов Львове Львова Львів Львові
Днепр Днепре Дніпро Дніпрі
Одесса Одессе Одессы Одессу Одеса Одесі Одеси Одесу
Запорожье Запорожья Запоріжжя Запоріжжі
Полтава Полтаве Полтаві Полтавы Полтави
Сумы Сумах Сум Суми
Чернигов Чернигове Чернигова Чернігів Чернігові Чернігова
Николаев Николаеве Николаева Миколаїв Миколаєві Миколаєва
Черновцы Черновцах Чернівці Чернівцях Чернівців
Черкассы Черкассах Черкаси Черкасах
Винница Виннице Винницы Вінниця Вінниці
Хмельницкий Хмельницком Хмельницький Хмельницькому
Кривой_Рог Кривом_Роге Кривого_Рога Кривий_Ріг Кривому_Розі Кривого_Рогу
Ивано-Франковск Івано-Франківськ Івано-Франківську Івано-Франківська
Тернополь Тернополе Тернопіль Тернополі Тернополя
Луцк Луцке Луцьк Луцьку Луцька
Ровно Рівне Рівному Рівного
Житомир Житомире Житомирі Житомира
Кропивницкий Кропивницький Кропивницькому
Ужгород Ужгороде Ужгороді Ужгорода
Херсон Херсоне Херсоні Херсона
Донецк Донецке Донецьк Донецьку Донецька
Луганск Луганске Луганськ Луганську Луганська
Мариуполь Мариуполе Маріуполь Маріуполі Маріуполя
Краматорск Краматорске Краматорськ Краматорську Краматорська
Кременчуг Кременчуге Кременчук Кременчуці Кременчука
"""
REGULAR = """Владивосток Хабаровск Иркутск Красноярск Омск Томск Новосибирск Екатеринбург
Челябинск Курган Барнаул Сургут Краснодар Волгоград Воронеж Курск Белгород Брянск Липецк
Смоленск Тамбов Псков Мурманск Архангельск Калининград Саратов
Новороссийск Оренбург Ижевск Ульяновск Киров Петрозаводск Якутск Нижневартовск
Новокузнецк Магадан Владикавказ Нальчик Норильск Таганрог Саранск"""

def norm(text):
    return text.casefold().replace("ё", "е").replace("‑", "-").replace("–", "-")


ALIASES = {}
for line in CITIES.strip().splitlines():
    names = [s.replace("_", " ") for s in line.split()]
    for form in names:
        if form != "Ровно":
            ALIASES[norm(form)] = names[0]
for city in REGULAR.split():
    for suffix in ("", "е", "а", "у", "ом"):
        ALIASES[norm(city + suffix)] = city
MENTION = re.compile(r"(?<![\w-])(?:" + "|".join(map(re.escape, ALIASES)) + r")(?![\w-])")


@lru_cache(maxsize=256)
def locate(city):
    return next((r for r in lookup(city) if r["exact"] and r["country"] in ("Россия", "Украина")
                 and (r["name"] == city or city == "Ростов-на-Дону")), None)


def parse(blob, now):
    if b"<!DOCTYPE" in blob.upper():
        raise ValueError("doctype")
    root = ET.fromstring(blob)
    if root.find("channel") is None:
        raise ValueError("not RSS")
    rows = []
    for item in root.iter("item"):
        title = " ".join(html.unescape(item.findtext("title") or "").split())
        link = (item.findtext("link") or "").strip()
        try:
            stamp = int(parsedate_to_datetime(item.findtext("pubDate") or "").timestamp())
            url = urlsplit(link)
            if not (now-172800 <= stamp <= now and url.scheme in ("https", "http")
                    and url.hostname and not url.username and "\\" not in link and len(link) <= 1800):
                continue
        except (ValueError, TypeError, OverflowError, OSError):
            continue
        match = MENTION.search(norm(title))
        if match and len(title) <= 500:
            rows.append((stamp, ALIASES[match[0]], title, link, url.hostname))
    return rows


def collection(batches):
    points = {}
    seen = set()
    for stamp, city, title, link, publisher in sorted((r for batch in batches for r in batch), reverse=True):
        if norm(title) in seen:
            continue
        seen.add(norm(title))
        place = locate(city)
        if not place:
            continue
        point = (place["longitude"], place["latitude"])
        row = points.setdefault(point, dict(name=city, region="RU" if place["country"] == "Россия" else "UA",
                                            links=[], count=0))
        if row["count"] < 15:
            row["links"].append(dict(url=link, title=title, publisher=publisher, published=stamp))
            row["count"] += 1
    return dict(type="FeatureCollection", feeds=len(batches), total=len(FEEDS), features=[
        dict(type="Feature", geometry=dict(type="Point", coordinates=point), properties=row)
        for point, row in points.items()])


async def regional(session, fetch):
    now = int(time.time())

    async def read(url):
        try:
            blob = await fetch(session, url, raw=True)
            return await asyncio.to_thread(parse, blob, now)
        except (TimeoutError, aiohttp.ClientError, OSError, ValueError, ET.ParseError, LookupError):
            return None

    batches = [b for b in await asyncio.gather(*(read(url) for url in FEEDS)) if b is not None]
    if not batches:
        raise ValueError("RSS unavailable")
    return await asyncio.to_thread(collection, batches)
