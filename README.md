# Microbus-to-micromobility feeder zones, Greater Cairo (GIW26, Track 1)

Where do microbus passengers get off at an interchange X, where do they need to go 1.5-3 km away (Y), and can geofenced e-bike/e-scooter hub zones at X pay? Real data only: TfC GTFS and 22,220-trip OD survey, WorldPop, OSM, TomTom. No field survey: uncertainty is carried by sensitivity analysis.

- `docs/PITCH.md` problem, results, 10-minute video storyboard. `docs/OR_MODEL.md` formulations, solve times, ablation. `docs/BUSINESS_MODEL.md` unit economics, verdict, pilot. `docs/DATA_SOURCES.md`, `docs/REFERENCES.md`, `docs/research/` literature notes.
- Pipeline: `bash scripts/run_all.sh` (needs `.venv`, raw data in `data/raw`, TomTom key in `/Users/khalid/projects/cairo-traffic/.env`, never committed). Outputs in `outputs/`, web data in `web/data/`.
- Web app: `cd web && python3 -m http.server 8765` then open http://localhost:8765 (MapLibre + deck.gl, dark/light, mobile).
- Headline (corrected after an independent review): at base fare 51 of 994 candidate hubs are profitable, break-even fare EGP 15-27 depending on hub, 20-hub portfolio profit EGP -0.19 / +0.15 / +0.70 M per month (p5/p50/p95). See docs.
