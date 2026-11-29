# Micromobility trip length, utilisation, walking and Egypt regulation evidence

Compiled 2026-11-29 (web search/fetch only). SOURCED = I opened the document/page and saw the number. SECONDARY = from a search snippet/secondary text. NOT FOUND = searched, not located.

## 1. Trip length and duration in comparable services

| Place / operator | Number | Label | URL (section) |
|---|---|---|---|
| Cairo, Rabbit (2022) | "Trips cover 1 to 3 km and average 12 to 13 minutes"; riders logged "more than 250,000 kilometres" in 2021 | SOURCED | https://egyptianstreets.com/2022/02/09/rabbit-transforming-transportation-while-reducing-carbon-footprint-in-egypt/ (operator claim, 9 Feb 2022) |
| Paris 2022, 3 operators | mean distance 2.62 km (2.42 in 2021); mean duration 14.3 min (12.8); 16,464,997 rentals declared | SOURCED | https://cdn.paris.fr/paris/2023/06/15/paris_ra2022-deplacements-des-trottinettes-2-pages-23-05-onKP.pdf ("Caractéristiques") |
| France 2019, 6t survey (last trip) | "durée moyenne ... 19 minutes et la médiane de 11 minutes"; "55 % des trajets durent moins de 15 minutes"; 55% of users walked under 5 min to find a scooter; 36% of trips are group trips | SOURCED | https://www.ville-rail-transports.com/wp-content/uploads/2019/06/6t-trottinettes-synthese-vf.pdf (p.4-5) |
| UK rental trials Jan 2022-May 2024 | average trip 10.9 min and 2.1 km; 2.2 trips per scooter per day; utilisation range 1.5-2.7; 36.9 m trips, about 19,500 scooters | SOURCED | https://assets.publishing.service.gov.uk/media/68d125b5e65dc716bfb1dbcd/shared-rental-e-scooter-trials-monitoring-data-report-january-2022-to-may-2024.pdf (Headline figures, para 4) |
| Portland 2024 | median trip distance "approximately 0.85 miles" (1.37 km); 3,500 e-scooters; about 1.25 m trips (about 1 trip per scooter per day, my arithmetic) | SOURCED | https://www.portland.gov/transportation/bike-share/2024-e-scooter-snapshot |
| Portland 2018 pilot | average 1.15 miles; East Portland 1.6; 700,369 trips, 2,043 scooters | SECONDARY (the findings-report page returned HTTP 504) | https://www.portland.gov/transportation/regulatory/escooterpdx/2018-e-scooter-findings-report |
| North America 2023 (US DOE FOTW 1367) | shared micromobility averaged 1.5 miles and 15 min | SECONDARY (title only) | https://www.energy.gov/node/4846486 |
| NACTO 2019 | 136 m trips (86 m scooter); station bike share about 3 rides/vehicle/day for systems >2,500 vehicles, 0.8 for smaller; micromobility 11-12 min, 1-1.5 miles average | SECONDARY | https://nacto.org/shared-micromobility-2019/ |
| Gothenburg Voi (KTH) | 71% of trips under 10 min, usually 1-2 km | SECONDARY | https://intra.kth.se/polopoly_fs/1.1252792.1683184672!/ELKOLL%20Report.pdf |
| Abu Dhabi | "average scooter ride ... around 20 minutes, with 60 per cent of trips being under 10 kilometres" | SECONDARY | https://www.arabianbusiness.com/transport/435525-revealed-how-popular-are-the-new-e-scooters-in-abu-dhabi |
| Dubai | about 1 m shared e-scooter trips in 2022 (volume only); no distance/duration found | SECONDARY | https://mediaoffice.ae/en/news/2023/march/15-03/shared-e-scooter-trips-clock-1-million-in-2022-rta-said |
| Brussels, Austin, Nairobi, Lagos, Riyadh, Casablanca, Istanbul | NOT FOUND (no median km/min located) | | |

