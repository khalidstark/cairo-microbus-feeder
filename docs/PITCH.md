# Pitch: Microbus-to-micromobility feeder zones (GIW26, Track 1 Urban Mobility), v2

## Problem
Microbuses and minibuses carry about 56% of public-transport trips in Greater Cairo (CREATS 2001). Passengers alight at an interchange X and many need a destination Y 1.5-3 km away: a 27 min walk (TomTom, 42 pairs). Where are those X, who would pay for a faster last leg, and can a geofenced e-bike zone cover its costs?

## Data (real datasets; assumed and simulated inputs are listed in `docs/DATA_SOURCES.md`)
TfC GTFS (602 routes, 1,177 interchanges); **22,220 TfC OD survey trips** with mode chains and income (13,729 in the urban core); TfC jobs/population hexagons; OSM; WorldPop; TomTom Routing (about 580 calls); shared functional population units. Not available: boardings, egress-leg lengths, Cairo e-bike trips. Unit costs, the feeder fare and the share of riders won are assumptions; rebalancing demand is simulated.

## Method
1. **Kigali-style counterfactual** (APP_183): every one of 13,729 real survey trips is routed with RAPTOR on the TfC GTFS (access walk, transfers, wait, fare), compared with an e-bike egress from a hub and with taxi (TomTom). Output: the **price of fast access** (EGP per minute saved) and the effect of allowing 1 vs 3 candidate stops (transfer share 81% -> 61%).
2. **Revealed demand**: 6.0% of microbus-family trips already end in a paid motorised leg, independent of income.
3. Gravity demand (beta 0.153, validated and stress-tested: per-band trip lengths, CPC, hurdle model, spatial regimes) and doubly-constrained flows.
4. Exact MILP siting with baselines and a robust variant; Erlang fleet; Monte-Carlo over 17 inputs.
5. **Conformal intervals** (spatial-block, covariate-shift weighted) on demand, profit and rank.

## Results
- Wage-based willingness to pay is too low: the e-bike costs EGP 130 per hour saved at the median against a value of time of EGP 7-15/hour; 0.13-0.5% of transit trips would pay. On that basis the idea does not work (1 viable hub, P(profit) 3%).
- Behaviour says otherwise: 6% of trips already pay for a motorised egress, even the poorest. If an e-bike hub wins 8% of that market, **59 of 994 hubs pay** (51 before), portfolio EGP -0.48 / +0.20 / +1.04 M per month; break-even needs only 1.6-3% at the best hubs.
- The tuktuk is the real competitor: EGP 1.0 per minute saved against 2.1 for the e-bike (tuktuk fare assumed; a metered taxi costs about 0.9 at the official March 2026 tariff).
- Hubs are not rank-separable (no hub confidently top-20; 3 robust at 90%, 12 at 80%), so we recommend a shortlist and a pilot, not a ranking.
- Heat does not change the verdict. The walk the e-bike replaces is hot at every hub (median 30 min, 22 in direct sun; summer surface temperature 43-46 C, Landsat at about 10:30, not felt temperature), so heat cannot separate good hubs from bad ones; with an assumed heat response the viable set moves from 59 to 53-72 hubs (labelled sensitivity, no Cairo evidence).
- Operations (simulated demand, `docs/REBALANCING.md`): on the 51-hub base design, hourly rebalancing lifts service from 84% to 95-98% and roughly halves the daily cost (lost trips plus vans); an OR rolling-horizon LP is cheapest, a HAGAS-style multi-agent RL did not beat it. 1-2 vans are enough.
- Planning tool (`docs/CLIPPER.md`): the hub set re-solves in the browser in about 1 ms and is checked against the exact MILP (mean gap 0.06-0.30%).
- Verdict: **not a citywide business; viable at a handful of interchanges only if the e-bike wins at least about 3% of paid-egress riders, which no data can tell us yet.**

## Business model
Campus/compound contracts and microbus-app bundles first; e-bike-first on private land (street scooter ban reported Nov 2025). Pilot: 3-5 hubs, 12 weeks, measure w directly; kill if < 3 rides/vehicle/day, scale if >= 6 at realised fare >= EGP 16.

## 10-minute video storyboard
| Time | Scene | Visual |
|---|---|---|
| 0:00-0:45 | Hook: step off the microbus, campus 2.5 km away, 27 min walk | Map fly-in, TomTom walk |
| 0:45-2:00 | The network: 602 routes, 1,177 interchanges | App main view |
| 2:00-3:30 | Trip-level counterfactual: one real survey trip, transit vs e-bike vs taxi | Journey legs, price of fast access |
| 3:30-5:00 | Evidence: 6% paid egress, wage WTP vs revealed WTP, tuktuk comparison | Charts |
| 5:00-6:30 | Siting and fleet: MILP vs baselines, robust MILP; instant re-solve; a simulated day of rebalancing | Plan mode, Rebalance mode, 3D view with orbit |
| 6:30-8:00 | Uncertainty: Monte-Carlo, conformal intervals, rank ties, break-even w* | Hub intervals |
| 8:00-9:00 | Honest limits: model fails on short trips, w unidentified, ban; heat is uniform, shade is the lever | Surface-heat layer, list |
| 9:00-10:00 | Pilot and team (transport, OR, economics, policy, UX) | Pilot highlight |
