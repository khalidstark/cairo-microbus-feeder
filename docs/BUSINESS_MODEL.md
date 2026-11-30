# Business model, viability and pilot (v2, rewritten with trip-level Cairo evidence)

FX USD 1 = EGP 53.8. Unit costs still come from the sibling `cairo-lastmile-micromobility` assumptions (mostly FLAGGED). **Nothing here was validated in the field.** What changed in v2: the two weakest inputs, capture rate (was an assumed 1-15%) and willingness to pay (was an assumed EGP 19-20 fare), are now replaced by (a) revealed behaviour in 8,704 real TfC survey trips and (b) a Kigali-style trip-level counterfactual of 13,729 real survey trips routed with the sibling RAPTOR and TomTom. Code and outputs: `analysis_v2/`.

## 1. Verdict (plain)
**The corrected willingness to pay does not rescue the original premise, and it splits the verdict in two.**
- *Wage-based value of time says no.* Price of fast access (APP_183 method; EGP of extra cost per minute saved) of an e-bike egress from a hub vs today's best transit-plus-walk: median **EGP 2.1 per minute (EGP 130/hour)**, 10th-90th percentile 0.9-6.3. Survey incomes (90% of answered trips are under EGP 6,000/month; CAPMAS 2023: 205 working hours/month) give a value of time of EGP 7/hour at 50% of wage (EGP 15/hour at 100%). Only **0.13% (50% wage) to 0.5% (100% wage) of transit trips** would pay. Under this lower bound the model gives 1 viable hub of 994, a 20-hub portfolio profit of EGP -0.19 / -0.10 / -0.01 M per month (p5/p50/p95), P(profit) 3%.
- *Revealed behaviour says a niche exists.* In the TfC survey 6.0% (95% CI 5.5-6.5%) of microbus-family trips end with a paid motorised leg (tuktuk 5.7%, taxi, ride-hail) and 2.0% start with one; this share does **not rise with income** (logit coefficient on log income -0.15, 95% CI -0.30 to +0.04; poorest band 7.5%). Observed taxi/ride-hail takers pay EGP 0.66/min saved, about 2.7 times their full-wage value of time, so wages understate what people pay in Cairo. Under this scenario the best hubs pay: **59 of 994 hubs profitable at base** (51 before; 54 with the new population units), 20-hub portfolio profit **EGP -0.48 / +0.20 / +1.04 M per month** (before: -0.19 / +0.15 / +0.70), P(profit) 75% (before 75%).
- *The e-bike is not the cheapest way to buy speed.* On the same trips and hub stops a tuktuk (assumed EGP 5 + 3/km, 18 km/h; no Cairo fare source found) costs EGP 1.0 per minute saved against 2.1 for the e-bike; the e-bike is cheaper per minute on 0.2% of trips and faster than the tuktuk on 30%. Taxi/ride-hail is cheaper per minute still (EGP 0.77) because it saves 40 minutes on the whole trip. The e-bike therefore has to win share from a cheaper incumbent on comfort, speed and reliability.
- **So viability rests on one number the data cannot give: w, the share of today's paid-egress riders an e-bike hub wins.** Break-even w* is 1.6% at the best hub (Bulaq Dakrur), median 3.1% over the top 20 hubs; only 6% of all candidate hubs break even at our prior w = 8% (tri 2-30%). w is the top Monte-Carlo driver (Spearman 0.40) with utilisation cap 0.48, fare 0.41, vehicle life 0.30. The pilot exists to measure w.
- **Hub rankings are not statistically separable** (section 3): under 90% conformal demand intervals no hub is confidently in the top 20, only 3 hubs have a profit lower bound above zero (12 at 80%), and 305 might be profitable. Say "a shortlist of about 60 candidates, a handful robust", not "the best 51".
- Old fare logic still holds: fares above ~EGP 25 do not help because the price of fast access is already 3x the wage value of time.

