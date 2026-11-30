# Data sources (real data only; nothing synthetic). Fetched 2026-11-29 unless noted.

Raw data is git-ignored (`data/raw/`); fetch/derive scripts and small processed outputs are committed.

| # | Dataset | URL | Licence | Rows / size | Script | Use |
|---|---|---|---|---|---|---|
| 1 | Merged multimodal GTFS (sibling project `cairo-microbus-map`): Transport for Cairo (TfC) survey 2018-19, World Bank sponsored, plus 83 OSM metro stations | https://github.com/transportforcairo/GCR-Transit-Data ; built by `/Users/khalid/projects/cairo-microbus-map/data/processed/cairo_multimodal_gtfs.zip` | CC BY 4.0 (TfC, attribution required: "This data was created by Transport for Cairo 'TfC' under the 'Public Transit in the GCR - Mapping Central and Inner Cairo' project sponsored by the World Bank."); OSM part ODbL | 605 routes, 2,305 stops, 9,816 trips, 222,970 stop_times, 9,864 frequency windows | copied to `data/raw/gtfs` | Interchange throughput proxy, direct-service test |
| 2 | **TfC Origin-Destination survey lines 2021-2024** (WFS layer `geonode:trip_lines`) | https://data.transportforcairo.com/geoserver/ows (GetFeature, typeName=geonode:trip_lines) | CC BY-NC 4.0 per TfC portal (non-profit use; attribution required) | **22,220 trips** (survey dates 2021-02-03 to 2024-11-06); fields mode, purpose, income, gender, age; 11.7 MB | `01_fetch_tfc.py` | Gravity decay + attraction-weight MLE, spatial CV, trip-length validation |
| 3 | TfC Population & Employment H3 hexagons (CAPMAS 2018 population, jobs captured by TfC 2019) | same WFS, `geonode:cairo_population__employment_access___hexagons` | CC BY-NC 4.0 | 1,525 hexagons, 16.6 M residents, 5.59 M jobs | `01_fetch_tfc.py` | Jobs attraction (allocated to 250 m cells) |
| 4 | TfC passenger-flow layer | same WFS, `geonode:passenger_flow_mpp` | CC BY-NC 4.0 | 2.6 MB (downloaded, used only as context) | `01_fetch_tfc.py` | not used in model |
| 5 | OSM Egypt extract (Geofabrik, 2026-11-29) -> attractors (universities, hospitals, malls, markets, government, offices, schools, major worship, tourism, industrial, banks, supermarkets, stadiums) | https://download.geofabrik.de/africa/egypt-latest.osm.pbf (179 MB; shared from sibling project) | ODbL | 5,734 attractor objects in bbox | `02_extract_osm.py` | POI attraction |
| 6 | WorldPop Egypt constrained 100 m 2020 | https://data.worldpop.org/GIS/Population/Global_2000_2020_Constrained/2020/BSGM/EGY/egy_ppp_2020_constrained.tif | CC BY 4.0 | 20.94 M people in bbox, 175,725 non-zero 100 m cells -> 27,122 250 m cells | `04_grid.py` | Population (production/attraction) |
| 7 | OSM pedestrian network (sibling project, Geofabrik) | as 5 | ODbL | 1,702,356 nodes, 1,916,699 edges | `walknet.py` | Walking distance, circuity (median 1.32, n=2,168 sampled pairs) |
| 8 | TomTom Routing API, car with traffic + pedestrian, departAt Monday 2026-11-30 08:00 / 14:00 | https://api.tomtom.com/routing/1/calculateRoute | TomTom developer terms; key read at runtime from a local .env, never printed or committed; cached in `data/raw/tomtom_cache`; call log `data/raw/tomtom_calls.log` | see `outputs/tomtom_pairs.csv` | `09_tomtom_pairs.py` | X-to-Y mode comparison |
| 9 | Unit-cost assumptions (sibling project `assumptions.json`, each key sourced or FLAGGED there) | `/Users/khalid/projects/cairo-lastmile-micromobility/data/assumptions.json` | n/a | 34 keys | copied to `data/assumptions_sibling.json` | Economics |
| 10 | Literature evidence notes (CREATS, World Bank, JICA, TfC blog, UC Davis, Paris, UK, Portland) | `docs/research/*.md` | cited per item | n/a | helper research | Calibration priors, validation, benchmarks |

## Verified to exist but not used
Meta HRSL Egypt (30 m, 2020), Kontur population, HOT/OSM buildings, Overture (see `docs/research/lit_open_data_footfall.md`). Meta Relative Wealth Index has **no Egypt coverage** (0 rows in a Cairo box). Movement Range data ends May 2022.

## Not available (be honest)
- No ridership counts, boardings or GPS for microbuses. Interchange volumes are a **proxy** (routes x frequency x assumed load x turnover).
- TfC survey headways are constant all day; peak/off-peak frequency cannot be derived from the GTFS.
- OD survey is a sample with national-road coverage (many long trips); we use only microbus/minibus/bus-family trips with both ends in the urban core.
- OSM POI coverage in Egypt is incomplete; jobs layer (TfC 2019) mitigates for work attraction.
- No field survey was or could be done: capture rate, theft, vehicle life and utilisation are assumptions swept in Monte-Carlo.
- Shared heat product (`/Users/khalid/projects/_shared_data/heat`, built by the sibling cairo-heat-walk project, read-only here): Landsat 8/9 Collection 2 Level 2 surface temperature (USGS, public domain), summer 2021-25 composites at 30 m, modelled building and tree shade. Surface temperature at about 10:30 local, not air or felt temperature; accuracy about 2 C.
- Shared 3D building tiles (`/Users/khalid/projects/_shared_data/tiles/buildings`, 150 MB, not committed): GlobalBuildingAtlas LoD1 (TUM), heights estimated and biased low; display only, not used in any number.
