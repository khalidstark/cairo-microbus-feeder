# Open data availability for Cairo (checked 2026-11-29)

Method: HDX CKAN API (data.humdata.org/api/3/action/package_show) metadata via curl, HTTP HEAD requests for size, and for two files a full download under 100 MB to inspect contents. "Opened" = I read the metadata or file; "HEAD" = I only got headers.

## Summary table

| Dataset | Exists for Egypt/Cairo now? | Licence | Size | Verified how |
|---|---|---|---|---|
| Meta High Resolution Population Density (HRSL), Egypt | YES, vintage 2020 (HDX modified 2022-08-26) | CC BY | GeoTIFF zip 29,743,432 B (29.7 MB); CSV zip 54,542,627 B | API metadata opened; HEAD on GeoTIFF = HTTP 200, Content-Length 29743432, Last-Modified 26 Aug 2022 |
| Meta Relative Wealth Index | NO Egypt coverage found | HDX "Other" (CC BY-NC 4.0 per Meta; not verified) | 85,228,908 B (all 93 countries) | Full file downloaded and scanned: 0 rows in Cairo bbox (lat 29.8-30.25, lon 31.0-31.7); 230 rows in a wide Egypt bbox (likely Sudan/Libya/KSA edge points). Turkey, Ukraine, Georgia etc. are present, Egypt is not in the country list |
| Meta Movement Range Maps | YES but discontinued: EGY rows 2021-01-01 to 2022-05-22 (156,131 rows, GADM polygons) | CC BY | zip 73,054,975 B (600 MB unzipped) | Downloaded, scanned. Metrics are relative change in tiles visited and single-tile ratio, not OD flows |
| Meta Movement Distribution | Dataset exists, updated 2026-11-29; Egypt coverage NOT checked | CC BY | each file 61-195 MB | API metadata only; files over 100 MB not downloaded |
| Kontur Population, Egypt | YES | CC BY | kontur_population_EG_20231101.gpkg.gz 6,761,524 B | HDX API + HEAD HTTP 200, Last-Modified 31 Oct 2023 |
| Kontur Boundaries, Egypt | YES | ODbL | 75,661 B (20230628) | HDX API |
| HOT/OSM Egypt export | YES, refreshed 2026-11-16 | ODbL | buildings GeoParquet 55,219,589 B; roads GeoParquet 286,027,341 B (over 100 MB, not fetched) | HDX API metadata |
| Overture Maps (buildings, places) | YES, global; Egypt not separately sized | ODbL/CDLA mix per theme (not verified) | per-bbox extract | S3 listing and STAC catalog opened |
| Mapillary, Cairo | NOT VERIFIED | n/a | n/a | Search found no Cairo coverage statistic. API needs a token, not tried |
| TfC (Transport for Cairo) open data / GTFS | EXISTS, dated; NC licence | CC BY-NC (SA) varies by source | NOT FOUND | MobilityData catalog snippet only; see below |
| Uber Movement (Cairo) | NOT FOUND | | | Search returned nothing on Movement for Cairo |
| WhereIsMyTransport, Swvl, Careem datasets | NOT FOUND as open data | | | Not searched beyond the TfC lead |

## Details

