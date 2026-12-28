"""Rebuild local GeoNames populated-place search from country dumps and alternate names."""
from collections import defaultdict
from pathlib import Path
import sys
import urllib.request
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from services.voice.src.orbit_places import INDEX, normalize

CACHE = ROOT / ".cache/orbit-data"
CACHE.mkdir(exist_ok=True, parents=True)
COUNTRIES = dict(RU="Россия", UA="Украина", BY="Беларусь", KZ="Казахстан",
                 AM="Армения", AZ="Азербайджан", KG="Кыргызстан", MD="Молдова",
                 TJ="Таджикистан", TM="Туркменистан", UZ="Узбекистан", GE="Грузия")
LANGS = dict(UA="uk", BY="be", AM="hy", AZ="az", GE="ka", KZ="kk", KG="ky",
             MD="ro", TJ="tg", TM="tk", UZ="uz")
BASE = "https://download.geonames.org/export/dump/"


def source(filename, remote):
    path = CACHE / filename
    if not path.exists():
        urllib.request.urlretrieve(BASE + remote, path)
    return path


def rows(cc, alt=False):
    path = source(cc+"-alt.zip", "alternatenames/"+cc+".zip") if alt else source(cc+".zip", cc+".zip")
    with ZipFile(path) as archive, archive.open(cc+".txt") as data:
        for line in data:
            yield line.decode().rstrip("\r\n").split("\t")


def build():
    regions = {}
    for line in source("admin1CodesASCII.txt", "admin1CodesASCII.txt").read_text("utf8").splitlines():
        key, name, _, uid = line.split("\t")
        regions[key] = (name, uid)
    shards = defaultdict(list)
    for cc, country in COUNTRIES.items():
        names = defaultdict(list)
        for row in rows(cc, True):
            if row[2] in {"ru", LANGS.get(cc)} and not row[7]:
                names[row[1]].append((row[2] != "ru", not row[4], row[3]))
        count = 0
        for row in rows(cc):
            if row[6] != "P" or row[7] in {"PPLH", "PPLQ", "PPLW", "PPLX", "PPLCH", "PPLF"}:
                continue
            uid = row[0]
            alternatives = [x[2] for x in sorted(names.get(uid, []))]
            cyrillic = [s for s in row[3].split(",") if any("А" <= c <= "я" for c in s)]
            name = (alternatives or cyrillic or [row[1]])[0]
            region, rid = regions.get(cc+"."+row[10], ("", ""))
            if rid in names:
                region = min(names[rid])[2]
            keys = {normalize(v) for v in [row[1], row[2], *alternatives, *cyrillic]}
            keys = sorted(k for k in keys if len(k) >= 2)
            fields = "\t".join((uid, name, region, country, row[4], row[5], row[14] or "0"))
            for prefix in {k[:2] for k in keys}:
                shards[prefix].append("|".join(k for k in keys if k.startswith(prefix))+"\t"+fields)
            count += 1
        print(cc, count)
    with ZipFile(INDEX, "w") as archive:
        for prefix, lines in sorted(shards.items()):
            archive.writestr(ZipInfo(prefix), "\n".join(sorted(lines)).encode(), compress_type=ZIP_DEFLATED)


if __name__ == "__main__":
    build()
