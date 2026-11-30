# Microbus-to-micromobility feeder zones, Greater Cairo (GIW26, Track 1)

Microbus passengers in Greater Cairo get off at an interchange X and many still need to reach a destination Y that is 1.5-3 km away, a walk of about 27 minutes. This project asks where those interchanges are, where the passengers go next, and whether geofenced e-bike / e-scooter hub zones at X can pay for themselves. It identifies the interchanges from the Transport for Cairo network, calibrates onward demand on a 22,220-trip origin-destination survey, sites hubs with an exact optimisation model, sizes fleets, and tests the business case under uncertainty. Real data only: TfC GTFS and OD survey, WorldPop, OSM, TomTom, Landsat surface temperature. No field survey was done: uncertainty is carried by sensitivity analysis. The answer is mostly negative, and the README says where.

![Explore mode: 59 viable hubs at the default assumptions](docs/img/explore-desktop.jpg)

| | |
|---|---|
| ![Plan mode](docs/img/plan-desktop.jpg) | ![Rebalance mode](docs/img/rebalance-desktop.jpg) |
| **Plan.** The hub set is re-optimised in the browser when a slider moves and checked against the exact MILP. This tab runs on the first demand model (flat capture rate, 5% by default). | **Rebalance.** Replay of one simulated day at the 51 first-model hubs: hub fill, van moves, lost trips per hour, policy comparison. Demand here is simulated. |
| ![3D view](docs/img/view3d-desktop.jpg) | <img src="docs/img/explore-mobile.png" alt="Explore mode on mobile" width="260"> |
| **3D view.** Bulaq Dakrur selected: buildings, hub columns (height = feeder rides per day), arcs to the cells riders go to next. | **Mobile.** Explore mode with the KPI strip on top and controls in a bottom bar. |

![Rebalancing policies on held-out simulated days](rl_rebalance/figs/fig1_kpis.png)

Rebalancing study, simulated demand: service rate, lost trips, cost, van km and net CO2 for five policies in three scenarios, with 95% bootstrap intervals over 30 held-out days. More figures: `rl_rebalance/figs/` and [OD model validation](analysis_v2/od_validation/fig_length_temporal.png).

## Key results

### Headline (v2, after an independent review)

| Demand model | Viable hubs of 994 | 20-hub portfolio, EGP M per month (p5 / p50 / p95) | P(profit) |
|---|---|---|---|
| Wage-based willingness to pay | 1 | -0.19 / -0.10 / -0.01 | 3% |
| Revealed behaviour (the e-bike is assumed to win 8% of riders who already pay for a motorised last leg) | 59 | -0.48 / +0.20 / +1.04 | 75% |
| First model (flat 5% capture) | 51 | -0.19 / +0.15 / +0.70 | 75% |

- **Wage-based willingness to pay says no.** An e-bike last leg costs a median EGP 2.1 per minute saved (2.16 in the output file; EGP 130 per hour) against a wage-based value of time of EGP 7-15 per hour. Only 0.13-0.5% of transit trips would pay.
- **Revealed behaviour says a niche exists.** 6.0% (95% CI 5.5-6.5%) of microbus-family trips in the survey already end with a paid motorised leg, mostly tuktuk, and this share does not rise with income. If an e-bike hub wins 8% of those riders, 59 of 994 hubs are profitable. The 8% is our assumption; it cannot be measured from the data.
- **Break-even share.** 1.6% at the best hub (Bulaq Dakrur), 3.1% median over the top 20.
- **The tuktuk is the real competitor.** It costs EGP 1.0 per minute saved against 2.1 for the e-bike (tuktuk fare assumed). The e-bike is cheaper per minute on 0.2% of trips and faster on 30%.
- **Hubs are not rank-separable.** Under 90% conformal demand intervals no hub is confidently in the top 20; only 3 hubs have a profit lower bound above zero (12 at 80%), and 305 might be profitable. The best hub's rank range is 1-241. Read the output as a shortlist of about 60 candidates with a handful robust, not as a ranking.
- **Heat does not separate hubs either.** Summer surface temperature on the walk the e-bike replaces is 43-46 C at 80% of hubs, a spread of the order of the satellite's error. With an assumed heat response the viable set moves from 59 to 53-72 hubs; this is a labelled sensitivity with no Cairo evidence behind it.
- **First model.** Flat 5% capture: 51 of 994 hubs, break-even fare EGP 15-27 depending on hub. It is superseded in the web app's Explore sliders, which now use the revealed-behaviour model and show 59. It is still behind the Plan tab and the rebalancing study.
- **Verdict: not a citywide business.** A pilot at 3-5 hubs has to measure the share won.

