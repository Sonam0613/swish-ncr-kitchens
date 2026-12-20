"""Part A: build the tile grid, count the demand signals in each tile, score it, mark likely-served
areas, pick the next kitchen sites, and test how sensitive the picks are to the weights.

Run after fetch_data.py:  python code/analysis.py
Writes data/tiles.csv, data/sites.json, data/sensitivity.json, data/served_kitchens.json
"""
import json, re
import numpy as np, pandas as pd, pyarrow.parquet as pq, shapely, h3, rasterio
from shapely.ops import unary_union

RES = 8                 # H3 resolution 8: tiles of about 0.74 km2
KITCHEN_RADIUS_KM = 1.0 # public reports: kitchens serve about 1 km
N_SITES = 10
MIN_CONF = 0.4          # Overture place confidence cut-off, to drop junk listings
BBOX = (76.83, 28.38, 77.56, 28.90)

# ---- All the weights live here (they must add to 1) ----
WEIGHTS = {
    "population": 0.25,  # no people, no orders
    "offices":    0.20,  # weekday lunch, the biggest occasion
    "students":   0.15,  # colleges, coaching centres, PGs and hostels: no kitchen, late hours
    "food_habit": 0.15,  # cafes and QSRs: people here already pay for food
    "affluence":  0.10,  # premium chains as a proxy for spending power
    "nightlife":  0.10,  # bars, pubs, lounges: late-night orders
    "competitors": 0.05, # Blinkit Bistro / Zepto Cafe areas: proven quick-food demand. PARTIAL list (21 of ~100
                         # outlets), and a missing name doesn't mean no outlet, so it only gets a small say
}

# ---- Likely-served kitchen areas (ESTIMATE). Areas from public sources, coordinates are locality centres. ----
# Sources: Swish blog + The Tribune (Gurugram launch, 30 Apr 2026); QuickCommerceMap's independent count of
# kitchens shown in the public app (Delhi 5, Gurugram 14, Noida 7, Ghaziabad 4; only some areas are named).
KITCHENS = [
    ("Shakti Nagar", "Delhi", 28.6793, 77.1945),
    ("East of Kailash", "Delhi", 28.5570, 77.2446),
    ("Janakpuri", "Delhi", 28.6219, 77.0875),
    ("Golf Course Road (Sector 53-54)", "Gurugram", 28.4418, 77.1040),
    ("Sushant Lok I", "Gurugram", 28.4642, 77.0767),
    ("Udyog Vihar", "Gurugram", 28.4992, 77.0845),
    ("Sector 24 (DLF Phase 3)", "Gurugram", 28.4945, 77.1013),
    ("Sector 14", "Gurugram", 28.4738, 77.0472),
    ("Sector 38", "Gurugram", 28.4351, 77.0404),
    ("Sector 104", "Noida", 28.5400, 77.3720),
    ("Sector 126", "Noida", 28.5430, 77.3320),
    ("Sector 141", "Noida", 28.5010, 77.4190),
    ("Vasundhara", "Ghaziabad", 28.6620, 77.3733),
    ("Vaishali", "Ghaziabad", 28.6472, 77.3347),
    ("Sihani", "Ghaziabad", 28.6550, 77.4550),
]
# ---- Competitor areas (PARTIAL). QuickCommerceMap's independent count of what the Bistro and Zepto Cafe apps
# show publicly names only the top ~3 areas per city ("the areas with the most kitchens"), 21 areas in all,
# out of about 53 Bistro kitchens and 44+ Zepto Cafes in NCR. Coordinates are locality centres (estimate).
COMPETITORS = [
    ("Bistro", "Karol Bagh", 28.6530, 77.1890), ("Bistro", "Lajpat Nagar", 28.5661, 77.2433),
    ("Bistro", "Chittaranjan Park", 28.5388, 77.2492),
    ("Bistro", "Sector 24, Gurugram", 28.4945, 77.1013), ("Bistro", "Sector 56, Gurugram", 28.4253, 77.0985),
    ("Bistro", "Sector 62, Gurugram", 28.4077, 77.0824),
    ("Bistro", "Sector 62, Noida", 28.6211, 77.3643), ("Bistro", "Sector 4, Noida", 28.5850, 77.3190),
    ("Bistro", "Sector 45, Noida", 28.5510, 77.3530),
    ("Bistro", "Indirapuram", 28.6400, 77.3680), ("Bistro", "Vaishali", 28.6472, 77.3347),
    ("Bistro", "Gaur City", 28.6105, 77.4254),
    ("Zepto Cafe", "Dilshad Garden", 28.6807, 77.3221), ("Zepto Cafe", "Ghitorni", 28.4935, 77.1490),
    ("Zepto Cafe", "Kirti Nagar", 28.6533, 77.1418),
    ("Zepto Cafe", "Palam Vihar", 28.5055, 77.0382), ("Zepto Cafe", "Nathupur", 28.4895, 77.0999),
    ("Zepto Cafe", "Sector 38, Gurugram", 28.4351, 77.0404),
    ("Zepto Cafe", "Bahlolpur, Noida", 28.6120, 77.3920), ("Zepto Cafe", "Sector 142, Noida", 28.4975, 77.4135),
    ("Zepto Cafe", "Sector 117, Noida", 28.5800, 77.3960),
    ("Zepto Cafe", "Gaur City", 28.6105, 77.4254), ("Zepto Cafe", "Crossing Republic", 28.6290, 77.4380),
    ("Zepto Cafe", "Gyan Khand, Indirapuram", 28.6430, 77.3680),
]
COMP_RADIUS_KM = 1.5
KITCHEN_COUNTS = {"Delhi": 5, "Gurugram": 14, "Noida": 7, "Ghaziabad": 4, "Faridabad": 0}