## 2. What the new evidence is, and what is still assumed
| Item | Status |
|---|---|
| Paid-egress share 6.0%, paid-access 2.0%, flat in income and trip length | **Verified from real data** (TfC OD survey 2021-24, mode chains, bootstrap CI; conformal block-level 90% interval 0-14%) |
| Median walk 692 m, transfer share 81% (K=1 nearest stop) falling to 61% (K=3 candidate stops), feasible 76% -> 81% | **Computed** from sibling RAPTOR + TfC GTFS (paper: 79% -> 42.6%, same direction, smaller drop because TfC routes are not network-shaped around stops) |
| Car speeds 25.5-28.9 km/h, road circuity 1.47 | **Verified** (450 TomTom calls on real survey O-D, departAt Mon 2026-12-07) |
| Value of time | Wage-based from survey income bands, CAPMAS 2023 205 h/month; the 50% factor is a convention, not a Cairo estimate |
| Taxi fare (UberX card 7.25 + 2.7/km + 0.4/min, min 12; GoByTaxi 2025 10 + 3.5/km) | Secondary/undated web sources |
| Tuktuk fare, e-bike walk-to-bike 2 min, 15 km/h, tuktuk 18 km/h | **Assumed** |
| w (e-bike share of paid egress) | **Assumed prior** tri(2, 8, 30)%, anchored on the tuktuk comparison (e-bike faster on 30% of trips, dearer per minute on 99.8%) |
| Unit costs, theft, life, utilisation | Still FLAGGED (unchanged) |
| Survey income | 48% of core microbus trips did not answer; imputed by drawing from the answered distribution |

## 3. Uncertainty and intervals
- **Conformal (spatial-block, 3 km blocks, 5 spatial folds, covariate-shift weighted):** demand factor x/÷3.2 at 90% (size-stratified; held-out coverage 95.5% mean, minimum fold 87%; the unstratified version reaches 90.2% on average but only 71% in the worst fold, and gives x/÷4.8). 80%: x/÷2.4, coverage 86%. Covariate-shift weights (ESS 88 of 119 blocks) change coverage by about 1 point and were not needed.
- Demand intervals propagated to profit: best hub Bulaq Dakrur EGP +16 k/month (90%: +1.9 k to +59 k), rank range 1-241.
- MILP knapsack on the v2 table: exact (gap 0, < 0.3 s). Budget EGP 10 M: 50 hubs, EGP 240 k/month vs greedy-by-demand 237 k, greedy-by-throughput 125 k, random -597 k. Beyond EGP 20 M greedy rules lose money while the MILP stops at 59 hubs. A robust MILP (maximise the 90% lower-bound profit) buys only 3 hubs (EGP 45 k nominal, 5.5 k guaranteed) and shares 5-50% of hubs with the nominal solution.
- OD model checks (`analysis_v2/od_validation/`): per-band trip-length shares fail the survey CI in 6 of 7 bands (1.5-3 km: 14.2% survey vs 11.2% model; Wasserstein-1 0.60 km vs 0.19 km noise floor); CPC 0.37 at 2 km blocks (ceiling 0.46), 0.68 at 5 km; model mass on unobserved pairs 58%; a hurdle model for zero pairs does not help (held-out CPC 0.356 vs 0.366); the model alighting profile is flat while survey times peak at 07-09 and 16-19. Spatial regimes (core beta 0.137 vs outer 0.164; sparse 0.124, medium 0.186, dense 0.147) add no out-of-sample skill, so one global beta is kept; a 1.0-1.3x multiplier on the 1.5-3 km band is the honest scenario. Shared population units (functional units + hourly attraction) change total band demand by -1% and the viable set by Jaccard 0.77, i.e. the result is not driven by the population layer.

