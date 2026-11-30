# Microbus-to-micromobility feeder zones, Greater Cairo (GIW26, Track 1)

Where do microbus passengers get off at an interchange X, where do they need to go 1.5-3 km away (Y), and can geofenced e-bike/e-scooter hub zones at X pay? Real data only: TfC GTFS and 22,220-trip OD survey, WorldPop, OSM, TomTom, Landsat surface temperature. No field survey: uncertainty is carried by sensitivity analysis.

- `docs/PITCH.md` problem, results, 10-minute video storyboard. `docs/BUSINESS_MODEL.md` verdict, unit economics, pilot. `docs/OR_MODEL.md` formulations, solve times, ablation, heat (section 6). `docs/CLIPPER.md` instant re-solve. `docs/REBALANCING.md`, `docs/REBALANCING_REAL.md` OR vs RL rebalancing. `docs/DATA_SOURCES.md`, `docs/REFERENCES.md`, `docs/research/` literature notes.
- Pipeline: `bash scripts/run_all.sh` (needs `.venv`, raw data in `data/raw`, TomTom key in `/Users/khalid/projects/cairo-traffic/.env`, never committed), then `analysis_v2/` (order in `analysis_v2/README.md`). Outputs in `outputs/` and `analysis_v2/out/`, web data in `web/data/`.

## Headline (v2, after an independent review)
- Wage-based willingness to pay: 1 of 994 candidate hubs is profitable; 20-hub portfolio EGP -0.19 / -0.10 / -0.01 M per month (p5 / p50 / p95), P(profit) 3%.
- Revealed behaviour (6.0% of microbus trips already end with a paid motorised leg; the e-bike is assumed to win 8% of them): 59 of 994 hubs profitable, portfolio EGP -0.48 / +0.20 / +1.04 M per month, P(profit) 75%. Break-even share 1.6% at the best hub, 3.1% median over the top 20.
- First model (flat 5% capture; superseded in the web app's Explore sliders, which now use the revealed-behaviour model and show 59; still behind the Plan tab and the rebalancing study): 51 of 994, portfolio EGP -0.19 / +0.15 / +0.70 M, break-even fare EGP 15-27 depending on hub.
- Hubs are not rank-separable; heat does not separate them either (summer surface temperature on the replaced walk is 43-46 C at 80% of hubs). Verdict: not a citywide business; a pilot at 3-5 hubs has to measure the share won.

## Web app
```
cd web && python3 -m http.server 8765      # then open http://localhost:8765 (pick another port if 8765 is taken)
```
MapLibre + deck.gl, dark and light, desktop and mobile. Three modes: **Explore** (assumption sliders, zone cards), **Plan** (instant hub re-solve, exact-MILP check), **Rebalance** (replay of a simulated day). Layer box, top right: population units, **Surface heat** (Landsat land-surface temperature, summer median, about 10:30; surface, not air or felt temperature; rings mark hubs whose walks are in the hottest quarter), **3D view** and **Orbit** (slow camera rotation for video; any drag or scroll stops it). URL parameters for recording: `?view=3d&orbit=1`, `?mode=plan|rebal`, `?heat=1`, `?theme=light|dark`, `#z=<hub id>`.

### 3D buildings (one symlink, not committed)
The 3D view extrudes buildings from shared vector tiles (GlobalBuildingAtlas LoD1, 150 MB, z12-14). They are not in the repository; link them once:
```
ln -s /Users/khalid/projects/_shared_data/tiles/buildings web/tiles3d
```
`web/tiles3d` is git-ignored. Without the link the 3D view still works (hub columns, arcs, orbit), only without buildings. Building heights are estimated and biased low; they are for display only.
