# Where Swish NCR should open next - and how to protect bestsellers until it does

An outside-in study using public data only. Part A ranks all of Delhi NCR (Delhi, Gurugram, Noida, Ghaziabad, Faridabad) to find where the next kitchens should go. Part B is a small, labelled model of what today's stretched kitchens can do until those open, plus five SOP cards.

**Live page:** https://sonam0613.github.io/swish-ncr-kitchens/

Independent study by Sonam Oberoi, using public data. Not affiliated with Swish. Nothing here is Swish's internal data - every kitchen location is an estimate and every number in the capacity model is an assumption.

## The answer

| # | Site | City | Why, in one line |
|---|---|---|---|
| 1 | Greater Kailash II - CR Park | Delhi | Affluent South Delhi homes, 256 cafes and restaurants and 13 premium chains within 1 km, nearest known kitchen 1.9 km away |
| 2 | Connaught Place | Delhi | The highest counts of any site (483 cafes and restaurants, 77 bars, 18 premium chains) plus offices, and not serviceable today |
| 3 | Malviya Nagar - Saket | Delhi | About 98,000 people, 332 cafes and restaurants and 14 premium chains, families plus Saket's offices, nearest kitchen 4.2 km |
| 4 | Noida Sector 18 | Noida | 189 offices within 1 km (the most of any site) plus coaching centres and PGs - check first, Noida coverage is uncertain |
| 5 | Noida Sector 62 | Noida | IT and institutional belt: 104 offices, JIIT, Jaipuria, PGs |
| 6 | Green Park - Hauz Khas | Delhi | 302 cafes and restaurants, 41 bars, coaching centres and PGs near IIT and NIFT |
| 7 | Gurugram Sector 49 - Sohna Road | Gurugram | 110 offices, 193 cafes and restaurants - check first |
| 8 | Gurugram Sector 28 - MG Road | Gurugram | Affluent and late-night: 41 bars and pubs, 7 premium chains - check first |
| 9 | South Extension - Andrews Ganj | Delhi | 120,000 people, families plus AIIMS-side students |
| 10 | Preet Vihar - Laxmi Nagar | Delhi | Most people of any site and a big coaching hub, smaller tickets; the least stable pick |