### Siting, planning tool and operations

| Topic | Result |
|---|---|
| Interchanges | 1,177 stop clusters from 602 routes; 1.79 M modelled alightings per day (a proxy, not a count); 994 candidate hubs |
| Demand calibration | Gravity decay beta = 0.153 per km, fitted on 6,216 survey trips; spatial 5-fold CV betas 0.146-0.162 |
| Hub siting (exact MILP, v2) | At an EGP 10 M budget: 50 hubs, EGP 240 k per month, vs 237 k greedy by demand, 125 k greedy by throughput, -597 k random. Beyond EGP 20 M the MILP stops at 59 hubs while greedy rules lose money |
| Robust siting | Maximising the 90% lower-bound profit buys only 3 hubs (EGP 45 k nominal, 5.5 k guaranteed) |
| Docked design | A design with docks at both ends is never profitable at base; the recommended design is a hub at X with free-floating drop-off |
| Instant re-solve (Plan tab) | About 1 ms in the browser; mean gap to the exact MILP 0.06-0.30% over 407 solved scenarios. Shortlisting is not what makes it fast: plain greedy is already quick at this size and no worse on quality |
| Rebalancing, simulated demand | Service rate 84% with no rebalancing, 95-98% with any policy; daily cost roughly halved. A rolling-horizon LP is cheapest in all three scenarios. 1-2 vans are enough |
| Reinforcement learning | Did not beat the operations-research policy. Paired cost, RL minus OR: +329 EGP per day [164, 504] on normal days, +1,068 [855, 1,283] under an unseen hub outage |
| Real-data check (Citi Bike NYC, Jan 2024) | Same ordering on real trips: OR USD 3,223 per day vs RL 13,351. RL also lost to a simple tuned threshold rule there |

Negative and weak results, stated plainly:

- The RL policy is not an independent result. It starts by imitating the OR policy and stays behind its teacher. Pure PPO from scratch did not find a useful policy in the time budget (88.7% service, against 84.1% with no rebalancing and 96.7% for OR). The adaptive grouping taken from the HAGAS paper made no measurable difference.
- The OD model fails the survey's trip-length shares in 6 of 7 distance bands (1.5-3 km: 14.2% in the survey vs 11.2% in the model). 58% of model flow is on origin-destination pairs the survey never observed.
- Without the OD calibration, demand can be off by -56% to +105% and the number of viable hubs by 3x.
- CLIPPER-style shortlisting gave a 2.5-5x wall-clock gain at scale, not the 13.6-28.9x of the paper it follows.
- Under the CO2 assumptions every policy saves CO2, but rebalancing with diesel vans reduces the net saving.

## Data sources

Full table with URLs, row counts and scripts: [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md). Fetched 2026-11-29 unless noted.

| Source | What it is | Licence / date |
|---|---|---|
| Merged multimodal GTFS from the sibling `cairo-microbus-map` project | Transport for Cairo network (605 routes, 2,305 stops after adding 83 OSM metro stations); interchange throughput proxy | CC BY 4.0 (TfC, World Bank sponsored), OSM part ODbL; survey 2018-19 |
| TfC origin-destination survey | 22,220 trips with mode chains, purpose, income; demand calibration, revealed paid last legs, trip-level counterfactual (13,729 trips in the urban core) | **CC BY-NC 4.0**; survey dates 2021-02-03 to 2024-11-06 |
| TfC population and employment hexagons | 1,525 H3 hexagons, 16.6 M residents, 5.59 M jobs | CC BY-NC 4.0; CAPMAS 2018 population, jobs 2019 |
| OpenStreetMap (Geofabrik extract) | 5,734 attractor objects (universities, hospitals, malls and others); pedestrian network (1.7 M nodes) | ODbL; 2026-11-29 |
| WorldPop Egypt constrained 100 m | Population, 20.94 M people in the study box | CC BY 4.0; 2020 |
| TomTom Routing API | Car (with traffic) and pedestrian times; about 580 calls | TomTom developer terms; cached, not committed |
| Unit-cost assumptions from the sibling `cairo-lastmile-micromobility` project | 34 cost and operations inputs, each sourced or flagged | n/a |
| Shared heat product | Landsat 8/9 surface temperature, summer 2021-25, 30 m, about 10:30 local; modelled shade | USGS, public domain |
| Shared functional population units | 7,276 units; population-layer sensitivity and the app's population toggle | from `_shared_data/population` |
| GlobalBuildingAtlas LoD1 (TUM) | Building tiles for the 3D view; display only, used in no number | not committed |
| Citi Bike NYC system data | 1,888,085 trips, January 2024; real-data benchmark for the rebalancing code. Only aggregated counts are redistributed | Citi Bike Data Use Policy |