### Meta HRSL Egypt
- HDX dataset id: highresolutionpopulationdensitymaps-egy. Page: https://data.humdata.org/dataset/highresolutionpopulationdensitymaps-egy
- Files (all 2020 vintage): egy_general_2020_geotiff.zip https://data.humdata.org/dataset/e5987778-99d2-4243-9cca-2b32f539df86/resource/6fe9955c-5fec-4b6d-8102-5129d1aada3f/download/egy_general_2020_geotiff.zip (29.7 MB); egy_general_2020_csv.zip (54.5 MB); also men/women/youth/children_under_five/elderly_60_plus/women_15_49 variants (each 29.7-55.1 MB).
- Meta says 30 m resolution (SECONDARY, https://ai.meta.com/ai-for-good/datasets/high-resolution-population-density-maps/). Note: the vintage is 2020, not a current release; India got a 2025 release, so check Meta's page for a newer Egypt vintage.
- Alternatives on HDX: WorldPop Egypt 1 km density, 2018-2020, 1.27 MB GeoTIFF (HDX worldpop-population-density-for-egypt, licence "Other").

### Relative Wealth Index
- Meta's page says RWI is built from satellite imagery and Facebook connectivity data at 2.4 km grid (SECONDARY, https://research.facebook.com/blog/2022/1/microestimates-of-wealth-for-all-low-and-middle-income-countries/).
- HDX dataset relative-wealth-index lists per-country CSVs for non-MENA countries plus the 93-country file (latest HDX modification 2026-05-11). I found no Egypt country CSV and the combined file has no Cairo points. Treat Egypt RWI as unavailable. Substitute: CAPMAS income/census data (not searched), Kontur population density, or OSM building/POI density as a wealth proxy.

### Overture Maps
- Latest release folder seen in the public bucket listing: release/2026-11-18.0 (also release/2026-10-21.0). Listing command used: https://overturemaps-us-west-2.s3.amazonaws.com/?list-type=2&prefix=release/&delimiter=/
- Path pattern (SECONDARY from docs, https://docs.overturemaps.org/guides/buildings): s3://overturemaps-us-west-2/release/<version>/theme=buildings/type=building/* and theme=places/type=place/*. Python CLI: `overturemaps download --bbox=... -f geoparquet --type=building`. Catalog: https://stac.overturemaps.org/catalog.json (opened, HTTP 200).
- Egypt-specific completeness, row counts: NOT FOUND. Docs: https://docs.overturemaps.org/getting-data/

### HOT/OSM Egypt
- Buildings https://production-raw-data-api.s3.amazonaws.com/ISO3/EGY/_layers/osm/buildings.parquet (55.2 MB); GeoPackage zip 51.1 MB; PMTiles 19.4 MB; roads GeoParquet 286 MB (over limit, not downloaded). Licence ODbL. Dataset date 2026-11-15. HDX notes "Coverage reflects where volunteer mappers have been active."
- OSM wiki says large areas of Egypt are poorly mapped (SECONDARY snippet); Cairo likely better but not quantified.

### Kontur
- Population (H3 hexagons, 400 m) https://geodata-eu-central-1-kontur-public.s3.amazonaws.com/kontur_datasets/kontur_population_EG_20231101.gpkg.gz (6.76 MB, HEAD verified). Resolution "400 m H3" is from my background knowledge, not verified here.

### Transport for Cairo / microbus data
- TfC data portal https://data.transportforcairo.com/ returned HTTP 200 (61 KB landing page, not parsed). The documents/41/download URL from MobilityData returned HTTP 404 today, so the old GTFS link is dead.
- MobilityData feeds https://mobilitydatabase.org/feeds/gtfs/mdb-1825 and https://mobilitydatabase.org/feeds/mdb-3355: Cairo GTFS incl. CTA plus private/cooperative paratransit, service dates 1 Jan 2021 to 1 Jun 2022, licence listed CC-BY-NC-SA-2.0 (SECONDARY, snippet). Not opened.
- TfC data lab terms: research must be non-profit and shared under CC BY-NC or other open licence (SECONDARY, https://transportforcairo.com/?p=1751). Hackathon use is probably fine if non-commercial; confirm.
- TfC OD survey dataset 2021-2024 (22,000+ trips) is referenced by the TfC blog (SOURCED, see lit_cairo_od_trips.md) but its download URL was not found.
- Cairo metro GTFS on GitHub: https://www.github.com/moh-salah/Metro-GTFS (CC BY-NC 4.0 per snippet; not opened).
- Swvl, Careem, WhereIsMyTransport, Uber Movement: no open Cairo dataset found. Uber and Careem news results only (2018 court case); Movement for Cairo NOT FOUND.

## Practical recommendation
1. Population: Meta HRSL 2020 GeoTIFF (29.7 MB) plus Kontur hexes.
2. POIs/buildings: Overture bbox pull and HOT buildings parquet.
3. Microbus stops/routes: TfC portal (check live), else OSM.
4. Do not rely on RWI or Movement Range for current Cairo footfall.