## 4. Unit economics per vehicle-month (EGP, base; `scripts/econ.py`, unchanged)
Fixed per vehicle-month 2,605 (capex 26,900 over 24 months 1,121; theft 224; ops 800; insurance 60; overhead 400). Fare (8 unlock + 1.5/min x ~10 min) x 0.85 = EGP 19-20 (Rabbit 2022 price, FLAGGED update); contribution about EGP 17 after fee, swaps, EGP 2 displaced handling. Break-even about 4.6-5.1 rides/vehicle/day; hub capex EGP 15,000, zone opex EGP 1,500/month. Wage-WTP and tuktuk competition suggest the realised fare may have to be nearer EGP 14-16 than 19-20, which moves break-even utilisation above 6 rides/vehicle/day: the fare was kept at base in the Monte-Carlo (tri 0.8-1.0-1.6) and its Spearman is 0.41.

## 5. Revenue structures that could close the gap (ranked)
1. Campus and compound contracts (guaranteed payment per vehicle, gap EGP 2,000-2,700/vehicle-month at EGP 20 fares; private land avoids the street ban). This is now the main route because wage-based WTP is low.
2. Microbus-cooperative or Swvl-style bundle (feeder add-on of EGP 8-15 to the microbus ticket); no Egyptian precedent found.
3. Governorate/NAT partnership (forecourt boxes, permits for data).
4. Premium subscription (EGP 600-1,200/month) for office commuters; the survey has too few high-income respondents (about 70 trips above EGP 8,000) to size this.
5. Advertising: zero.

## 6. Regulation, safety, theft (press only, unchanged)
Cairo governor ban on electric scooters on streets reported by Ahram Gate (28-29 Oct and 6 Nov 2025); e-bikes not named in any source opened, so the pilot is e-bike-first on private or campus land with written permission. Helmet/age rules unconfirmed. Theft sources span 100x; 3-40%/yr carried. Capex is USD-priced (EGP moved about 15% in 2026).

## 7. Challenging our own idea
1. Paid-egress share is per whole survey trip; the egress leg length is not recorded, so the share of that 6% an e-bike can serve is assumed to be all of it (hub catchments scaled by the gravity band factor).
2. w is unidentified; the tuktuk fare is assumed; there is no Cairo e-bike or scooter trip data.
3. Survey incomes are mostly low and 48% missing; interview time is not trip time.
4. The RAPTOR baseline uses expected waits (h/2) and TfC constant headways; microbus drops anywhere on request, so real access is better than modelled.
5. Heat: the walk the e-bike replaces is hot everywhere (median 30 min, 22 of them in direct sun at 15:00, summer surface temperature 43-46 C on the walks of 80% of hubs; Landsat surface temperature at about 10:30, not felt temperature). No heat effect is claimed in any number above: there is no Cairo evidence that heat moves people to a paid egress. As a labelled sensitivity with an assumed response the viable set moves from 59 to 53-72 hubs and the top-20 overlap stays 75-90% (`docs/OR_MODEL.md` section 6). Only 6 of the 59 viable hubs are in the hottest quarter of walks; one of them is the pilot site Abou Wafya Bridge. Hourly demand is still not observed.
6. Ban risk remains the largest non-modelled risk.

## 8. Pilot that would prove or kill it (3-5 hubs, 12 weeks, e-bikes, private land)
- Sites (highest base profit and lowest break-even w*): Bulaq Dakrur, Cairo University Metro, Bab Al Karim Mosque - Nahya, Haram Talbeya Bus Station, Abou Wafya Bridge.
- Measure **w directly**: door counts of alighters at the stop (2 observers x 3 peak hours), share of observed tuktuk/taxi egress riders versus e-bike rides, realised fare, rides/vehicle/day (kill if < 3 after week 6; scale if >= 6 at realised fare >= EGP 16), 5-question WTP intercept survey including the tuktuk fare actually paid.
- Decision rule: continue if the e-bike wins at least 3% of paid-egress riders at two of three hubs (the best-hub break-even) with a partner covering any gap; stop otherwise. Pilot cost about EGP 1.5 M capex plus EGP 0.3 M for 12 weeks (FLAGGED).
