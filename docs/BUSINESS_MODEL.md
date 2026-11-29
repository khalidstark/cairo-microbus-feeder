# Business model, viability and pilot

FX USD 1 = EGP 53.8 (sibling project, NBE 15 Nov 2026). Unit costs come from the sibling `cairo-lastmile-micromobility` assumptions (SOURCED or FLAGGED there; most operating lines are FLAGGED, i.e. assumptions with ranges). **Nothing here was validated in the field; the verdict is a range.**

## 1. Verdict (plain)
- **Pay-per-ride at today's Cairo fare level (about EGP 20 realised for a 2.4 km ride) loses money at base assumptions in all 757 candidate hubs.** Break-even utilisation is ~4.8 rides/vehicle/day before rebalancing and ~6.4 with EGP 5/ride rebalancing, against a design cap of 6 and public benchmarks of 2.2 (UK trials 2022-24) to ~10 (peak-season Voi).
- It becomes viable at **a realised fare of about EGP 22 (best hubs: Bulaq Dakrur 22.0, Giza Bridge-Cairo University 22.3, Helwan Metro Bus 22.3) to EGP 29 (median of the top 200) to EGP 50 (worst)**. At fare x1.6 (about EGP 32) 120 of 757 candidate hubs are profitable (EGP 1.5 M/month in total, capex EGP 33 M, 1,177 vehicles, 6,700 rides/day).
- Monte-Carlo over 13 uncertain inputs, 20-hub portfolio: profit **EGP -2.0 M / +0.3 M / +3.3 M per month (5th / 50th / 95th percentile)**; P(portfolio profit > 0) = 61% over the fare prior U(0.8x, 2.0x), but **9% if fare <= 1.0x and 92% if fare >= 1.5x**. Fare multiplier has Spearman 0.74 with profit; utilisation cap 0.37, vehicle life 0.25, rebalancing -0.18, capex -0.14, capture rate 0.14.
- So the idea is **concentration-dependent and price-dependent**: it works at a few big interchanges with a price or partnership that lifts the realised fare/ride to EGP 25-35, not as a citywide EGP 20 pay-per-ride service.

## 2. Does the demand at interchanges fix the sibling's problem?
Partly. The sibling found open-street rail-station zones at EGP 17 earn 0.6-3 rides/vehicle/day. Here the best hubs reach ~6 rides/vehicle/day by design (fleet sized to the cap), because 18.9k alightings/day (Bulaq Dakrur, modelled) and 3.3k/day with an onward 1.5-3 km non-direct destination give ~390 rides/day at 5% capture. That demand is a model output with a **proxy** for interchange volume, a decay fitted to whole-trip data, and a **capture rate with no Cairo evidence** (1-15% prior; UC Davis: 20.5% of scooter trips complement transit, which is not the same quantity). The capture rate is only the fifth-ranked driver; fare and utilisation matter more.

## 3. Unit economics per vehicle-month (EGP, base; see `scripts/econ.py`)
| Line | Value | Status |
|---|---:|---|
| Capex 26,900 amortised over 24 months | 1,121 | FLAGGED (range 18.8k-43k; life 9-48 months) |
| Theft/vandalism 10%/yr | 224 | FLAGGED (3-40%) |
| Ops excl. swaps | 800 | FLAGGED (450-1,500) |
| Insurance | 60 | FLAGGED |
| Overhead | 400 | FLAGGED |
| **Fixed per vehicle-month** | **2,605** | |
| Fare: (8 unlock + 1.5/min x 10 min) x 0.85 realised = ~EGP 19-20 | | Rabbit 2022 price (EGP 6 + 1.0/min scooter, 8 + 1.25/min e-bike) updated by flag |
| Contribution per ride after 5% fee, swap (EGP 15 per 30 km), rebalancing EGP 5 | ~EGP 13 | FLAGGED parts |
Break-even rides/vehicle/day = 2,605 / (30 x contribution) = 6.4 at EGP 13 contribution.

## 4. Willingness to pay: the weak point
TomTom Routing (42 real X-Y pairs, 14 interchanges, 126 calls): median pedestrian trip **27 min** (2.3 km walked; the ratio to our Euclid x 1.32 network-distance estimate is 0.98, an independent check of the circuity factor), median **car peak 10.5 min** (1.06x free flow: TomTom's Monday 08:00 prediction shows only mild congestion on these short links; unlikely to reflect real corridor congestion) over a median 4.1 km (one-way streets), microbus wait unknown (no headway data). A scooter or e-bike at 15 km/h on the walk route takes ~10 min. Time saved vs walking is ~17 min. At the 2024 average monthly wage EGP 6,336 (secondary source, about EGP 36/h) a 17-minute saving is worth about EGP 10 at full wage and less at the usual 50% value of time. **That is below the EGP 22-35 fare the model needs**, so the premium fare relies on a high-income, comfort-seeking rider or on a third party paying. Ride-hail for 2-4 km costs about EGP 50 (FLAGGED, 2019 base card updated) which caps willingness to pay from above.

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
1. **The egress-leg demand is inferred**: no Cairo data on where microbus passengers go after alighting; our decay is from whole trips and under-predicts the survey's 1.5-3 km share (8.6% vs 14.2%). Direction of bias: demand may be understated by up to ~1.7x or overstated if alighters mostly walk to nearby destinations (which is what many do).
2. **Capture rate has no Cairo evidence.**
3. **Interchange volume is a proxy** (routes x frequency x assumed load); TfC headways are constant all day and the survey is central-Cairo biased (9 districts with no stops; 94% of stops on trunks with >= 4 routes). Real boardings could differ in either direction.
4. **Microbus drops anywhere**: passengers can ask the driver to stop near the destination; our direct-service filter (any shared route within 300 m) probably under-removes demand.
5. **WTP vs required fare** (section 4).
6. **Ban risk** is the largest non-modelled risk.
7. Design A (docked both ends) never pays; the design needs free-floating drop-off plus vans, which adds the rebalancing cost we only approximate (EGP 5/ride).

## 8. Pilot that would prove or kill it (3-5 hubs, 12 weeks, e-bikes, private land)
- **Sites:** Giza Bridge End - Cairo University (rank 1; campus partner), Bulaq Dakrur (rank 4), Cairo University Metro or Ain Shams (campus + metro), Helwan Metro Bus Station (rank 108 by throughput but 3.4k onward band flow, metro 65 m), Al Nozha Al Gadeeda (rank 11). These are the top modelled hubs by premium-scenario profit; pick 3 if permissions limit.
- **Fleet:** 15-25 e-bikes per hub (model suggests 30-65 at 5% capture; start at one third and test the Erlang assumption).
- **Measure:** rides/vehicle/day (kill if < 3 after week 6, scale-up if >= 6), realised fare/ride (target >= EGP 22), capture (rides divided by observed alightings via door counts at the stop, 2 observers x 3 peak hours, the only field data we need), trip-length and Y distribution (GPS), theft/loss rate, and a 5-question intercept survey on WTP.
- **Decision rule:** continue only if two of three hubs reach >= 6 rides/vehicle/day at >= EGP 22 realised fare (or a partner covers the gap); otherwise stop. Cost of pilot: about EGP 2.2 M capex (4 hubs x 20 vehicles x EGP 26.9k, partly recoverable) plus about EGP 0.3 M for vans, app and staff over 12 weeks (FLAGGED).
