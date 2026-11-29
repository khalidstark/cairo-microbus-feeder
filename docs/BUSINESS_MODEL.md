# Business model, viability and pilot

FX USD 1 = EGP 53.8 (sibling project, NBE 15 Nov 2026). Unit costs come from the sibling `cairo-lastmile-micromobility` assumptions (SOURCED or FLAGGED there; most operating lines are FLAGGED, i.e. assumptions with ranges). **Nothing here was validated in the field; the verdict is a range.**

## 1. Verdict (plain)
- At today's Cairo fare level (about EGP 19-20 realised for a 2.4 km ride) **only the very best interchanges pay: 51 of 994 candidate hubs are profitable at base assumptions** (2,294 rides/day, 313 vehicles, capex EGP 9.2 M, EGP 0.19 M/month in total, i.e. a thin margin of about EGP 3,700 per hub-month). Docked-at-both-ends zones never pay.
- Break-even realised fare per ride: **EGP 15.2-16.4 at the best hubs (Bulaq Dakrur 15.7, Cairo University Metro 15.2, Bab Al Karim Mosque 15.3), median EGP 27 over the top 200, up to EGP 35**. Break-even utilisation is ~4.6 rides/vehicle/day (F = 2,605, contribution about EGP 19 with EGP 2/ride rebalancing); delivered at the best hubs 7.6 rides/vehicle/day (128 rides, 17 vehicles at Bulaq Dakrur) against public benchmarks of 2.2 (UK trials 2022-24) to ~10 (peak-season Voi).
- Raising the fare to x1.6 (about EGP 32) with a price elasticity of capture of 1.2 does **not** help much: 62 of 901 viable hubs, EGP 0.43 M/month, because demand falls as fare rises. Fare is a lever only while the elasticity is low (campus pass, bundle, higher-income segments).
- Monte-Carlo over 15 uncertain inputs, 20-hub portfolio: profit **EGP -0.19 M / +0.15 M / +0.70 M per month (5th / 50th / 95th percentile)**; P(portfolio profit > 0) = 75% (41% if fare multiplier <= 1.0, 91% if >= 1.5; the fare prior U(0.8, 2.0) is our choice, so read these as conditional). Drivers (Spearman with profit): capture rate 0.47, fare 0.45, utilisation cap 0.31, vehicle life 0.25, decay 0.24. Hubs with P(profit) > 50%: 45; > 80%: 3.
- So the idea is **concentration-dependent**: it works at a few big interchanges that are also near campuses and offices, with disciplined fleet size and a fare near EGP 20-30; it is not a citywide business. A first version of this analysis (with a double-counted rebalancing cost, a utilisation floor above break-even and a gravity bug) said "zero hubs profitable at base"; the independent review changed that and we report the corrected result.

## 2. Does the demand at interchanges fix the sibling's problem?
Partly. The sibling found open-street rail-station zones at EGP 17 earn 0.6-3 rides/vehicle/day. Here the best hubs reach 6-8 rides/vehicle/day in the model because ~19k alightings/day (Bulaq Dakrur, modelled) with ~1,100/day onward 1.5-3 km non-direct destinations give ~130 rides/day at 5% capture. That demand is a model output with a **proxy** for interchange volume, a decay fitted to whole-trip data, and a **capture rate with no Cairo evidence** (1-15% prior; UC Davis: 20.5% of scooter trips complement transit, which is a different quantity). Capture rate is the top driver of profit; the pilot's door counts exist to measure it.

## 3. Unit economics per vehicle-month (EGP, base; `scripts/econ.py`)
| Line | Value | Status |
|---|---:|---|
| Capex 26,900 amortised over 24 months | 1,121 | FLAGGED (range 18.8k-43k; life 9-48 months) |
| Theft/vandalism 10%/yr | 224 | FLAGGED (3-40%) |
| Ops incl. routine rebalancing, excl. swaps | 800 | FLAGGED (450-1,500) |
| Insurance | 60 | FLAGGED |
| Overhead | 400 | FLAGGED |
| **Fixed per vehicle-month** | **2,605** | |
| Fare: (8 unlock + 1.5/min x ~10 min) x 0.85 realised = ~EGP 19-20 | | Rabbit 2022 price (EGP 6 + 1.0/min scooter; 8 + 1.25/min e-bike), updated by a flagged step |
| Contribution per ride after 3% fee, swap (EGP 15 per 30 km), extra displaced-vehicle handling EGP 2 | ~EGP 17 | FLAGGED parts |
Break-even rides/vehicle/day = F / (30 x contribution) = about 4.6-5.1. Hub capex EGP 15,000 and zone opex EGP 1,500/month per hub are added (the sibling has no such lines).