Note: Paris 6t is the only source here with a median (11 min); most others give means, which are pulled up by recreational trips. Cairo's Rabbit range of 1-3 km matches the hackathon target band, but it is an operator statement about largely gated-community/leisure use.

## 2. Rides per vehicle per day
- UK trials: 2.2 average; range 1.5-2.7 (SOURCED, above).
- Portland 2024: about 1/day (derived from SOURCED counts).
- Voi: "utilization rose to 1.93 trips per vehicle per day (up from 1.62)" (SECONDARY, https://micromobility.substack.com/p/understanding-vois-q1-2025-financials, paywalled); TechCrunch: up to 10 rides/day peak months, 2 off-peak (SECONDARY, https://techcrunch.com/2025/01/28/shared-scooter-startup-voi-reports-its-first-profitable-year-as-it-explores-an-ipo).
- NACTO 2018 (qualitative): largest scooter fleets used less than once a day; smallest more than four (SECONDARY).
- Lime, Bird, Populus: NOT FOUND (no figure opened).

## 3. First/last mile (transit connection) share
- UC Davis, 48,301 trips in 20 US cities, rider survey: complements transit 20.5%, substitutes 3.2%, no interaction 72.9%, mixed 3.3%; 6.5% would have used transit otherwise. SOURCED (abstract). https://itspubs.ucdavis.edu/publication_detail.php?id=4833
- UNC Charlotte (NCDOT TA2025-06) GPS-inferred: first-mile connection 14.82%, last-mile 15.81% of trips. SECONDARY. https://connect.ncdot.gov/projects/research/ResearchAnalysis/Final%20Report_TA2025-06.pdf
- China integration ratio 5.59%-51.40%, mean 31.58% (Chalmers/ETH). SECONDARY. https://research.chalmers.se/publication/539846/file/539846_Fulltext.pdf
- San Francisco 34% and Arlington VA 18% use scooters to get to/from transit (2019 city evaluations quoted in a review). SECONDARY.
- Implication: roughly 15-30% of scooter trips touch transit in mature markets; a purpose-built feeder zone at an interchange would be an upper-end case. Microbus-specific share: NOT FOUND.

## 4. Mode substitution
- Paris 6t: 19% of shared scooter trips replaced a motor vehicle (personal car, moped, taxi/ride-hail) (SECONDARY, Lime blog summary https://www.li.me/blog/revealed-paris-city-hall-study-finds-e-scooters-are-safe-and-increasingly-replace-car-use; Lime says 2019 car share 9%). The academic Paris paper (TRID 1867324) says most would have walked or used PT.
- Germany survey: 31% replaced walking, 8% replaced car (SECONDARY).
- Portland 2018 survey: 34% would have driven (19%) or hailed taxi/Uber/Lyft (15%); visitors 48% (SECONDARY).
- Walking is typically the largest replaced mode (SECONDARY synthesis of Fraunhofer six-city study, https://www.isi.fraunhofer.de/content/dam/isi/dokumente/ccn/2022/the_net_sustainability_impact_of_shared_micromobility_in_six_global_cities.pdf).

## 5. Walking evidence
- Schlossberg et al. (Mineta Transportation Institute, Portland and SF Bay Area): transit users "walked a median distance of 0.47 miles to their transit stop" (0.76 km). SOURCED via CNU summary https://www.cnu.org/node/2358; original https://transweb.sjsu.edu/sites/default/files/MTI-06-06.pdf (not opened).
- Montreal: 85th percentile walk to bus about 524 m, commuter rail 1,259 m; standard threshold 400 m / 0.25 mi (SECONDARY, https://escholarship.mcgill.ca/downloads/kw52jd240).
- US analysis: each extra mile lowers probability of active access by 12% (SECONDARY, PMC4941821; page blocked by bot check).
- Exponential decay is the standard functional form (SECONDARY). Cairo-specific walking decay: NOT FOUND.
- Walking speed (1.34 m/s): NOT FOUND in a sourced document; do not cite.
- 6t Paris user quote "vingt ou vingt-cinq minutes à pied ... moins de dix minutes" (SOURCED, 6t summary p.2) shows a 2-3 km walk replaced by scooter.

## 6. Capture-rate analogies
No directly usable capture-rate (share of interchange alighters who use a feeder scooter) found. Proxies: UC Davis 20.5% of scooter trips complement transit (that is share of scooter trips, not share of transit riders). Treat any capture rate in the hackathon model as an assumption.

## 7. Prices in Cairo / MENA
- Cairo, Rabbit (2022): "EGP 6 to unlock", "EGP 1 per minute for the e-scooter", e-bike "EGP 8 plus EGP 1.25 per minute"; minimum rider age 16. SOURCED, Egyptian Streets link above (2022, likely outdated). A 12-13 minute trip therefore costs about EGP 18-19 at those rates (my arithmetic).
- Rabbit coverage 2022: day rentals in Cairo, Giza, Sahel; Unlock and Go in Zamalek, Sodic, New Giza, Mivida, Marassi. SOURCED.
- Cairo Bike (public bike share launched Oct 2022, Donkey Republic app): "EGP 1 per hour" (SECONDARY, Ahram https://english.ahram.org.eg/NewsContentMulti/478186/Multimedia.aspx; stations Maadi, Heliopolis, New Cairo, Sheikh Zayed per Cairo360).
- Slyd scooters at AUC (2019): no price; may not operate (SECONDARY https://egyptianstreets.com/2019/04/08/introducing-a-new-environmental-friendly-mode-of-transportation-using-scooters-slyd/).
- Dubai: Lime "initial fee of Dh3.20 ... every subsequent minute costs Dh1.20" (SECONDARY, The National, 2024-11-05, https://www.thenationalnews.com/future/technology/2024/11/05/lime-may-soon-launch-no-pedal-e-bikes-in-dubai-amid-micromobility-push); older Dh3 + 50 fils/min (SECONDARY).

## 8. Egypt regulation (secondary only; no primary decree text found)
- Cairo, 28-29 Oct 2025: Governor Ibrahim Saber barred "children's electric scooters" from streets, immediate confiscation, legal action against shops selling them; scope "limited to the type shown in the attached photo". The article states: "So far, there are no specific laws or regulations governing the use of electric scooters in Egypt." SOURCED (page opened, Arabic). https://gate.ahram.org.eg/News/5313913.aspx
- Cairo, 6 Nov 2025: Ahram reports a decision "banning the movement of electric scooters" on "all streets and axes of the governorate, whether main or secondary"; districts to compile a list of shops that "sell, rent, or facilitate obtaining" scooters and apply the Public Establishments Law; seizures with traffic police. No decision number. SOURCED (page opened). https://gate.ahram.org.eg/News/5319104.aspx
- Giza, Jul 2025: SceneNow reports a ban across Giza Governorate covering motorcycle-style scooters only ("only the latter falling under the scope of the ban"); authorities trying to identify businesses renting to students/minors; no legal basis cited. SOURCED. https://scenenow.com/Buzz/Electric-Scooters-Banned-in-Giza-Governorate
- Aggregator: "No formal or dockless rental scheme was found operating in Egypt"; says Traffic Law 121/2008 requires licensing and governorate-designated routes (unverified); impound fees EGP 1,500 storage plus EGP 1,500 towing (unverified). SOURCED as a page, but the page itself relies on press. https://www.recordinglaw.com/world-laws/world-e-scooter-laws/egypt-e-scooter-laws/
- Traffic Law 121/2008 text: NOT FOUND (not opened). No 2025-2026 pilot permit news for Cairo/Giza/New Capital found. Rabbit's current legal status in Cairo after Nov 2025: NOT FOUND.
- Conclusion for the hackathon: e-scooters are legally risky in Cairo governorate since late 2025 (ban scope ambiguous: children's vs all scooters); e-bikes not mentioned in any source opened. Gated compounds and campuses are the safer pilot venues.