# Plain locality names for the picked tiles (the auto-name is the nearest Overture neighbourhood point,
# which is sometimes a small village or block name people wouldn't search for). Keyed by the site's tile.
DISPLAY = {
    "883da10299fffff": "Greater Kailash II - CR Park",
    "883da11409fffff": "Connaught Place",
    "883da102c7fffff": "Malviya Nagar - Saket",
    "883da1060dfffff": "Noida Sector 18",
    "883da1a907fffff": "Noida Sector 62",
    "883da1153dfffff": "Green Park - Hauz Khas",
    "883da1181dfffff": "Gurugram Sector 49 - Sohna Road",
    "883da11a9bfffff": "Gurugram Sector 28 - MG Road",
    "883da115edfffff": "South Extension - Andrews Ganj",
    "883da114d5fffff": "Preet Vihar - Laxmi Nagar",
    "883da11623fffff": "Karol Bagh",
}
CONFIDENCE = {  # how sure I am that an area is really unserved, from how many of the city's kitchens I could place
    "Delhi": "Fairly sure (3 of 5 Delhi kitchens placed)",
    "Noida": "Check first (3 of 7 Noida kitchens placed)",
    "Gurugram": "Check first (6 of 14 Gurugram kitchens placed)",
    "Ghaziabad": "Fairly sure (3 of 4 Ghaziabad kitchens placed)",
    "Faridabad": "Fairly sure (no Swish kitchens reported)",
}
PROTECT_KM = 3.5  # an existing kitchen this close to a top unserved site is likely getting overflow orders


def site_type(sig):
    """The launch menu angle follows whichever customer group stands out most around the site."""
    if sig["offices"] >= 0.95:
        return "office"
    if sig["affluence"] >= 0.8:
        return "affluent"
    if sig["students"] >= 0.8:
        return "student"
    return "family"


PREMIUM = r"starbucks|blue tokai|third wave|costa coffee|tim hortons|nature'?s basket|foodhall|le marche|modern bazaar|smoke house deli|theobroma|haagen|burma burma|\bsocial$|dirty martini|perch|subko|araku|\bkylin\b|farzi|hard rock|bombay brasserie|diggin|cafe delhi heights|big chill|olive bar|yeti|mamagoto"
PG_RE = r"\bP\.?G\.?\b|paying guest|\bhostel|co-?living|\bzolo\b|stanza living|your-space|settl\.|\bhelloworld\b"
PG_EXCL = r"hospital|institute|training|medical|clinic|nursing"