## 4. Willingness to pay: the weak point
TomTom Routing (42 real X-Y pairs from 14 interchanges chosen in an earlier run of the model, 126 calls): median pedestrian trip **27 min** (2.3 km walked; the ratio to our Euclid x 1.32 network estimate is 0.98, an independent check of the circuity factor), median **car peak 10.5 min** (1.06x free flow: TomTom's Monday 08:00 prediction shows only mild congestion on these short links; it probably understates real corridor congestion) over a median 4.1 km (one-way streets). Microbus wait is unknown (no real headway data). A scooter or e-bike at 15 km/h on the walk route takes ~10 min, so ~17 min saved vs walking. At the 2024 average monthly wage EGP 6,336 (secondary source, about EGP 36/h) that saving is worth about EGP 10 at full wage and less at the usual 50% value of time, **below the EGP 19-27 the economics need**: the service needs higher-income, comfort-seeking riders or a third party (campus, employer, bundle). Ride-hail for 2-4 km costs about EGP 50 (FLAGGED), capping willingness to pay from above.

## 5. Revenue structures that can close the gap (ranked by plausibility)
1. **Campus and compound contracts** at hubs next to universities (Cairo University hub at Giza Bridge, Cairo University metro, Ain Shams, Helwan University area): the operator receives a guaranteed monthly payment per vehicle (gap to cover ~EGP 2,000-2,700 per vehicle-month at EGP 20 fares) in exchange for access control, parking on private land and student passes. Private land also sidesteps the street ban (section 6).
2. **Microbus-cooperative or Swvl-style bundle**: a combined ticket (microbus fare + EGP 8-15 feeder add-on) sold in the app; the operator pays a revenue share for being the integrated leg. No Egyptian precedent was found; this is a hypothesis for the pilot.
3. **Governorate/NAT partnership**: parking boxes on stop forecourts and signage permits in return for data; likely cost-neutral at best.
4. **Premium tier**: peak-priced and subscription passes (EGP 600-1,200/month) for office commuters near metro-adjacent hubs (Helwan Metro Bus, Cairo University Metro, 62-65 m from metro).
5. Advertising: do not model above zero.

## 6. Regulation, safety, theft (verified from press only; no decree text found)
- Cairo governor, 28-29 Oct 2025: ban on "children's electric scooters" (Ahram Gate, opened); **6 Nov 2025 Ahram Gate reports a ban on all electric scooters on all Cairo streets**, with districts listing shops that sell or rent them and seizures with traffic police; same article states no specific e-scooter law exists. Giza (July 2025, SceneNow): ban limited to motorcycle-style scooters. No rental scheme or pilot permits found. Traffic Law 121/2008 text not opened. **E-bikes (pedal-assist) were not named in any source opened**, so the pilot should be **e-bike-first, on private or campus land, with written permission**, and treat open-street scooters as blocked until a permit is shown.
- Safety: helmet and age rules unconfirmed (minimum rider age 16 per Rabbit 2022). 36% of Paris trips were group trips and walking is the usual substituted mode (Paris 6t, 2019); a safety case needs geofenced slow zones near interchanges and speed caps.
- Theft/vandalism sources span 100x (0.5%/yr vendor claim to ~10% per month, Paris press); we carry 3-40%/yr. Battery theft is the practical threat; use locked battery bays and cage parking at campus hubs.
- FX: capex is USD-priced and EGP moved 47.7 -> ~54-55 in 2026 (+15% local capex); fares are in EGP.

## 7. Challenging our own idea
1. **The egress-leg demand is inferred**: no Cairo data on where microbus passengers go after alighting; our decay is from whole trips and under-predicts the survey's 1.5-3 km share (10.2% vs 14.2%). Direction of bias: demand may be understated by up to ~1.4x or overstated if alighters mostly walk to nearby destinations (which is what many do).
2. **Capture rate has no Cairo evidence.**
3. **Interchange volume is a proxy** (routes x frequency x assumed load); TfC headways are constant all day and the survey is central-Cairo biased (9 districts with no stops; 94% of stops on trunks with >= 4 routes). Real boardings could differ in either direction.
4. **Microbus drops anywhere**: passengers can ask the driver to stop near the destination; our direct-service filter (any shared route within 300 m) probably under-removes demand.
5. **WTP vs required fare** (section 4).
6. **Ban risk** is the largest non-modelled risk.
7. Design A (docked both ends) never pays; the design needs free-floating drop-off plus vans, so rebalancing cost matters and is only approximated (EGP 2/ride beyond the ops line, range 0-6).
8. Our first model run had errors (gravity bug, double-counted rebalancing, a utilisation floor above break-even); an independent review found them and the numbers above are the corrected ones.

## 8. Pilot that would prove or kill it (3-5 hubs, 12 weeks, e-bikes, private land)
- **Sites:** Bulaq Dakrur (throughput rank 4), Cairo University Metro (rank 10, campus + metro), Bab Al Karim Mosque - Nahya (rank 6), Haram Talbeya Bus Station (rank 45), Abou Wafya Bridge (rank 14). These are the five highest modelled profits at base fare (EGP 7.7-15 k/month each, P(profit) 0.79-0.85); Giza Bridge End - Cairo University (rank 1 by throughput) is the natural campus partner site but is less attractive in the corrected model. Pick 3 if permissions limit.
- **Fleet:** 8-17 e-bikes per hub (model suggests 10-17 at 5% capture for these five; start at 8 and test the Erlang assumption).
- **Measure:** rides/vehicle/day (kill if < 3 after week 6, scale-up if >= 6), realised fare/ride (target >= EGP 19), capture (rides divided by observed alightings via door counts at the stop, 2 observers x 3 peak hours, the only field data we need), trip-length and Y distribution (GPS), theft/loss rate, and a 5-question intercept survey on WTP.
- **Decision rule:** continue only if two of three hubs reach >= 6 rides/vehicle/day at >= EGP 19 realised fare (or a partner covers the gap); otherwise stop. Cost of pilot: about EGP 1.5 M capex (4 hubs x 12 vehicles x EGP 26.9k + hub works, partly recoverable) plus about EGP 0.3 M for vans, app and staff over 12 weeks (FLAGGED).
