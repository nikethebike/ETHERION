"""Per-selection public catalogue lookups. Callers supply identifiers, never URLs."""
import asyncio
import html
import json
import re
import time
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote, urlencode, urlsplit

from aiohttp import ClientError, web

UA = {"User-Agent": "ETHERION/0.1 (https://github.com/nikethebike/ETHERION)"}
WIKI = "https://www.wikidata.org/w/api.php"
COMMONS = "https://commons.wikimedia.org/w/api.php"
UCS = "https://www.ucsusa.org/resources/satellite-database"
MISSIONS = {
    "25544": ("Q25271", "МКС — орбитальная лаборатория. Её сборка началась в 1998 году с запуска модуля «Заря».",
              "NASA", "https://www.nasa.gov/international-space-station/zarya-module/"),
    "20580": ("Q2513", "Космический телескоп «Хаббл» работает с 1990 года. Последняя экспедиция обслуживания состоялась в 2009 году.",
              "ESA", "https://www.esa.int/kids/en/learn/Technology/Spacecraft/The_Hubble_Space_Telescope"),
}
STATUS = {"+": "Работает", "-": "Не работает", "P": "Частично работает", "B": "Резерв",
          "S": "Ожидание", "X": "Расширенная миссия", "D": "Сошёл с орбиты"}


def source(name, url):
    return {"name": name, "url": url}


@lru_cache(maxsize=1)
def archive():
    pack = json.loads((Path(__file__).parent/"data"/"ucs_satellites.json").read_text(encoding="utf-8"))
    fields = pack["fields"][1:]
    return {str(row[0]): [pack["strings"][field][i] for field, i in zip(fields, row[1:])]
            for row in pack["records"]}


def history(number):
    meta, sources = {}, []
    if number in archive():
        operator, country, purpose = archive()[number]
        meta = {"Оператор · UCS 2023": operator, "Страна · UCS 2023": country, "Назначение · UCS 2023": purpose}
        sources.append(source("UCS · архив 01.05.2023", UCS))
    if number in MISSIONS:
        _, meta["История миссии"], agency, url = MISSIONS[number]
        sources.append(source(agency, url))
    return {"metadata": meta, "sources": sources}


async def satcat(number, get):
    url = "https://celestrak.org/satcat/records.php?CATNR="+number+"&FORMAT=JSON"
    rows = await get(url, UA)
    r = next((r for r in rows if str(r["NORAD_CAT_ID"]) == number), None)
    if not r:
        return {}
    return {"metadata": {"Статус SATCAT": STATUS.get(r.get("OPS_STATUS_CODE"), "Не определён"),
                         "Дата запуска": r.get("LAUNCH_DATE"), "Код владельца": r.get("OWNER"),
                         "Площадка запуска": r.get("LAUNCH_SITE"), "Сход с орбиты": r.get("DECAY_DATE")},
            "sources": [source("CelesTrak SATCAT", url)]}


async def plane_photo(number, registration, get):
    data = await get("https://api.planespotters.net/pub/photos/hex/"+number, UA)
    for p in data.get("photos", [])[:5]:
        src = (p.get("thumbnail_large") or p.get("thumbnail") or {}).get("src", "")
        link = p.get("link", "")
        if not (re.fullmatch(r"https://t\.plnspttrs\.net/[\w./-]+\.jpg", src)
                and link.startswith("https://www.planespotters.net/photo/") and p.get("photographer")):
            continue
        if registration:
            slug = urlsplit(link).path.split("/")[-1].upper()
            if not slug.replace("-", "").startswith(registration.replace("-", "")):
                continue
        return {"media": {"src": src, "source": link, "author": p["photographer"],
                          "license": "Planespotters", "licenseUrl": link}}
    return {}


async def wiki(get, **params):
    return await get(WIKI+"?"+urlencode({"format": "json", **params}), UA)


def values(claims, prop):
    for statement in claims.get(prop, []):
        if statement.get("rank") == "deprecated" or "P582" in statement.get("qualifiers", {}):
            continue
        value = statement.get("mainsnak", {}).get("datavalue", {}).get("value")
        if value is not None:
            yield value


async def commons(filename, get):
    if not re.search(r"\.(?:jpg|jpeg|png)$", filename, re.I):
        return None
    params = {"action": "query", "format": "json", "titles": "File:"+filename, "prop": "imageinfo",
              "iiprop": "url|extmetadata", "iiurlwidth": 500,
              "iiextmetadatafilter": "Artist|LicenseShortName|LicenseUrl"}
    info = await get(COMMONS+"?"+urlencode(params), UA)
    page = next(iter(info["query"]["pages"].values()))
    if not page.get("imageinfo"):
        return None
    image = page["imageinfo"][0]
    src = image.get("thumburl", "")
    if not src.startswith(("https://upload.wikimedia.org/wikipedia/commons/thumb/",
                           "https://thumb.wikimedia.org/wikipedia/commons/thumb/")):
        return None

    def field(name):
        text = image.get("extmetadata", {}).get(name, {}).get("value", "")
        return html.unescape(re.sub("<[^>]+>", "", text)).strip()[:250]

    author, license_name = field("Artist"), field("LicenseShortName")
    if not author or not license_name.startswith(("CC BY", "CC0", "Public domain")):
        return None
    page_url = "https://commons.wikimedia.org/wiki/File:"+quote(filename, safe="")
    license_url = field("LicenseUrl")
    return {"src": src, "source": page_url, "author": author, "license": license_name,
            "licenseUrl": license_url if license_url.startswith("https://creativecommons.org/") else page_url}