def km(lat1, lon1, lat2, lon2):
    p = np.pi / 180
    a = np.sin((lat2 - lat1) * p / 2) ** 2 + np.cos(lat1 * p) * np.cos(lat2 * p) * np.sin((lon2 - lon1) * p / 2) ** 2
    return 12742 * np.arcsin(np.sqrt(a))


def region():
    a = pq.read_table("raw/division_area.parquet").to_pandas()
    a["name"] = a.names.map(lambda n: n["primary"])
    a["g"] = shapely.from_wkb(a.geometry)
    keep = a[((a.subtype == "region") & (a.name == "Delhi")) |
             ((a.subtype == "county") & a.name.isin(["Gurugram", "Gautam Buddha Nagar", "Ghaziabad", "Faridabad"]))]
    city = {}
    for r in keep.itertuples():
        city[{"Delhi": "Delhi", "Gurugram": "Gurugram", "Gautam Buddha Nagar": "Noida",
              "Ghaziabad": "Ghaziabad", "Faridabad": "Faridabad"}[r.name]] = shapely.intersection(r.g, shapely.box(*BBOX))
    return city


def cells_for(city):
    rows = []
    for name, poly in city.items():
        polys = list(poly.geoms) if poly.geom_type == "MultiPolygon" else [poly]
        for p in polys:
            for c in h3.geo_to_cells(p.__geo_interface__, RES):
                rows.append((c, name))
    df = pd.DataFrame(rows, columns=["h3", "city"]).drop_duplicates("h3")
    ll = np.array([h3.cell_to_latlng(c) for c in df.h3])
    df["lat"], df["lon"] = ll[:, 0], ll[:, 1]
    return df.set_index("h3")


def raster_to_cells(path):
    with rasterio.open(path) as s:
        a = s.read(1); t = s.transform
    r, c = np.nonzero(a > 0)
    lon, lat = rasterio.transform.xy(t, r, c)
    cells = [h3.latlng_to_cell(y, x, RES) for y, x in zip(lat, lon)]
    return pd.Series(a[r, c], index=cells).groupby(level=0).sum()


def load_places():
    t = pq.read_table("raw/places.parquet").to_pandas()
    t["name"] = t.names.map(lambda n: n["primary"] if n is not None else "").fillna("")
    t["cat"] = t.taxonomy.map(lambda x: x["primary"] if x is not None else "").fillna("")
    g = shapely.from_wkb(t.geometry)
    t["lon"], t["lat"] = shapely.get_x(g), shapely.get_y(g)
    t = t[(t.confidence >= MIN_CONF) | t.name.str.contains("stanza living", case=False)]
    t = t[t.operating_status.fillna("open") == "open"].copy()
    t = t[~t.name.str.contains(r"\boyo\b", case=False, regex=True)]  # leave out OYO listings entirely (conflict of interest)
    b = t.basic_category.fillna("")
    kind = pd.Series("", index=t.index)
    kind[t.cat.isin(["corporate_or_business_office", "coworking_space", "software_development",
                     "information_technology_company"])] = "office"
    kind[t.cat.isin(["college_university"])] = "college"
    kind[t.cat.isin(["tutoring_service", "computer_coaching"])] = "coaching"
    pg = (t.cat == "hostel") | t.name.str.contains(PG_RE, case=False, regex=True)
    pg &= ~t.name.str.contains(PG_EXCL, case=False, regex=True)
    kind[pg] = "pg"
    kind[b.isin(["restaurant", "casual_eatery", "cafe", "fast_food_restaurant"]) |
         t.cat.isin(["coffee_shop", "bakery", "food_court"])] = "food"
    kind[t.cat.isin(["bar", "pub", "cocktail_bar", "hookah_bar", "beer_bar", "lounge", "dance_club",
                     "gastropub", "brewery", "wine_bar", "night_club"])] = "night"
    t["kind"] = kind
    t["premium"] = t.name.str.contains(PREMIUM, case=False, regex=True) & kind.isin(["food", "night"])
    t = t[(t.kind != "") | t.premium]
    t["h3"] = [h3.latlng_to_cell(y, x, RES) for y, x in zip(t.lat, t.lon)]
    return t