What is not real, or is assumed:

- **Rebalancing demand is simulated.** There are no Cairo micromobility trip records. Every demand number in the rebalancing study comes from the project's gravity model plus an assumed commuter-peak shape. The results compare policies inside that model; they are not forecasts of service levels.
- **The share of paid last-leg riders an e-bike wins (w) is an assumed prior** (2 / 8 / 30%). It is the top driver of profit and the data cannot identify it.
- **Interchange volumes are a proxy** (routes x frequency x assumed load factor 0.7 x assumed turnover 2.0). There are no ridership counts, boardings or GPS for microbuses.
- **The network is a 2018-19 survey** with one headway per route for the whole day; peak and off-peak frequency cannot be derived. The peak-hour share of rides (12%) is assumed.
- **The survey records whole trips, not the last leg.** Egress-leg length is not recorded. Interview time is not trip time. 48% of core microbus trips did not answer the income question; income is imputed.
- **Unit costs, theft, vehicle life and utilisation are flagged assumptions**, swept in the Monte-Carlo. The base fare comes from a 2022 Rabbit price.
- **Tuktuk fare, taxi fare cards and e-bike speed are assumed** or from secondary web sources.
- **Heat is surface temperature at about 10:30**, not air or felt temperature, accurate to about 2 C. No heat effect enters any base number.
- **Building heights in the 3D view are estimated and biased low.** Display only.
- **The Citi Bike benchmark assumes** dock capacity, initial fleet, van mechanics and costs. It says nothing about Cairo demand.
- **The 60k-candidate scaling test** uses tiled copies of the real instance, not new geography.
- Nothing was validated in the field.

## Method in brief

1. **Interchanges** ([docs/OR_MODEL.md](docs/OR_MODEL.md) section 1). Stops are clustered at 150 m (DBSCAN). Alightings per cluster are modelled from route frequencies and vehicle capacities.
2. **Demand** (section 2). A doubly-constrained gravity model sends alighters to 250 m cells. Decay and attraction weights (jobs, population, POIs) are fitted by maximum likelihood on the OD survey, with spatial cross-validation. Flows to cells already served directly by a route at X are removed. The band is 1.5-3 km of network distance.
3. **Trip-level counterfactual** (Kigali method, [docs/BUSINESS_MODEL.md](docs/BUSINESS_MODEL.md)). Each of 13,729 surveyed trips is routed with RAPTOR on the TfC feed and compared with an e-bike last leg from a hub, a tuktuk and a taxi. The output is the price of fast access in EGP per minute saved.
4. **Siting** (section 3). An exact MILP (HiGHS) under a capex budget, compared with greedy and random baselines, plus a robust variant on the conformal lower bound.
5. **Fleet** (section 4). Each hub is an Erlang-B loss system with a 10% blocking target and a utilisation cap.
6. **Uncertainty** (sections 5 and 6). Monte-Carlo over 17 inputs (1,500 draws in v2). Spatial-block conformal intervals on demand: a factor of x/÷3.2 at 90%, with held-out coverage 95.5% on average and 87% in the worst fold. An ablation shows what happens without the OD calibration.
7. **Validation of the OD model** (`analysis_v2/od_validation/`). Trip-length bands, common part of commuters (0.37 at 2 km blocks against a ceiling of 0.46), a hurdle model for zero pairs (no gain), spatial regimes (no out-of-sample gain, so one global beta is kept).
8. **Instant re-solve** ([docs/CLIPPER.md](docs/CLIPPER.md)). A greedy solver with shortlisting and swap polish runs in the browser; HiGHS compiled to WebAssembly gives a live exact check.
9. **Rebalancing** ([docs/REBALANCING.md](docs/REBALANCING.md), math in [docs/OR_MODEL_REBALANCING.md](docs/OR_MODEL_REBALANCING.md)). A simulator with batteries and vans; four baselines (none, tuned threshold, rolling min-cost flow, rolling-horizon LP); a HAGAS-style multi-agent PPO with an imitation warm start. Evaluation on 30 held-out days per scenario (normal, demand surge, hub outage) with paired bootstrap intervals. The study runs on the 51 first-model hubs and was not re-run on the 59; 50 of the 51 are in both sets.
10. **Real-data benchmark** ([docs/REBALANCING_REAL.md](docs/REBALANCING_REAL.md)). The same code on Citi Bike trips, trained on 1-24 January and tested on 25-31 January 2024.
11. **Heat** (section 6 of OR_MODEL). Surface temperature and shade are sampled along 60,136 hub-to-destination walks. Only 6 of the 59 viable hubs are in the hottest quarter of walks.

