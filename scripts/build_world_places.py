"""Build the offline global gazetteer and country cards from GeoNames."""
import json
from collections import defaultdict
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from build_orbit_places import ROOT, source, normalize

DATA = ROOT / "services/voice/src"
CENTERS = json.loads((DATA / "country_centers.json").read_text())
CENTERS.update(AX=[19.94,60.1], MF=[-63.08,18.07], BQ=[-68.28,12.15], SX=[-63.05,18.03],
               CW=[-68.97,12.17], BL=[-62.85,17.90], UM=[-177.37,28.21], SS=[30.2,7.3])


LANDMARKS = {
    524901: "Москва", 498817: "Санкт-Петербург", 551487: "Казань", 1486209: "Екатеринбург",
    1496747: "Новосибирск", 2013348: "Владивосток", 2643743: "Лондон", 2988507: "Париж",
    5128581: "Нью-Йорк", 5368361: "Лос-Анджелес", 1850147: "Токио", 1816670: "Пекин",
    292223: "Дубай", 2147714: "Сидней", 3369157: "Кейптаун", 3451190: "Рио-де-Жанейро", 1880252: "Сингапур",
}


def landmarks():
    from services.voice.src.orbit_places import search
    rows = []
    for uid, name in LANDMARKS.items():
        row = next(r for r in search(name) if r["id"] == uid)
        rows.append(dict(row, name=name))
    (ROOT / "apps/web/src/orbitLandmarks.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=2)+"\n", "utf8")


def build():
    countries = {}
    for line in source("countryInfo.txt", "countryInfo.txt").read_text("utf8").splitlines():
        if not line or line.startswith("#"):
            continue
        cc, iso3, numeric, _, name, capital, area, pop, continent, domain, currency, _, phone, *rest = line.split("\t")
        if cc in ("CS", "AN"):
            continue
        countries[cc] = dict(iso3=iso3, numeric=numeric, name=name, capital=capital, area=float(area or 0),
                             population=int(pop or 0), continent=continent, domain=domain, currency=currency,
                             phone=phone, id=rest[3], point=CENTERS[cc])
    regions = {r.split("\t")[0]: r.split("\t")[1] for r in
               source("admin1CodesASCII.txt", "admin1CodesASCII.txt").read_text("utf8").splitlines()}
    shards = defaultdict(list)
    count = 0
    with ZipFile(source("cities500.zip", "cities500.zip")) as db, db.open("cities500.txt") as stream:
        for line in stream:
            r = line.decode().rstrip("\r\n").split("\t")
            uid, name, ascii_name, aliases, lat, lon, _, kind, cc = r[:9]
            if cc not in countries or kind in {"PPLH", "PPLQ", "PPLW", "PPLX", "PPLCH", "PPLF"}:
                continue
            count += 1
            fields = "\t".join((uid, name, regions.get(cc+"."+r[10], ""), cc, lat, lon, r[14],
                                r[17], r[15] or r[16], kind, r[18]))
            shards[f"@{int(float(lat)//5)},{int(float(lon)//5)}"].append(fields)
            names = {name, ascii_name, *(s for s in aliases.split(",") if any("А" <= c <= "я" for c in s))}
            by_prefix = defaultdict(list)
            for alias in sorted(names):
                key = normalize(alias)
                if len(key) >= 2:
                    by_prefix[key[:2]].append(alias)
            for prefix, values in by_prefix.items():
                shards[prefix].append("|".join(values)+"\t"+fields)
    with ZipFile(DATA / "data/world_places.zip", "w") as archive:
        for key in sorted(shards):
            archive.writestr(ZipInfo(key), "\n".join(shards[key]).encode(), compress_type=ZIP_DEFLATED)
    (ROOT / "apps/web/src/orbitCountries.json").write_text(
        json.dumps(countries, ensure_ascii=False, indent=2)+"\n", "utf8")
    landmarks()
    print(count, "places,", len(countries), "countries and territories")


if __name__ == "__main__":
    build()