def commercial_share(cells):
    """Share of each tile covered by OSM land use = commercial (office/business areas), via Overture base theme."""
    l = pq.read_table("raw/land_use.parquet").to_pandas()
    l = l[l["class"].isin(["commercial"])]
    g = shapely.from_wkb(l.geometry)
    g = g[shapely.get_type_id(g) >= 3]
    share = pd.Series(0.0, index=cells.index)
    tree = shapely.STRtree(g)
    hexes = {c: shapely.Polygon([(x, y) for y, x in h3.cell_to_boundary(c)]) for c in cells.index}
    for c, hx in hexes.items():
        idx = tree.query(hx, predicate="intersects")
        if len(idx):
            share[c] = shapely.area(shapely.intersection(unary_union(g[idx]), hx)) / hx.area
    return share


def norm(s):
    """Rank every tile on a signal from 0 (lowest) to 1 (highest). Tiles with none of it get 0.
    Ranks put every signal on the same footing, so a 20% weight really is 20% of the say,
    and one extreme tile (like CP's hundreds of restaurants) can't flatten the rest."""
    r = s.rank(pct=True, method="average")
    r[s <= 0] = 0
    return r


def build():
    city = region()
    cells = cells_for(city)
    cells["pop"] = raster_to_cells("raw/hrsl_general.tif").reindex(cells.index).fillna(0)
    cells["youth"] = raster_to_cells("raw/hrsl_youth_15_24.tif").reindex(cells.index).fillna(0)
    P = load_places()
    P = P[P.h3.isin(cells.index)]
    for k in ["office", "college", "coaching", "pg", "food", "night"]:
        cells[k] = P[P.kind == k].groupby("h3").size().reindex(cells.index).fillna(0)
    cells["premium"] = P[P.premium].groupby("h3").size().reindex(cells.index).fillna(0)
    cells["commercial_share"] = commercial_share(cells)
    cells["competitors"] = 0.0
    for _, _, la, lo in COMPETITORS:   # named competitor areas within 1.5 km of the tile centre
        cells["competitors"] += (km(cells.lat.values, cells.lon.values, la, lo) <= COMP_RADIUS_KM).astype(float)
    return cells, P


def signals(cells):
    S = pd.DataFrame(index=cells.index)
    S["population"] = norm(cells["pop"])
    S["offices"] = (norm(cells.office) + norm(cells.commercial_share)) / 2
    S["students"] = (norm(cells.college + cells.coaching) + norm(cells.pg)) / 2
    S["food_habit"] = norm(cells.food)
    S["competitors"] = norm(cells.competitors)
    S["affluence"] = norm(cells.premium)
    S["nightlife"] = norm(cells.night)
    return S


def score(S, w):
    return sum(S[k] * v for k, v in w.items()) / sum(w.values())


def served_mask(cells, radius=KITCHEN_RADIUS_KM):
    m = np.zeros(len(cells), bool)
    for _, _, la, lo in KITCHENS:
        m |= km(cells.lat.values, cells.lon.values, la, lo) <= radius
    return pd.Series(m, index=cells.index)


def footprint(c):
    """A kitchen's 1 km area ~ the tile plus its 6 neighbours (neighbour centres are ~0.8 km away)."""
    return h3.grid_disk(c, 1)


_NB = {}


def neighbours(cells):
    """Index matrix: for each tile, the row numbers of itself and its 6 neighbours (-1 if outside the region)."""
    key = id(cells.index)
    if key not in _NB:
        pos = {c: i for i, c in enumerate(cells.index)}
        _NB[key] = np.array([[pos.get(x, -1) for x in sorted(footprint(c))] + [-1] * (7 - len(footprint(c)))
                             for c in cells.index])
    return _NB[key]