Literature notes are in `docs/research/`, references in [docs/REFERENCES.md](docs/REFERENCES.md).

## Business model and verdict

Detail: [docs/BUSINESS_MODEL.md](docs/BUSINESS_MODEL.md). Pitch and 10-minute video storyboard: [docs/PITCH.md](docs/PITCH.md).

- **Unit economics (base, flagged).** Fixed cost EGP 2,605 per vehicle-month. Fare about EGP 19-20 per ride, contribution about EGP 17. Break-even about 4.6-5.1 rides per vehicle per day. The tuktuk comparison suggests the realised fare may have to be nearer EGP 14-16, which pushes break-even above 6 rides per vehicle per day.
- **Revenue routes, ranked.** Campus and compound contracts on private land first; then a bundle with a microbus cooperative or app (no Egyptian precedent found); then a governorate partnership; then a premium subscription (the survey has too few high-income respondents to size it). Advertising: zero.
- **Regulation.** A Cairo ban on electric scooters on streets was reported in the press in October-November 2025. E-bikes were not named in any source opened. The pilot is therefore e-bike-first on private or campus land. The ban is the largest risk outside the model.
- **Verdict.** Not a citywide business. It is viable at a handful of interchanges only if the e-bike wins at least about 3% of paid last-leg riders, and no existing data can tell us whether it would. Willingness to pay measured against wages is too low; what people already pay for tuktuks is the only evidence in favour.
- **Pilot that would prove or kill it.** 3-5 hubs, 12 weeks, e-bikes, private land. Sites: Bulaq Dakrur, Cairo University Metro, Bab Al Karim Mosque - Nahya, Haram Talbeya Bus Station, Abou Wafya Bridge. Measure the share won directly. Stop if rides stay under 3 per vehicle per day after week 6; scale at 6 or more with a realised fare of at least EGP 16. Cost about EGP 1.5 M capex plus EGP 0.3 M for 12 weeks (flagged).

## How to run

### Web app

```
ln -s /Users/khalid/projects/_shared_data/tiles/buildings web/tiles3d   # once, for 3D buildings (see below)
cd web && python3 -m http.server 8765      # then open http://localhost:8765 (pick another port if 8765 is taken)
```

MapLibre + deck.gl, dark and light, desktop and mobile. Three modes:

- **Explore**: assumption sliders and zone cards. The sliders use the revealed-behaviour model; the main one is "Riders won from tuktuk and taxi", 8% by default, and the app shows 59 viable hubs, matching the docs.
- **Plan**: instant hub re-solve with an exact-MILP check. First model (flat capture rate, 5% by default).
- **Rebalance**: replay of a simulated day. First model, 51 hubs.

Layer box, top right: population units, **Surface heat** (Landsat land-surface temperature, summer median, about 10:30; surface, not air or felt temperature; rings mark hubs whose walks are in the hottest quarter), **3D view** and **Orbit** (slow camera rotation for video; any drag or scroll stops it).

URL parameters for recording: `?view=3d&orbit=1`, `?mode=plan`, `?mode=rebalance` (or `rebal`), `?heat=1`, `?theme=light|dark`, `#z=<hub id>` (for example `#z=3` for Bulaq Dakrur).

### 3D buildings (one symlink, not committed)

The 3D view extrudes buildings from shared vector tiles (GlobalBuildingAtlas LoD1, 150 MB, z12-14). They are not in the repository. `web/tiles3d` is a git-ignored symlink to `/Users/khalid/projects/_shared_data/tiles/buildings`; create it once with the `ln -s` line above. Without the link the 3D view still works (hub columns, arcs, orbit), only without buildings. Building heights are estimated and biased low; they are for display only.

### Pipeline

The outputs are committed, so the app runs without the pipeline. To re-run it you need a `.venv` with `requirements.txt`, raw data in `data/raw` (git-ignored; fetched by the first scripts), and a TomTom key in `/Users/khalid/projects/cairo-traffic/.env` (never committed).

```
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
bash scripts/run_all.sh
```

Then the v2 analysis, from the repo root with `.venv`, in the order given in [analysis_v2/README.md](analysis_v2/README.md):

