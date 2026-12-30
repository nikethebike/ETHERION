"""Daily hydrology bulletins. Keep unlocated reports and forecasts explicit."""
import asyncio
import io
import json
import re
from datetime import datetime, timedelta, timezone

import aiohttp
from aiohttp import web

from .orbit_camera_cache import CameraCache
from .orbit_places import lookup, normalize
from .radio_browser import AGENT, tls

UA = "https://www.meteo.gov.ua/ua/"
DAILY = UA + "Shchodenna-hidrolohichna-situaciya"
WARNINGS = UA + "Hidrolohichni-poperedzhennya"
POSTS = UA + "_hydro-posts.js"
RU = "https://meteoinfo.ru/images/news/"
MONTHS = "января февраля марта апреля мая июня июля августа сентября октября ноября декабря".split()
ICE = re.compile(r"\b(?:затор|зажор)\w*", re.I)
HIGH = re.compile(r"павод|павід|половод|водопіл|підтоп|подтоп|затоп|заплав|пойм|превышена отметка (?:НЯ|ОЯ)", re.I)
NEGATIVE = re.compile(r"не (?:очіку|ожида|наблюда|спостеріга)|без (?:выхода|виходу|подтоп|підтоп)|"
                      r"(?:затор|зажор)\w* (?:нет|не |зруйн|разруш|ліквід|ликвид)|ниж(?:че|е) (?:отмет|рівн)", re.I)
PLACE = re.compile(r"(?:\b(?:м|с|смт|сел)\.\s*|\b(?:пост|поста|посту|біля)\s+)([А-ЯІЇЄҐ][А-Яа-яІіЇїЄєҐґ’'-]+)")


def city(name, country, region=""):
    matches = [r for r in lookup(name) if r["exact"] and r["country"] == country
               and (not region or normalize(region) == normalize(r["admin1"]))]
    if len(matches) == 1:
        return [matches[0]["longitude"], matches[0]["latitude"]]


def kind(text):
    if NEGATIVE.search(text) or re.search(r"без затор|ниже (?:уровня|поймы)|не достиг|не превыш|нижче рівня|спад павод|на спаді|без зажор", text, re.I):
        return None
    if ICE.search(text):
        return "Ледовый зажор" if "зажор" in text.lower() else "Ледовый затор"
    if HIGH.search(text):
        if "пойм" in text.lower() or "заплав" in text.lower():
            return "Вода на пойме"
        if re.search(r"отметка (НЯ|ОЯ)", text, re.I):
            return "Превышение уровня"
        return "Паводок / разлив"


def russian_rows(rows):
    results = []
    region = river = ""
    for row in rows:
        if len(row) != 5:
            continue
        area, water, place, fact, forecast = (" ".join((c or "").split()) for c in row)
        if not place or place == "Пункт":
            continue
        region, river = area or region, water or river
        actual, expected = kind(fact), kind(forecast)
        if not actual and not expected:
            continue
        name = re.sub(r"^(?:ст|с|г|п|д|рп|пгт|пос|ст-ца)\.\s*", "", place, flags=re.I)
        point = city(name, "Россия", region) if region else None
        results.append(dict(name=f"{river} · {place}", region=region, point=point,
                            label=actual or expected, predicted=not actual,
                            ice=any(v and v.startswith("Ледовый") for v in (actual, expected)),
                            fact=fact, forecast=forecast, location="Центр населённого пункта"))
    return results


def russian(blob, day, url):
    import pdfplumber
    with pdfplumber.open(io.BytesIO(blob)) as pdf:
        heading = " ".join(pdf.pages[0].extract_text().lower().split())
        date = f"{day.day} {MONTHS[day.month-1]} {day.year}"
        if date not in heading or "гидрологическая обстановка" not in heading:
            raise ValueError("unexpected report")
        rows = []
        for page in pdf.pages[:30]:
            # Remove background fills that split multiline table cells.
            page = page.filter(lambda obj: obj["object_type"] != "rect" or min(obj["width"], obj["height"]) < 2)
            for table in page.extract_tables():
                rows.extend(table)
        if not any(len(r) == 5 and r[3] == "Факт" for r in rows):
            raise ValueError("unknown table")
    return dict(source="Росгидромет", url=url, date=day.isoformat(), rows=russian_rows(rows))


def ua_point(name, sentence, posts):
    candidates = [s for s in posts if normalize(s["P"]) == normalize(name)]
    matching = [s for s in candidates if len(s["R"]) >= 4 and normalize(s["R"])[:-1] in normalize(sentence)]
    if len(matching) == 1:
        s = matching[0]
        if -90 <= s["X"] <= 90 and -180 <= s["Y"] <= 180:
            return [s["Y"], s["X"]], "Гидропост · "+s["R"]
    return city(name, "Украина"), "Центр населённого пункта"


