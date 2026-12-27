"""Read-only public search. Remote strings are display data, never agent input."""

import asyncio
import base64
import json
import re
import time
from collections import OrderedDict
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import quote, unquote, urlsplit
from xml.etree import ElementTree

import aiohttp

ADDRESS = re.compile(r"^(?:(?:марк|эф[ие]рион)[,.:!\s]+)?(?:пожалуйста[,\s]+)?", re.I)
SHOW = re.compile(r"^покажи(?: мне)?[,\s]+(?:пожалуйста[,\s]+)?", re.I)
INTENT = re.compile(
    r"^(?:(?:скажи|расскажи)(?: мне)?[,\s]+)?"
    r"(?:кто так(?:ой|ая|ие)|что такое|найди в интернете)[,:\s]+", re.I)
SUBJECT = re.compile(r"[а-яёa-z0-9][а-яёa-z0-9'’ \-]{0,89}", re.I)
PRIVATE = re.compile(
    r"\b(?:мо[йяиелю]|моё|мне|меня|наш[аиу]?|тво[йяиелюё]|сво[йяиелюё]|"
    r"парол\w*|логин\w*|переписк\w*|контакт\w*|почт[ау]|историю чата|"
    r"файл\w*|папк\w*|документ\w*|окно|открытые приложения|устройства вывода)\b", re.I)
WIKI = "https://ru.wikipedia.org"
NEWS = "https://news.google.com"
AGENT = "ETHERION/0.1 (https://github.com/nikethebike/ETHERION)"


def local_show(text):
    """Keep local commands ahead of the generic 'show me' search trigger."""
    from .desktop_commands import parse
    from .file_commands import parse_file
    from .media_commands import parse_media
    from .system_commands import parse_system

    phrase = ADDRESS.sub("", " ".join(text.split())).rstrip(" ?!.…")
    prefix = SHOW.match(phrase)
    if not prefix:
        return None
    target = phrase[prefix.end():].casefold()
    normalized = "покажи " + target
    if parse_system(normalized) or parse_file(normalized) or parse_media(normalized) or parse(normalized):
        return normalized
    target = re.sub(r"^(температур|загрузк)у ", r"\1а ", target)
    system = parse_system(target)
    if system and system[0] in {
        "summary", "temps", "cpu", "gpu", "cpu_temp", "ram", "health", "space", "top_ram", "top_cpu"
    }:
        return target
    return None


def topic(text):
    phrase = ADDRESS.sub("", " ".join(text.split())).rstrip(" ?!.…")
    show = SHOW.match(phrase)
    if show:
        if local_show(phrase):
            return None
        phrase = phrase[show.end():]
        phrase = re.sub(r"^проекцию(?: на тему)?[,\s]+", "", phrase, flags=re.I)
    elif not INTENT.match(phrase):
        return None
    phrase = INTENT.sub("", phrase)
    phrase = re.sub(r",?\s+пожалуйста$", "", phrase, flags=re.I).strip(' «»"')
    if not SUBJECT.fullmatch(phrase) or (show and PRIVATE.search(phrase)):
        return None
    if phrase.casefold().startswith(("мой ", "моя ", "мои ", "наш ", "наша ", "твой ", "твоя ")):
        return None
    name = phrase.casefold()
    if name in {"я", "ты", "мы", "он", "она", "они", "вы", "это", "проекцию",
                "кто такой", "кто такая", "что такое", "кто такие"} or len(name.split()) > 9:
        return None
    if re.fullmatch(r"дар(?:и[оа]|ь[оея]) ам[ао]де[йия]", name):
        return "Дарио Амодеи"
    return phrase


def clean(value):
    return " ".join(re.sub(r"<[^>]*>", "", value).split())


def headlines(data, subject):
    if b"<!DOCTYPE" in data.upper():
        return []
    root = ElementTree.fromstring(data)
    words = [word[:5] for word in subject.casefold().split() if len(word) >= 3]
    results = []
    publishers = set()
    for item in root.findall("./channel/item"):
        source = clean(item.findtext("source") or "")[:55]
        url = (item.findtext("link") or "").strip()
        title = clean(item.findtext("title") or "").removesuffix(" - " + source)
        if not source or not title or source in publishers or not url.startswith(NEWS + "/rss/articles/"):
            continue
        if words and not any(w in title.casefold() for w in words[-2:]):
            continue
        try:
            date = parsedate_to_datetime(item.findtext("pubDate") or "").strftime("%d.%m.%Y")
        except (ValueError, TypeError, OverflowError):
            date = ""
        results.append({"title": title[:200], "url": url, "publisher": source, "date": date})
        publishers.add(source)
        if len(results) == 3:
            break
    return results


async def get(session, url, params=None):
    async with session.get(url, params=params, allow_redirects=False) as response:
        if response.status == 404:
            return b""
        if response.status != 200:
            raise ValueError("Source unavailable")
        data = bytearray()
        async for part in response.content.iter_chunked(65536):
            data.extend(part)
            if len(data) > 1_000_000:
                raise ValueError("Source response too large")
        return bytes(data)