async def imo_photo(number, get):
    # An exact IMO category may contain a subcategory for each former name.
    async def files(title):
        params = {"action": "query", "format": "json", "list": "categorymembers",
                  "cmtitle": title, "cmtype": "file|subcat", "cmlimit": 24}
        result = await get(COMMONS+"?"+urlencode(params), UA)
        return result["query"]["categorymembers"]

    members = await files("Category:IMO "+number)
    if not any(row["ns"] == 6 for row in members):
        sub = next((row["title"] for row in members if row["ns"] == 14), None)
        if sub:
            members = await files(sub)
    for row in members:
        title = row["title"]
        if row["ns"] == 6 and re.search(r"\.jpe?g$", title, re.I):
            return await commons(title.removeprefix("File:"), get)


async def wikidata(prop, number, get):
    if prop == "P377" and number in MISSIONS:
        qid = MISSIONS[number][0]
    else:
        results = await wiki(get, action="query", list="search", srsearch=f"haswbstatement:{prop}={number}",
                             srnamespace=0, srlimit=2)
        hits = results["query"]["search"]
        if len(hits) != 1:
            return {}
        qid = hits[0]["title"]
    if not re.fullmatch(r"Q\d+", qid):
        return {}
    entity = (await wiki(get, action="wbgetentities", ids=qid, props="claims|descriptions",
                         languages="ru|en"))["entities"][qid]
    claims = entity["claims"]
    if number not in values(claims, prop):
        return {}
    meta = {"Описание": entity.get("descriptions", {}).get("ru", {}).get("value")}
    sources = [source("Wikidata · "+qid, "https://www.wikidata.org/wiki/"+qid)]
    keys = {"P137": "Оператор"}
    if prop in ("P458", "P587"):
        keys.update({"P8047": "Флаг", "P532": "Порт регистрации"})
    if prop != "P377":
        inception = next(values(claims, "P571"), {})
        if inception.get("precision", 0) >= 9:
            meta["Год создания · Wikidata"] = inception["time"][1:5]
    ids = {key: next(values(claims, key), {}).get("id") for key in keys}
    items = [v for v in ids.values() if v]
    if items:
        result = await wiki(get, action="wbgetentities", ids="|".join(items), props="labels", languages="ru|en")
        for key, item in ids.items():
            label = result["entities"].get(item, {}).get("labels", {})
            meta[keys[key]] = (label.get("ru") or label.get("en") or {}).get("value")
    photo = None
    image = next(values(claims, "P18"), None)
    if image and prop != "P426":
        try:
            photo = await commons(image, get)
        except (ClientError, ValueError, KeyError, TimeoutError):
            pass
    return {"metadata": meta, "sources": sources, "media": photo}


def registry_handler(get):
    cache = {}
    limit = asyncio.Semaphore(5)

    async def lookup(request):
        provider = request.match_info["provider"]
        number = request.query.get("id", "")
        reg = request.query.get("reg", "")
        rules = {"ucs": r"\d{1,9}", "satcat": r"\d{1,9}", "P377": r"\d{1,9}", "P458": r"\d{7}",
                 "P587": r"\d{9}", "P426": r"[A-Z0-9-]{3,12}", "plane": r"[a-fA-F0-9]{6}"}
        if (provider not in rules or not re.fullmatch(rules[provider], number)
                or not re.fullmatch(r"[A-Z0-9-]{0,12}", reg)):
            raise web.HTTPBadRequest()
        if provider == "ucs":
            return web.json_response(history(number))
        key = provider, number, reg
        async with limit:
            now = time.monotonic()
            if key in cache and cache[key][0] > now:
                return web.json_response(cache[key][1])
            try:
                async with asyncio.timeout(19):
                    if provider == "satcat":
                        result = await satcat(number, get)
                    elif provider == "plane":
                        result = await plane_photo(number, reg, get)
                    else:
                        result = await wikidata(provider, number, get)
                        if provider == "P458" and not result.get("media"):
                            try:
                                result["media"] = await imo_photo(number, get)
                            except (ClientError, ValueError, KeyError, TimeoutError):
                                pass
            except (ClientError, TimeoutError, KeyError, TypeError, ValueError, AttributeError):
                raise web.HTTPBadGateway()
            if provider != "plane":
                if len(cache) >= 256:
                    cache.pop(next(iter(cache)))
                cache[key] = (now+(3600 if result else 300), result)
            return web.json_response(result)

    return lookup