def greedy(cells, sc, served, n=N_SITES):
    """Pick the tile whose 1 km area holds the most unserved demand, zero that area out, repeat."""
    nb = neighbours(cells)
    u = np.append((sc * (~served)).values.astype(float), 0.0)  # extra 0 slot for the -1 index
    picks = []
    for _ in range(n):
        tot = u[nb].sum(1)
        i = int(tot.argmax())
        picks.append((cells.index[i], float(tot[i])))
        u[nb[i][nb[i] >= 0]] = 0
    return picks


def name_for(lat, lon, pts):
    d = km(pts.lat.values, pts.lon.values, lat, lon)
    pref = pts.assign(d=d)
    near = pref[pref.d < 1.2].sort_values(["rank", "d"])
    main = near.iloc[0] if len(near) else pref.sort_values("d").iloc[0]
    others = [n for n in pref[pref.d < 1.0].sort_values("d").name.tolist() if n != main["name"]]
    seen, out = set(), []
    for n in others:
        if n.lower() not in seen and not re.match(r"^(block|pocket|sector \d+ ?[a-z]?$)", n.lower()):
            seen.add(n.lower()); out.append(n)
    return main["name"], out[:5]


def main():
    cells, P = build()
    S = signals(cells)
    sc = score(S, WEIGHTS)
    served = served_mask(cells)
    cells = cells.join(S.add_prefix("s_"))
    cells["score"] = sc
    cells["served"] = served

    pts = pq.read_table("raw/division_points.parquet").to_pandas()
    pts["name"] = pts.names.map(lambda n: n["primary"])
    g = shapely.from_wkb(pts.geometry); pts["lon"], pts["lat"] = shapely.get_x(g), shapely.get_y(g)
    pts["rank"] = pts.subtype.map({"macrohood": 0, "locality": 1, "neighborhood": 2, "microhood": 3})

    picks = greedy(cells, sc, served)
    total_unserved = float((sc * ~served).sum())
    sites = []
    for i, (c, val) in enumerate(picks, 1):
        lat, lon = h3.cell_to_latlng(c)
        fp = [x for x in footprint(c) if x in cells.index]
        # counts within 1 km of the site centre, straight from the place list (not tile sums)
        d = km(P.lat.values, P.lon.values, lat, lon); near = P[d <= 1.0]
        f = cells.loc[fp]
        name, also = name_for(lat, lon, pts)
        kd = [(k[0], k[1], float(km(lat, lon, k[2], k[3]))) for k in KITCHENS]
        nk = min(kd, key=lambda x: x[2])
        def top(kind, n=4):
            x = near[near.kind == kind].sort_values("confidence", ascending=False).name
            x = x[x.str.len() < 48].drop_duplicates()
            return x.head(n).tolist()
        cnt = {
            "population": int(round(f["pop"].sum(), -2)),
            "youth_share": round(float(f.youth.sum() / max(f["pop"].sum(), 1)), 3),
            "offices": int((near.kind == "office").sum()),
            "commercial_share": round(float(f.commercial_share.mean()), 3),
            "colleges": int((near.kind == "college").sum()),
            "coaching": int((near.kind == "coaching").sum()),
            "pgs": int((near.kind == "pg").sum()),
            "food": int((near.kind == "food").sum()),
            "premium": int(near.premium.sum()),
            "night": int((near.kind == "night").sum()),
            "competitors": [f"{b} {a}" for b, a, la2, lo2 in COMPETITORS if km(lat, lon, la2, lo2) <= COMP_RADIUS_KM],
        }
        sig = f[[f"s_{k}" for k in WEIGHTS]].mean().rename(lambda s: s[2:]).round(3).to_dict()
        sites.append({
            "rank": i, "h3": c, "lat": round(lat, 5), "lon": round(lon, 5), "name": name, "also": also,
            "city": cells.loc[c, "city"], "unserved_demand": round(val, 3),
            "share_of_unserved": round(val / total_unserved, 4),
            "counts": cnt, "signals": sig,
            "examples": {"colleges": top("college"), "offices": top("office"), "pgs": top("pg", 3),
                         "night": top("night", 3), "premium": near[near.premium].name.drop_duplicates().head(4).tolist()},
            "nearest_kitchen": {"name": nk[0], "city": nk[1], "km": round(nk[2], 1)},
            "type": site_type(sig), "confidence": CONFIDENCE[cells.loc[c, "city"]],
            "display": DISPLAY.get(c, name),
        })

    # sensitivity: 500 random weight sets, each weight moved up or down by up to 25%
    rng = np.random.default_rng(42)
    base = [(s["lat"], s["lon"]) for s in sites]
    hits = np.zeros(len(sites)); top3 = np.zeros(3); runs = 500
    for _ in range(runs):
        w = {k: v * rng.uniform(0.75, 1.25) for k, v in WEIGHTS.items()}
        pk = greedy(cells, score(S, w), served)
        ll = np.array([h3.cell_to_latlng(c) for c, _ in pk])
        for j, (la, lo) in enumerate(base):
            if (km(ll[:, 0], ll[:, 1], la, lo) <= 1.5).any(): hits[j] += 1
        for j in range(3):
            if (km(ll[:3, 0], ll[:3, 1], base[j][0], base[j][1]) <= 1.5).any(): top3[j] += 1
    drop = {}
    for k in WEIGHTS:
        w = {a: b for a, b in WEIGHTS.items() if a != k}
        pk = greedy(cells, score(S, w), served)
        ll = np.array([h3.cell_to_latlng(c) for c, _ in pk])
        drop[k] = int(sum((km(ll[:, 0], ll[:, 1], la, lo) <= 1.5).any() for la, lo in base))
    for j, s in enumerate(sites):
        s["stays_in_top10_pct"] = round(100 * hits[j] / runs)
    sens = {"runs": runs, "range": "each weight x U(0.75, 1.25)", "match_km": 1.5,
            "stays_in_top10_pct": [round(100 * h / runs) for h in hits],
            "top3_stay_in_top3_pct": [round(100 * h / runs) for h in top3],
            "drop_one_signal_sites_kept_of_10": drop}

    # sensitivity on the kitchen radius (1.5 km is the upper public estimate)
    served15 = served_mask(cells, 1.5)
    pk = greedy(cells, sc, served15)
    ll = np.array([h3.cell_to_latlng(c) for c, _ in pk])
    sens["radius_1p5km_sites_kept_of_10"] = int(sum((km(ll[:, 0], ll[:, 1], la, lo) <= 1.5).any() for la, lo in base))

    # protect-bestsellers kitchens: the known kitchen nearest each top site (edge-of-coverage pull)
    protect = {}
    for s in sites:
        k = s["nearest_kitchen"]
        if k["km"] <= PROTECT_KM:
            protect.setdefault(k["name"], []).append(s["rank"])

    cells.round(4).to_csv("data/tiles.csv")
    json.dump({"weights": WEIGHTS, "radius_km": KITCHEN_RADIUS_KM, "total_unserved": round(total_unserved, 2),
               "n_tiles": len(cells), "n_served_tiles": int(served.sum()), "sites": sites,
               "by_city": cells.groupby("city").agg(tiles=("score", "size"), pop=("pop", "sum"),
                    unserved=("score", lambda x: float((x * ~cells.loc[x.index, "served"]).sum()))).round(1).reset_index().to_dict("records"),
               "place_counts": P.kind.value_counts().to_dict() | {"premium": int(P.premium.sum())}},
              open("data/sites.json", "w"), indent=1, ensure_ascii=False)
    json.dump(sens, open("data/sensitivity.json", "w"), indent=1)
    json.dump({"kitchens": [dict(zip(["area", "city", "lat", "lon"], k)) for k in KITCHENS],
               "kitchen_counts": KITCHEN_COUNTS,
               "competitors": [dict(zip(["brand", "area", "lat", "lon"], k)) for k in COMPETITORS], "protect": protect, "protect_km": PROTECT_KM}, open("data/served_kitchens.json", "w"), indent=1)
    for s in sites:
        print(s["rank"], s["name"], s["city"], s["unserved_demand"], s["counts"], s["nearest_kitchen"], s["stays_in_top10_pct"])
    print(sens); print(protect)


if __name__ == "__main__":
    main()
