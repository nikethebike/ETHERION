"""Relay only catalogue media. Validate and pin every destination, including redirects."""
import ipaddress
import re
import socket
from contextlib import asynccontextmanager

import aiohttp
from yarl import URL

from .radio_browser import AGENT, tls


def public(address):
    ip = ipaddress.ip_address(address)
    return ip.is_global and not ip.is_multicast and not ip.is_reserved


class PublicResolver(aiohttp.ThreadedResolver):
    async def resolve(self, host, port=0, family=socket.AF_INET):
        rows = await super().resolve(host, port, family)
        good = [row for row in rows if public(row["host"])]
        # Some desktop VPNs return synthetic addresses. Never connect to these.
        if not good and rows and all(ipaddress.ip_address(r["host"]) in ipaddress.ip_network("198.18.0.0/15")
                                     for r in rows):
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=5)) as dns:
                async with dns.get("https://cloudflare-dns.com/dns-query", params={"name": host, "type": "A"},
                                   headers={"Accept": "application/dns-json"}, ssl=tls(), allow_redirects=False) as r:
                    answers = (await r.json(content_type=None)).get("Answer", [])
            good = [dict(rows[0], host=a["data"]) for a in answers if a["type"] == 1 and public(a["data"])]
        if not good:
            raise OSError("Non-public station address")
        return good


def check_url(url):
    host = url.raw_host
    if (url.scheme not in ("https", "http") or not host or url.user is not None
            or not re.fullmatch(r"[a-zA-Z0-9.-]+", host) or "." not in host
            or url.port not in (80, 443) and not 1024 <= url.port <= 65535):
        raise ValueError
    if re.fullmatch(r"[0-9.]+", host) and not public(host):
        raise ValueError


@asynccontextmanager
async def upstream(address, audio=True):
    url = URL(address)
    connector = aiohttp.TCPConnector(resolver=PublicResolver(), family=socket.AF_INET, ssl=tls())
    headers = {"User-Agent": AGENT, "Accept-Encoding": "identity"}
    if audio:
        headers["Icy-MetaData"] = "1"
    timeout = aiohttp.ClientTimeout(total=None if audio else 12, connect=9, sock_read=14)
    async with aiohttp.ClientSession(connector=connector, headers=headers, timeout=timeout,
                                     cookie_jar=aiohttp.DummyCookieJar(), auto_decompress=False) as client:
        for _ in range(5):
            check_url(url)
            async with client.get(url, allow_redirects=False) as response:
                if response.status in (301, 302, 303, 307, 308):
                    url = url.join(URL(response.headers["Location"]))
                    continue
                if response.status != 200:
                    raise OSError("Bad response")
                yield response
                return
        raise OSError("Redirect loop")


def title(data):
    match = re.search(br"StreamTitle='(.*?)';", data, re.S)
    if match:
        try:
            return match[1].decode("utf-8").strip()[:250]
        except UnicodeDecodeError:
            return match[1].decode("cp1251", "replace").strip()[:250]


async def chunks(response, state):
    interval = int(response.headers.get("icy-metaint", 0))
    if not 0 <= interval <= 4_000_000:
        raise ValueError
    stream = response.content
    left = interval
    while True:
        part = await stream.read(min(left, 16384) if interval else 16384)
        if not part:
            break
        yield part
        left -= len(part)
        if interval and not left:
            size = (await stream.readexactly(1))[0] * 16
            if size:
                text = title(await stream.readexactly(size))
                if text is not None:
                    state["title"] = text
            left = interval