```
.venv/bin/python analysis_v2/04_revealed_egress.py
.venv/bin/python analysis_v2/02_counterfactual.py        # about 50 min
.venv/bin/python analysis_v2/03_tomtom_car.py            # cached TomTom calls
.venv/bin/python analysis_v2/05_price_of_fast_access.py
.venv/bin/python analysis_v2/05b_tuktuk_vs_ebike.py
.venv/bin/python analysis_v2/06_montecarlo_v2.py revealed
.venv/bin/python analysis_v2/06_montecarlo_v2.py wage
.venv/bin/python analysis_v2/07a_conformal_demand.py
.venv/bin/python analysis_v2/07b_conformal_hubs.py
.venv/bin/python analysis_v2/08_milp_v2.py
.venv/bin/python analysis_v2/09_units_demand.py          # needs _shared_data/population
.venv/bin/python analysis_v2/10_heat_egress.py           # needs _shared_data/heat
.venv/bin/python analysis_v2/11_export_web_v2.py         # after scripts/10_export_web.py
```

Rebalancing study (commands from `docs/REBALANCING.md` section 9):

```
.venv/bin/python rl_rebalance/cairo_instance.py
python3 scripts/rebalance_tune.py; python3 scripts/rebalance_tune_refine.py
python3 scripts/rebalance_train.py 12
python3 scripts/rebalance_eval.py
python3 scripts/rebalance_ablation.py 60; python3 scripts/rebalance_pure_ppo.py; python3 scripts/rebalance_sensitivity.py
python3 scripts/rebalance_figs.py
```

## Repo layout

| Path | What |
|---|---|
| `web/` | The app: `app.js` (Explore), `js/planner.js`, `js/clipper.js`, `js/exact.js` (Plan), `js/rebalance.js` (Rebalance), `js/view3d.js`, `js/modes.js`; `web/data/` app data; `web/screenshots/` older captures, some from before the Explore change |
| `scripts/` | Main pipeline `01_` to `10_`, `run_all.sh`, economics (`econ.py`), CLIPPER benchmarks, rebalancing scripts |
| `analysis_v2/` | v2 analysis: revealed behaviour, counterfactual, price of fast access, Monte-Carlo, conformal, MILP, population units, heat; `od_validation/` |
| `rl_rebalance/` | Simulator, baselines, RL, Cairo instance, Citi Bike instance, `figs/` |
| `outputs/`, `analysis_v2/out/` | Results (JSON, CSV) |
| `data/` | Small processed data and assumptions; `data/raw/` is git-ignored |
| `docs/` | `PITCH.md` problem, results, storyboard. `BUSINESS_MODEL.md` verdict, unit economics, pilot. `OR_MODEL.md` formulations, solve times, ablation, heat (section 6). `CLIPPER.md` instant re-solve. `REBALANCING.md`, `REBALANCING_REAL.md`, `OR_MODEL_REBALANCING.md` OR vs RL rebalancing. `DATA_SOURCES.md`, `REFERENCES.md`, `research/` literature notes. `img/` README images |

## Limitations

- The whole case rests on one number the data cannot give: the share of paid last-leg riders an e-bike wins.
- No field survey, no Cairo e-bike or scooter trip data, no microbus ridership counts.
- The paid-last-leg share is per whole survey trip. We assume an e-bike could serve all of it.
- The gravity model underestimates short trips (see the validation results above) and its hourly profile is flat, while survey times peak at 07-09 and 16-19.
- The transit baseline uses expected waits and constant headways. Microbuses drop passengers anywhere on request, so real access is better than modelled.
- Hub rankings are not statistically separable.
- The app's tabs do not share one demand model: Explore uses the revealed-behaviour model (59 hubs), Plan and Rebalance still use the first model (51 hubs).
- Rebalancing: simulated demand, drop-offs aggregated to the nearest hub, fractional van loads without routing, no multi-day dynamics, one training seed per RL variant, small compute budget.
- Regulation is from press reports only. Helmet and age rules are unconfirmed.
- Capex is priced in USD and the pound moved about 15% in 2026.

## Data credits and licences

- Transport for Cairo (TfC): "This data was created by Transport for Cairo 'TfC' under the 'Public Transit in the GCR - Mapping Central and Inner Cairo' project sponsored by the World Bank." (GTFS, CC BY 4.0).
- **The TfC origin-destination survey 2021-24 and the TfC population / employment hexagons are CC BY-NC 4.0: non-commercial use, attribution required.** They are used here non-commercially. A commercial product built on them needs a licence from TfC.
- OpenStreetMap contributors (ODbL), via Geofabrik. WorldPop (CC BY 4.0).
- TomTom Routing API (developer terms; raw responses are not committed).
- Landsat 8/9 surface temperature (USGS, public domain) through the shared heat product. GlobalBuildingAtlas LoD1 (TUM) building tiles.
- Citi Bike system data under the Citi Bike Data Use Policy; only aggregated counts are in the repository. Check the current policy before redistributing.
- Literature: [docs/REFERENCES.md](docs/REFERENCES.md).
