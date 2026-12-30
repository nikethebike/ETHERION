# GeoNames

The local `places.zip` index is derived from [GeoNames](https://www.geonames.org/), licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Country dumps, alternate names and administrative divisions were retrieved from the [GeoNames export](https://download.geonames.org/export/dump/) on 28 December 2026 for AM, AZ, BY, GE, KG, KZ, MD, RU, TJ, TM, UA and UZ.

`scripts/build_orbit_places.py` selects populated places, excluding historical, abandoned, destroyed, subdivision and farm records. It groups normalized names by prefix, joins region names and retains coordinates and population for ranking. It uses cached input files in `.cache/orbit-data/` when available. Run with the project's Python environment to regenerate the archive. Country and region labels reflect the source data.

The global gazetteer uses [cities500.zip](https://download.geonames.org/export/dump/cities500.zip), [countryInfo.txt](https://download.geonames.org/export/dump/countryInfo.txt) and administrative division names from GeoNames (CC BY 4.0). Run `python scripts/build_world_places.py` from the repository root after building the regional index. It produces `world_places.zip` (prefix and geographic cell indexes), `apps/web/src/orbitCountries.json` (country metadata with approximate map centers) and `apps/web/src/orbitLandmarks.json` (17 pinned GeoNames IDs). The global index includes principal and ASCII names and selected Cyrillic aliases. It excludes historical places, abandoned sites, farms and subdivisions. The source does not cover every locality. Population counts are catalogue values without a common reference year.

# UCS Satellite Database

The Union of Concerned Scientists compiled the [UCS Satellite Database](https://www.ucsusa.org/resources/satellite-database). This archive is current to 1 May 2023. It does not reflect subsequent operator or ownership changes.

`ucs_satellites.json` is the [God's Eye View compact dataset](https://github.com/bilawalsidhu/gods-eye-view/blob/main/src/data/local_data/ucs_satellites/ucs_satellites.json), Git blob `33ab8776f0b0b058d8433f212bc3b6cb1714f858`. It includes 3,564 records and omits Starlink. The source metadata and acknowledgements are preserved. See the [God's Eye View notice](../../../../apps/web/public/assets/space/GEV-LICENSE.txt).
