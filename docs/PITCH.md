# Pitch: Microbus-to-micromobility feeder zones (GIW26, Track 1 Urban Mobility)

## Problem
Microbuses and minibuses carried about 56% of public-transport trips in Greater Cairo (CREATS 2001, World Bank 2006 Table 3). Passengers alight at an interchange X, and many then need a destination Y 1.5-3 km away: a 27 min walk (TomTom pedestrian median, 42 real pairs) and too short for another microbus wait or an EGP 50 ride-hail. Where are those X, which Y, and can a geofenced e-bike zone pay?

## Data (all real, logged in `docs/DATA_SOURCES.md`)
Transport for Cairo GTFS (602 survey routes, 1,177 stop clusters); **22,220 TfC OD survey trips 2021-24** (6,216 used); TfC jobs (5.59 M) and population hexagons; WorldPop 20.9 M; OSM attractors (5,734); OSM pedestrian graph (1.7 M nodes); TomTom Routing (126 calls). Not available: boardings counts, egress-leg distances, e-scooter ridership in Cairo.

## Method
1. **X nodes**: throughput proxy = routes x frequency x capacity x load factor 0.7 x turnover 2.0 (assumed), alighting by uniform-OD rule. Rank 1 Giza Bridge-Cairo University, 27.7k alightings/day.
2. **Y flows**: doubly-constrained gravity, tidal attraction (AM jobs, PM homes), decay beta = 0.153/km fitted by maximum likelihood on the real OD survey with spatial cross-validation (held-out NLL 7.35 vs 9.03 for uniform), band 1.5-3 km network, minus destinations served by a direct route.
3. **Siting**: exact MILP (HiGHS, gap <= 1e-4, seconds) versus baselines. Docked-both-ends design never pays; hub-at-X with free-floating drop-off does at the right price.
4. **Fleet and rebalancing**: Erlang-B at 10% peak blocking, utilisation cap, min-cost flow, vans.
5. **Uncertainty**: 1,200-draw Monte-Carlo over 13 inputs; ablation without OD calibration.

## Results (with ranges)
- Onward-band demand: 5.5% of alighting flow (survey says 14% of microbus-family trips are 1.5-3 km, so this is likely conservative).
- **Base fare (~EGP 20): 0 of 757 hubs profitable.** Break-even fare of the best hubs: EGP 22 (Bulaq Dakrur, Giza Bridge-Cairo University, Helwan Metro Bus); median top-200: EGP 29.
- **Premium fare x1.6 (~EGP 32): 120 hubs viable**, EGP 1.5 M/month, capex EGP 33 M, 1,177 vehicles.
- 20-hub portfolio profit EGP -2.0 / +0.3 / +3.3 M per month (p5/p50/p95); P(profit) 9% at fare <= 1.0x, 92% at fare >= 1.5x.
- Without OD calibration, demand is overstated ~1.8-2.1x and half the sites change.
- Willingness to pay is the weak link: 17 minutes saved is worth about EGP 10 at average wages.

## Business model
Campus/compound contracts and microbus-app bundles lift realised revenue per vehicle; e-bike-first on private land because Cairo's governor reportedly banned e-scooters on streets (Ahram, Nov 2025). Pilot: 3-5 hubs, 12 weeks, kill if < 3 rides/vehicle/day, scale if >= 6 at >= EGP 22.

## 10-minute video storyboard
| Time | Scene | Visual |
|---|---|---|
| 0:00-0:45 | Hook: you step off the microbus at Giza Bridge, the campus is 2.5 km away; 27 min walk | Map fly-in, TomTom walk vs scooter numbers |
| 0:45-2:00 | The network: 602 routes, 1,177 interchanges, glowing nodes by throughput | App main view, ranked list, clarify proxy assumption |
| 2:00-3:30 | Where do they go? Click Bulaq Dakrur: animated arcs to 1.5-3 km destinations, rings, direct-service exclusion | Arcs, hover tooltips |
| 3:30-5:00 | Evidence: OD survey calibration, beta 0.153, spatial CV, validation under-predicts short trips, ablation shows 2x overstatement | Evidence drawer, ablation table |
| 5:00-6:30 | Siting and fleet: MILP vs baselines, Erlang fleet, docked design fails, hub design | KPI strip, budget sweep |
| 6:30-8:00 | Economics: break-even slider live; base fare loses everywhere, EGP 22 breaks even at the best hubs; Monte-Carlo range and what drives it | Sliders, break-even chart |
| 8:00-9:00 | Challenge: egress demand inferred, capture unknown, ban, WTP | Honest list |
| 9:00-10:00 | Pilot: 4 hubs, e-bikes on campus land, kill/scale rules; interdisciplinary team (transport, OR, economics, policy, UX) | Pilot highlight, closing |