def ukrainian(blob, posts, warning, today):
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(blob.decode("utf8"), "html.parser")
    section = soup.select_one("article" if warning else ".hydro-oglyad-text")
    if section is None:
        raise ValueError("unknown bulletin")
    date = None
    if not warning:
        match = re.search(r"\d\d\.\d\d\.\d{4}", section.get_text(" ", strip=True))
        if not match:
            raise ValueError("missing date")
        day = datetime.strptime(match[0], "%d.%m.%Y").date()
        if not 0 <= (today-day).days <= 3:
            raise ValueError("old bulletin")
        date = day.isoformat()
    rows = []
    paragraphs = section.select("p")
    if not paragraphs:
        raise ValueError("empty bulletin")
    for p in paragraphs:
        text = " ".join(p.get_text(" ", strip=True).split())
        text = re.sub(r"(\d) м\. (?=[А-ЯІЇЄҐ])", r"\1 м.\n", text)
        for sentence in re.split(r"\n|(?<!\b[мср])(?<!смт)(?<!обл)\.\s+(?=[А-ЯІЇЄҐ])", text):
            label = kind(sentence)
            if not label:
                continue
            names = list(dict.fromkeys(PLACE.findall(sentence)))
            name = names[0] if len(names) == 1 else ""
            point, location = ua_point(name, sentence, posts) if name else (None, "")
            predicted = warning or bool(re.search(r"очіку|можлив|прогноз|передбача", sentence, re.I))
            rows.append(dict(name=name or "Украина · обзор", point=point, label=label, location=location,
                             predicted=predicted, ice=bool(ICE.search(sentence)), region="Украина",
                             fact="" if predicted else sentence[:360], forecast=sentence[:360] if predicted else ""))
    return dict(source="УкрГМЦ · предупреждения" if warning else "УкрГМЦ · обзор",
                url=WARNINGS if warning else DAILY, date=date, rows=rows)


async def download(session, url):
    for attempt in range(2):
        try:
            return await read_source(session, url)
        except (aiohttp.ClientError, TimeoutError, ValueError):
            if attempt:
                raise
            await asyncio.sleep(1)


async def read_source(session, url):
    async with session.get(url, allow_redirects=False) as response:
        if response.status == 404:
            return None
        if response.status != 200:
            raise ValueError("source unavailable")
        data = bytearray()
        async for part in response.content.iter_chunked(65536):
            data.extend(part)
            if len(data) > 5000000:
                raise ValueError("oversized report")
        return bytes(data)


async def ru_report(session, today):
    for age in range(4):
        day = today-timedelta(days=age)
        url = RU+day.strftime("%Y/%m/%d/flood_%d_%m.pdf")
        blob = await download(session, url)
        if blob and blob.startswith(b"%PDF"):
            return await asyncio.to_thread(russian, blob, day, url)
    raise ValueError("no recent report")


async def load():
    now = datetime.now(timezone.utc)
    today = (now+timedelta(hours=3)).date()
    timeout = aiohttp.ClientTimeout(total=13, connect=8)
    async with aiohttp.ClientSession(connector=aiohttp.TCPConnector(ssl=tls()), timeout=timeout,
                                     headers={"User-Agent": AGENT}) as session:
        ru, daily, warning, js = await asyncio.gather(ru_report(session, today), download(session, DAILY),
            download(session, WARNINGS), download(session, POSTS), return_exceptions=True)
    posts = []
    if isinstance(js, bytes):
        try:
            posts = list(json.loads(js[js.index(b"{"):js.rindex(b"}")+1]).values())
        except (ValueError, AttributeError):
            pass
    reports = [ru if isinstance(ru, dict) else dict(source="Росгидромет", error=True, rows=[], url="https://meteoinfo.ru/")]
    for is_warning, data in enumerate([daily, warning]):
        try:
            if not isinstance(data, bytes):
                raise ValueError()
            reports.append(ukrainian(data, posts, bool(is_warning), today))
        except (ValueError, KeyError, TypeError, ImportError):
            reports.append(dict(source="УкрГМЦ · "+("предупреждения" if is_warning else "обзор"),
                                error=True, rows=[], url=WARNINGS if is_warning else DAILY))
    return dict(reports=reports, fetched=now.isoformat())


def register_hydro(app):
    cache = CameraCache(1)
    last_complete = None

    async def handler(request):
        nonlocal last_complete
        now = datetime.now(timezone.utc)
        if last_complete and now - datetime.fromisoformat(last_complete["fetched"]) < timedelta(minutes=30):
            return web.json_response(last_complete)
        result = await cache.get("reports", 300, load)
        if not any(r.get("error") for r in result["reports"]):
            last_complete = result
        return web.json_response(result)

    async def cleanup(_):
        await cache.close()

    app.router.add_get("/api/orbit/hydro", handler)
    app.on_cleanup.append(cleanup)