async def news(session, subject):
    data = await get(session, NEWS + "/rss/search",
                     {"q": subject, "hl": "ru", "gl": "RU", "ceid": "RU:ru"})
    return headlines(data, subject) if data else []


async def encyclopedia(session, subject):
    async def summary(title):
        url = WIKI + "/api/rest_v1/page/summary/" + quote(title.replace(" ", "_"), safe="")
        data = await get(session, url)
        if not data:
            return None
        article = json.loads(data)
        if not article.get("extract") or article.get("type") == "disambiguation":
            return None
        text = clean(article["extract"])
        lines = re.split(r"(?<=[.!?…])\s+(?=[А-ЯЁA-Z])", text)[:3]
        facts = [line if len(line) <= 320 else line[:316].rsplit(" ", 1)[0] + "…" for line in lines]
        name = article["title"]
        return {"title": name, "facts": facts, "_image": (article.get("thumbnail") or {}).get("source"),
                "url": WIKI + "/wiki/" + quote(name.replace(" ", "_"), safe="")}

    found = await summary(subject[0].upper() + subject[1:])
    if found:
        return found
    data = await get(session, WIKI + "/w/api.php", {"action": "query", "format": "json",
                     "list": "search", "srsearch": subject, "srlimit": "4"})
    if data:
        for hit in json.loads(data).get("query", {}).get("search", []):
            name = hit["title"]
            tokens = re.findall(r"\w+", name.casefold())
            if all(word in tokens for word in re.findall(r"\w+", subject.casefold())):
                return await summary(name)
    return None


async def photograph(session, thumbnail):
    """Use only the Commons thumbnail referenced by the matching article."""
    url = urlsplit(thumbnail)
    if (url.scheme != "https" or url.netloc not in {"thumb.wikimedia.org", "upload.wikimedia.org"}
            or not url.path.startswith("/wikipedia/commons/thumb/")):
        return None
    filename = unquote(url.path.split("/")[-2])
    if not filename.lower().endswith((".jpg", ".jpeg", ".png")):
        return None
    params = {"action": "query", "format": "json", "titles": "File:" + filename,
              "prop": "imageinfo", "iiprop": "extmetadata",
              "iiextmetadatafilter": "Artist|LicenseShortName|LicenseUrl"}
    info, image = await asyncio.gather(
        get(session, "https://commons.wikimedia.org/w/api.php", params),
        get(session, thumbnail),
    )
    if not image or len(image) > 160000:
        return None
    if image.startswith(b"\xff\xd8\xff"):
        mime = "image/jpeg"
    elif image.startswith(b"\x89PNG\r\n\x1a\n") and b"acTL" not in image:
        mime = "image/png"
    else:
        return None
    page = next(iter(json.loads(info)["query"]["pages"].values()), {})
    details = (page.get("imageinfo") or [{}])[0].get("extmetadata", {})

    def field(key):
        return clean(details.get(key, {}).get("value", ""))

    author, license_name = field("Artist"), field("LicenseShortName")
    if not author or not license_name:
        return None
    return {"src": f"data:{mime};base64," + base64.b64encode(image).decode("ascii"),
            "author": author, "license": license_name, "licenseUrl": field("LicenseUrl"),
            "source": "https://commons.wikimedia.org/wiki/File:" + quote(filename, safe="")}


class Results:
    """Short-lived, bounded per-server cache for repeated requests to public providers."""

    def __init__(self):
        self.items = OrderedDict()

    async def lookup(self, session, subject, reader):
        key = (reader, subject.casefold())
        now = time.monotonic()
        for old in list(self.items):
            if self.items[old][0] <= now:
                del self.items[old]
        if key in self.items:
            return self.items[key][1]
        data = await reader(session, subject)
        if data:
            self.items[key] = (time.monotonic() + 300, data)
            if len(self.items) > 64:
                self.items.popitem(last=False)
        return data


async def collect(subject, cache):
    yield {"stage": "search", "subject": subject,
           "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds")}

    async def fetch(key, reader, query=subject):
        try:
            async with asyncio.timeout(4 if key == "photo" else 9):
                return {"stage": key, "data": await cache.lookup(session, query, reader)}
        except (TimeoutError, aiohttp.ClientError, ValueError, ElementTree.ParseError,
                TypeError, AttributeError, KeyError):
            return {"stage": key, "data": None, "failed": True}

    async with aiohttp.ClientSession(headers={"User-Agent": AGENT}) as session:
        async with asyncio.TaskGroup() as group:
            tasks = [group.create_task(fetch("wiki", encyclopedia)), group.create_task(fetch("news", news))]
            photo = None
            for done in asyncio.as_completed(tasks):
                event = await done
                if event["stage"] == "wiki" and event["data"]:
                    article = event["data"].copy()
                    thumbnail = article.pop("_image", None)
                    if thumbnail:
                        photo = group.create_task(fetch("photo", photograph, thumbnail))
                    event["data"] = article
                yield event
            if photo:
                yield await photo
    yield {"stage": "complete"}
