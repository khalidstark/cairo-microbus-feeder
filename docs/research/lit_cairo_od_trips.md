# Greater Cairo trip distribution evidence

Compiled 2026-11-29 via web search/fetch only. Labels: SOURCED = I opened the document (PDF text or page) and saw the number; SECONDARY = seen only in a search snippet or a secondary summary; NOT FOUND = searched, not located.

## 1. Mode shares

### 1a. CREATS 2001-02 base year (World Bank table quoting CREATS Phase 1 Final Report Vol II)
SOURCED. World Bank (2006), "Greater Cairo: A Proposed Urban Transport Strategy", Table 3 "Cairo Modal Split 2001" (about p.21; Source line: CREATS Phase 1 Final Report Vol II p.11).
URL: https://openknowledge.worldbank.org/server/api/core/bitstreams/bc3dc7cd-3368-544f-a6db-3a54a2c2b2c7/content

| Mode | Daily trips (m) | % of total | % of PT |
|---|---|---|---|
| Metro | 2.06 | 11.2% | 16.6% |
| Suburban rail | 0.08 | 0.4% | 0.6% |
| Tram | 0.18 | 1.0% | 1.4% |
| Public bus | 3.06 | 16.7% | 24.6% |
| Minibus and shared taxi | 6.93 | 37.8% | 55.7% |
| Other PT | 0.14 | 0.7% | 1.1% |
| Private transport | 5.89 | 32.2% | n.a. |
| Total | 18.33 | 100% | |

- Quote: "microbuses that now account for over 50% of all public transport trips" (same doc, section 2.1).
- Caveat: this table is motorised trips only (the CREATS model removes walk trips, see 3 below). It does not give a walk share. Walk share: NOT FOUND in any open document I could read.
- Quote: "approximately 2 million passengers a day - about 20% of total passenger trips" for the metro (section 2.5), a different denominator from Table 3 (11.2%).

### 1b. CREATS model calibration, public transport boardings (daily)
SOURCED. JICA, CREATS Phase I Final Report Vol III, Ch.3 "The Transport Model", Table 3.7.4 (p. 3-62), observed boardings in millions: Shared Taxi 6.508 (model 6.608); Metro 2.084; CTA bus 2.852 (observed, incl. A/C); CTA minibus 0.516; GCBC bus 0.597; Co-op minibus 0.126; Tram 0.057; Heliopolis metro 0.118; Train 0.200; Ferry 0.012. Quote: "There are approximated 13 million passenger boardings daily in Cairo today". Shared taxi share of boardings is about 6.5/13 = 50% (my arithmetic).
URL: https://openjicareport.jica.go.jp/pdf/11709938_03.pdf

### 1c. Recent TfC OD survey (2021-2024), work trips
SOURCED. Transport for Cairo blog, 22 Nov 2026 "Mobility in Greater Cairo Region: What Work Trips Tell Us About Everyday Commutes".
URL: https://transportforcairo.com/2026/11/22/mobility-in-greater-cairo-region-what-work-trips-tell-us-about-everyday-commutes/
- "more than 22,000 trips were surveyed", "around 5,600 trips were for work purpose" (TfC published OD dataset 2021-2024).
- "The majority of the surveyed work trips (65%) take place within the same governorate"; Cairo about 36%, Giza about 23%; Cairo-Giza about 16%; Cairo-Qaliobia around 10%.
- Microbuses "accounting for at least 30% of trips"; private cars "less than 10% of surveyed work commutes".
- Shobra El Khema: "average length of 2km", about two thirds of work trips by public transport, "around one fifth are walk-only trips", density 38,717/km2.
- Nasr City: "average lengths of 3km", about half by PT, "roughly one third ... private vehicles", density 7,497/km2.
- Work trips only, per-mode chart values are images and not in text.

### 1d. 2013 Cairo Traffic Congestion Study (road corridor counts, not person trips)
SOURCED. World Bank, Final Report May 2013, Section 2 "Modal Split" (Figures 2.3-2.7). Microbus + minibus share of vehicles: 25.5% (Route 6 El Malek Faisal avg); 14% on other routes; one route lists "private cars 70 percent, taxis 15 percent". Vehicle shares, not passenger shares.
URL: https://openknowledge.worldbank.org/bitstreams/db556598-996e-5808-bad9-4c4494189208/download