"Protect bestsellers here first": the known kitchen areas within 3.5 km of a top site - East of Kailash (next to #1 and #9), Sector 38 Gurugram (#7) and Sushant Lok I (#8).

## Method, step by step

1. **Study area.** Delhi region plus Gurugram, Gautam Buddha Nagar, Ghaziabad and Faridabad districts from Overture Maps boundaries, cut to lon 76.83-77.56, lat 28.38-28.90.
2. **Grid.** 4,400 H3 hexagons at resolution 8 (about 0.74 km² each). One tile plus its six neighbours (centres about 0.8 km apart) stands in for a kitchen's 1 km reach.
3. **Population.** Meta's High Resolution Settlement Layer (30 m, total population), summed per tile. I meant to use WorldPop, as in my Bengaluru study, but couldn't download it from the build environment, so I switched to this comparable public layer. The HRSL age layer (15-24) turned out to be almost the same share everywhere (about 19-22%), so it didn't add information and I left it out of the score.
4. **Places.** Overture Maps places, release 2026-12-16.0, confidence 0.4 or more, not closed. All OYO listings are excluded. Categories used (Overture taxonomy):
   - offices: `corporate_or_business_office`, `coworking_space`, `software_development`, `information_technology_company`
   - colleges: `college_university`; coaching: `tutoring_service`, `computer_coaching`
   - PGs/hostels: `hostel`, or a name matching PG / paying guest / hostel / co-living / Zolo / Stanza Living (excluding hospitals and institutes)
   - food habit: basic categories `restaurant`, `casual_eatery`, `cafe`, `fast_food_restaurant` plus `coffee_shop`, `bakery`, `food_court`
   - nightlife: `bar`, `pub`, `cocktail_bar`, `hookah_bar`, `beer_bar`, `lounge`, `dance_club`, `gastropub`, `brewery`, `wine_bar`, `night_club`
   - affluence proxy: food or nightlife places whose name matches a list of premium chains (Starbucks, Blue Tokai, Third Wave, Costa, Tim Hortons, Theobroma, Smoke House Deli, Social, Mamagoto, Cafe Delhi Heights and others - see `PREMIUM` in `code/analysis.py`)
   - plus the share of each tile covered by OpenStreetMap `landuse=commercial` (Overture base theme).
5. **Score.** Each signal is turned into a percentile rank across tiles (0 = lowest, 1 = highest; zero counts stay 0). Offices = mean of office-count rank and commercial-land rank. Students = mean of (colleges + coaching) rank and PG rank. Weights: people 25%, offices 20%, students and PGs 15%, food habit 15%, affluence 15%, nightlife 10%. My first run used counts scaled to the 99th percentile instead of ranks, and dense East Delhi housing won on population alone, which didn't fit who orders quick food - so I switched to ranks.
6. **Likely served** (estimate). Tiles within 1 km of 15 kitchen areas found in public sources: Swish's Gurugram launch post and The Tribune (Golf Course Road, Sushant Lok, Udyog Vihar), and QuickCommerceMap's independent count of kitchens shown in the public app (Delhi 5, Gurugram 14, Noida 7, Ghaziabad 4; only some areas named: Shakti Nagar, East of Kailash, Janakpuri; Sectors 14, 24, 38 Gurugram; Sectors 104, 126, 141 Noida; Vasundhara, Vaishali, Sihani). Each is placed at its locality centre. 63 tiles come out as served. About half of the ~30 counted kitchens couldn't be placed, so the two Gurugram and two Noida sites are marked "check first".
7. **Site pick.** Greedy maximum coverage: choose the tile whose 7-tile area has the most unserved score, zero those tiles, repeat 10 times. Site names are the nearest Overture neighbourhood point, rewritten as the locality name people use (`DISPLAY` in `analysis.py`).
8. **Sensitivity.** 500 runs with each weight multiplied by a random factor between 0.75 and 1.25 (seed 42); a site "stays" if any pick falls within 1.5 km of it. 8 of 10 sites stay in at least 95% of runs (Malviya Nagar - Saket and Green Park - Hauz Khas 85%, Preet Vihar - Laxmi Nagar 76%). Top 3 stay in the top 3 in 100%, 91% and 58% of runs. Dropping one signal keeps 7-10 of the 10 sites; a 1.5 km kitchen radius keeps 8 of 10.
9. **Protect-bestsellers kitchens.** For each site, the nearest known kitchen area; flagged if within 3.5 km.
10. **Capacity model** (`code/model.py`, mirrored in the page's JavaScript). Orders per day = 545 (about 30,000 a day over about 55 kitchens, Inc42 Sep 2026) x 1.25 edge uplift = 681. Capacity = 4 stations x 60 / 4 min = 60 orders an hour. Hourly shares are my assumption, with lunch and dinner peaks. Orders above 85% of capacity count as "rushed". With the rule on (in any hour above 85%): slow items (15% of orders, 1.75x prep) are hidden and 60% of those customers switch; new dishes (5%, 1.5x prep) are paused and 80% switch; bestsellers (50%) take 15% less time from pre-prep. Result: 72 rushed orders a day become about 6, for about 23 lost orders (3.4%). All of these are labelled assumptions.

## Files

- `index.html` - the whole study, one self-contained page (Leaflet inlined; base map from CARTO)
- `code/fetch_data.py` - downloads population (Meta HRSL via AWS Open Data) and Overture places, land use and boundaries into `raw/` (not stored here; about 50 MB)
- `code/analysis.py` - Part A: grid, signals, score, served areas, greedy pick, sensitivity
- `code/model.py` - Part B: one-kitchen capacity model
- `code/build.py` + `code/template.html` - bakes results into `index.html`
- `data/sites.json`, `data/sensitivity.json`, `data/served_kitchens.json`, `data/capacity_model.json`, `data/tiles.csv` - outputs

Run: `pip install -r code/requirements.txt`, then `npm pack leaflet@1.9.4` into `vendor/` and extract it, then from the repo root `python code/fetch_data.py && python code/analysis.py && python code/model.py && python code/build.py`.

## Sources

- Inc42, 10 Sep 2026: https://inc42.com/buzz/swish-raises-24-mn-to-expand-quick-food-delivery-network/
- Inc42, 13 Sep 2026: https://inc42.com/features/swish-buys-itself-more-time-at-the-quick-food-table/
- TechCrunch, 23 Mar 2026: https://techcrunch.com/2026/03/23/bengaluru-food-startup-swish-raises-38m-in-its-third-round-in-18-months/
- Entrepreneur India, 11 Sep 2026: https://india.entrepreneur.com/business-news/swish-raises-usd-24-mn-led-by-bertelsmann-india-investments
- Swish blog, 30 Apr 2026: https://justswish.in/blog/swish-now-in-gurgaon
- The Tribune, 30 Apr 2026: https://www.tribuneindia.com/news/gurugram/bengalurus-popular-10-minute-food-delivery-service-swish-expands-to-gurugram/
- QuickCommerceMap (independent counts): https://quickcommercemap.com/food/swish/delhi , /gurgaon , /noida , /ghaziabad
- App Store listing: https://apps.apple.com/in/app/id6504881715
- Competitor context: Inc42 (Bistro, Dec 2024), Business Today (Snacc in Noida and Gurugram, Apr 2025; Zepto Cafe closures, May 2025)
- Data: Overture Maps Foundation (places CDLA Permissive 2.0; land use from OpenStreetMap, ODbL), Meta Data for Good HRSL (CC BY 4.0), H3 (Uber), Leaflet, CARTO base map

## Limits

Outside-in and public only. Kitchen coverage is a guess (15 of about 30 NCR kitchens placed, at locality centres). Offices and PGs are undercounted in public place lists. 1 km is a straight line, not a road distance. A high score means the right kind of people are there, not that they'd order from Swish - rents, kitchen space and rider supply aren't in this. With Swish's real kitchen and order data, I'd redo this quickly and the answer would get much sharper.

By Sonam Oberoi, BA (Hons) Geography, Miranda House, University of Delhi.