## 2. Trip length, duration
- Average trip length by mode in km (CREATS Phase II Tech Appendix Tables 1.2.4/1.2.5 "Average Linked Trip Length in Kilometers"): table exists per a search snippet (SECONDARY) but I did not open Phase II Technical Appendix. Values NOT FOUND. Not at 11709938_03.pdf.
- Trip-length distribution by km band (share 1-3 km, 3-5 km): NOT FOUND for Greater Cairo.
- Walk trip length: NOT FOUND. CREATS excluded walk trips from the main model: "it was not possible to establish a mode split relationship between walk and motorized trips. They are not considered in the main transport model" (Vol III Ch.3 section 3.6.6, p. 3-55; SOURCED). Walk trips estimated off-line via Furness growth factors, rates by household size (Table 3.3.4).
- Share of trips with transfers: NOT FOUND. (CREATS HIS records interchange "Qism code of transfer point" in its unlinked trip data, Vol IV; no aggregate share seen.)
- Average linked trip time (Metro riders, 2003 JICA): 47.5 min total, 8.2 stations (SECONDARY, search snippet).
- CREATS HIS sample: about 57,000 households (SOURCED, Vol III Ch.3 section 3.1, line "interviews involving some 57,000 households"); 234,800 persons; 268,360 trips per day reported (SOURCED, Vol IV section 3.1, https://openjicareport.jica.go.jp/pdf/11709946_01.pdf).
- Trips per day: 13.7 m (2001) to 24.0 m (2022 forecast); mobility 0.95 to 1.16 trips/person/day, "Table 4.6.2" of JICA 2022 report (SECONDARY, seen only in search summary of https://openjicareport.jica.go.jp/pdf/12364055.pdf; my text grep of that PDF did not locate the table).
- Inferred only: TfC district average work-trip lengths of 2-3 km (see 1c) suggest the 1.5-3 km band is typical within dense districts. This is work trips only.

## 3. Distance decay parameters (the only quantitative one found)
SOURCED. CREATS Vol III Ch.3 section 3.4, Equation 3.6, Table 3.4.2 "Gravity Model Parameters and Calibration".
URL: https://openjicareport.jica.go.jp/pdf/11709938_03.pdf
- Friction curve: F(c) = c^X1 * exp(X2 * c) (Gamma form), c = generalized cost in piasters (not km).
- X2 values mostly -0.02 (range -0.01 to -0.03). X1 ranges -0.99 to 1.56. Example: class 1 HBW X1 0.85, X2 -0.02, mean trip cost observed 168.9 Pt; class 1 NHB X1 -0.99, X2 -0.02, mean 119.4 Pt.
- Mean generalized cost 113-169 Pt across classes/purposes. Intrazonal trips "around 10%" of motorised trips (same section).
- Generalized cost = time with walk/wait weighted x2 + fare (section 3.2/3.4). To convert to km you would need local speed/fare; not provided. No km-based decay parameter for Cairo or other Egyptian city found.

## 4. OD / desire lines
- Zone-level total person trip matrix: "The total person trip matrix is provided in the database report, Volume 4" (Vol III Ch.3 section 3.7). I did not locate a downloadable matrix; Vol IV (11709946_01.pdf) lists database layouts. District-level OD table: NOT FOUND in openly readable form.
- TfC publishes OD survey datasets (2021-2024) per its blog; the download URL was not verified (see lit_open_data_footfall.md).
- JICA 2022 report proposes mobile GPS data to update OD (Table 4.3.3), SOURCED but a method note, not data.

## 5. Microbus operations
- Seats: "The microbuses have 7, 8, or 14 seats"; minibuses 29 seats; CTA buses 32 seats. SOURCED. ITDP, Greater Cairo BRT Pre-feasibility Study, section 3.1.1. URL: https://itdp.org/wp-content/uploads/2016/06/ITDP_Greater-Cairo-BRT-Prefeasibility-Study.pdf
- Occupancy: World Bank 2013 Table 4.1 "Passenger Vehicle Occupancy Factors": passenger car 1.5, taxi 2.5, microbus 13, minibus 21, bus 49 (source: 2008 Strategic Development Master Plan). SOURCED. Also "capacity of both minibuses and microbuses is assumed to be 15". Note these are assumptions, not counts.
- PCU: microbus 1.5, minibus 2.0 (CREATS Vol III section 3.2). SOURCED.
- Fleet (2006): "20,000 licensed microbuses ... more than 80,000 are believed" operating; no new licences since Feb 1999. SOURCED (WB 2006 section on regulation).
- Corridor demand: Table 1, 3,000 pphpd is the BRT minimum; observed e.g. Cairo University Rd northbound 8,900, Salah Salem southbound 6,800, Faisal St east 5,200 pphpd (all PT plus paratransit). SOURCED, ITDP.
- Fare: CTA fares "less than 2 EGP (about USD 0.12)" and about 4.6 m passengers/day (JICA 2022, SOURCED, around line "CTA transports about 4.6 million passengers per day"; this is 2016-2021 data).
- Microbus fare per km, fare level now, headway: NOT FOUND as numbers. TfC blog (https://rnd.transportforcairo.com/blog/comparing-public-transit-modes-egypt, SECONDARY, my fetch failed on expired TLS cert, text seen via search summary): "The fares histogram is dominated by the 5 EGP trips. Microbus fares have a clear linear relationship with the trip length." and microbuses lack "reliable headway". Slope not given.
- Expat guide claim "microbus fares typically range from EGP 10-50" (SECONDARY, https://www.expatfocus.com/?p=21515, unclear scope, treat as unreliable).
- Egypt's Cairo University study: private car owners consider 0.5 LE/km fair for a premium bus (SECONDARY, https://journals.ekb.eg/article_44371.html). Hypothetical service, not microbus.

## 6. Gaps to flag
1. GCUTMP (the later JICA/WB/EU plan): not located; results above are CREATS 2001-02 and TfC 2021-24. The JICA 2022 "Data Collection Survey" (above) contains no modal share table I could find.
2. World Bank 2022 household survey of working women (travel diary, Mar-Jun 2022): described at https://transportforcairo.com/?p=7389 (SOURCED description only); results NOT FOUND.
3. No walk share, no km bands, no transfer share. These must be treated as assumptions in the hackathon model.
