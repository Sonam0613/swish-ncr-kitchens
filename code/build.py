"""Bake the results into one self-contained index.html (Leaflet is inlined; map tiles load from Esri, no key needed).
Run after analysis.py and model.py:  python code/build.py
"""
import json, h3, pandas as pd

TPL = "code/template.html"
OUT = "index.html"
LEAF = "vendor/package/dist/"

# My reading of each site, in my words. Numbers in {braces} are filled from data/sites.json so they
# always match what the code counted.
WHY = {
    "883da10299fffff": ("Greater Kailash II, CR Park, Chiragh Enclave and the edge of Nehru Place. This is the classic South Delhi "
        "catchment: big, settled, well-off households, with M-Block market and CR Park's markets in the middle.",
        "About {population:,} people live in the 7 tiles around it, and there are {food} cafes and restaurants and "
        "{night} bars and lounges within 1 km. Blinkit Bistro lists CR Park among its Delhi areas with the most kitchens. {premium} premium chains (Starbucks, Blue Tokai, Third Wave, Theobroma) "
        "tell me people here already pay extra for convenience and quality. Two DU colleges in Kalkaji and "
        "{offices} offices around Nehru Place add a lunch crowd.",
        "The nearest kitchen I could place is East of Kailash, {km} km away - outside a 1 km delivery zone.",
        "Dinner first, then weekend and late evening. I'd expect bigger baskets and family orders."),
    "883da11409fffff": ("Connaught Place and the streets around it - Barakhamba, Janpath, Shankar Market, Kasturba Gandhi Marg.",
        "CP has the most of almost everything: {food} cafes and restaurants, {night} bars and lounges and {premium} "
        "premium chains within 1 km - the highest counts of any site. {offices} listed offices plus a large commercial "
        "area (about {commercial_pct}% of the tiles is mapped as commercial land) mean a big weekday lunch crowd. Not many "
        "people live here ({population:,} in the 7 tiles), so this is a work-and-go-out site, not a home site.",
        "The nearest kitchen I could place is Shakti Nagar, {km} km away. CP isn't serviceable today.",
        "Weekday lunch from offices, then after-work snacks and late-night orders from people out in CP."),
    "883da102c7fffff": ("Malviya Nagar, Saket (including Saket District Centre), Khirki and Hauz Rani.",
        "About {population:,} people in the 7 tiles, {food} cafes and restaurants within 1 km (one of the highest), "
        "{premium} premium chains around Saket's malls, {night} bars and {coaching} coaching centres. It's a mix of "
        "families, young professionals renting in Malviya Nagar and Khirki, and Saket's offices and malls.",
        "The nearest kitchen I could place is East of Kailash, {km} km away.",
        "Dinner for families and sharers, plus office lunch from Saket District Centre."),
    "883da1060dfffff": ("Noida Sector 18 market and the sectors around it (16, 27, 15A side), including Sector 18 metro.",
        "{offices} offices within 1 km - the most of any site - from the towers around Sector 16 and 18, plus "
        "{coaching} coaching centres, {colleges} colleges and institutes and co-living PGs in Sector 27. {food} cafes "
        "and restaurants show the paying habit is already there. Blinkit Bistro lists Sector 4 next door among its Noida areas with the most kitchens.",
        "The nearest kitchen I could place is Sector 126, {km} km away. But I could only place 3 of the 7 Noida "
        "kitchens, so this one needs checking before anything else.",
        "Weekday office lunch first, then evening orders from PGs and young professionals."),
    "883da1a907fffff": ("Noida Sector 62 - the institutional and IT belt (JIIT, Jaipuria and many IT offices), with housing "
        "societies around it.",
        "{offices} offices within 1 km and about {commercial_pct}% commercial land, {colleges} colleges and institutes "
        "including JIIT and Jaipuria, and girls' and boys' PGs. About {population:,} people in the 7 tiles. Fewer "
        "premium chains ({premium}) and bars ({night}) than South Delhi, so this is more about volume than ticket size. "
        "Blinkit Bistro lists Sector 62 among its Noida areas with the most kitchens, and Indirapuram just across the highway too.",
        "The nearest kitchen I could place is Vaishali (Ghaziabad), {km} km away. Same caveat as Sector 18 - "
        "4 Noida kitchens aren't placed.",
        "Lunch combos for offices, value meals and late-night for students and PG residents."),
    "883da1153dfffff": ("Green Park, Yusuf Sarai, Hauz Khas Village edge and Hauz Khas Apartments, with IIT Delhi and NIFT nearby.",
        "{food} cafes and restaurants and {night} bars within 1 km (Hauz Khas Village is right there), {coaching} "
        "coaching centres (Yusuf Sarai and Green Park have many medical-entrance coaching centres), and student "
        "and young-professional PGs. About {population:,} people in the 7 tiles.",
        "The nearest kitchen I could place is East of Kailash, {km} km away.",
        "Late-night and value orders from students, dinner from young professionals."),
    "883da1181dfffff": ("Sohna Road around Sector 49 - South City II, Malibu Town, Spaze and Omaxe office blocks.",
        "{offices} offices within 1 km, {food} cafes and restaurants and {premium} premium chains, plus brewpubs. A "
        "newer, office-heavy part of Gurugram with gated societies.",
        "The nearest kitchen I could place is Sector 38, {km} km away. I could only place 6 of 14 Gurugram kitchens, "
        "so this site may already be covered - check first.",
        "Office lunch, then dinner for societies."),
    "883da11a9bfffff": ("MG Road, DLF Phase 1, Sector 28 and Sikanderpur.",
        "{food} cafes and restaurants, {night} bars and pubs and {premium} premium chains within 1 km, with "
        "co-living PGs (Zolo, Stanza). Affluent, young and out late.",
        "The nearest kitchen I could place is Sushant Lok I, {km} km away. Gurugram caveat applies - check first.",
        "Evening and late-night, premium snacks and dinner."),
    "883da115edfffff": ("South Extension, Andrews Ganj, Defence Colony edge and the AIIMS side.",
        "About {population:,} people in the 7 tiles, {food} cafes and restaurants, {night} bars, {coaching} coaching "
        "centres (many near AIIMS) and {pgs} PGs and hostels within 1 km. A mix of families and students.",
        "The nearest kitchen I could place is East of Kailash, {km} km away.",
        "Family dinner plus student value meals."),
    "883da11623fffff": ("Karol Bagh, Dev Nagar and the Pusa Road side, between Old Rajinder Nagar and Jhandewalan.",
         "About {population:,} people in the 7 tiles, {food} cafes and restaurants, {coaching} coaching centres and "
         "{colleges} colleges and institutes (Old Rajinder Nagar next door is Delhi's biggest civil-services coaching hub) "
         "and {pgs} PGs and hostels within 1 km - the most PGs of any site. Blinkit Bistro lists Karol Bagh among "
         "its Delhi areas with the most kitchens.",
         "The nearest kitchen I could place is Shakti Nagar, {km} km away.",
         "Value meals and late-night orders from students in PGs, plus market-day lunch. This is my least steady pick - "
         "it stays in the top 10 in about half of my weight tests."),
}

# One line per site for the "answer up front" cards (numbers filled from the data)
ONE = {
    "883da10299fffff": "Affluent South Delhi homes with {food} cafes and restaurants and {premium} premium chains within 1 km, Blinkit Bistro already cooking there, and no Swish kitchen within 1 km - I'd expect strong dinner demand.",
    "883da1060dfffff": "{offices} offices within 1 km (the most of any site), coaching centres and co-living PGs, and a Bistro kitchen area next door - lunch first, then evenings.",
    "883da1a907fffff": "The Noida IT and college belt: {offices} offices, {colleges} colleges and institutes including JIIT, and one of Bistro's top Noida areas - lunch combos and late-night value.",
    "883da11409fffff": "The busiest food and office area in Delhi: {food} cafes and restaurants, {night} bars and {offices} listed offices within 1 km, and not serviceable today.",
}

MENU = {
    "office": ("Office lunch", "Lunch combos and one-bowl meals, ready to go by 12:30, because office orders bunch "
               "into a 12:30-2 pm window and people want one thing that arrives together."),
    "affluent": ("Affluent homes and evenings", "Premium dinner, sharing portions and desserts, because these "
                 "households order for the family and care more about consistency than price."),
    "student": ("Students and PGs", "Value meals and late-night snacks (open till 2 am), because budgets are "
                "tighter, hours are later, and there's often no kitchen in a PG."),
    "family": ("Mixed families", "A wide dinner menu with North Indian staples done the NCR way, because these "
               "areas order as households and compare with the local halwai and dhaba."),
}


def main():
    sites = json.load(open("data/sites.json"))
    sens = json.load(open("data/sensitivity.json"))
    kit = json.load(open("data/served_kitchens.json"))
    cap = json.load(open("data/capacity_model.json"))
    t = pd.read_csv("data/tiles.csv", index_col=0)
    t["pct"] = t.score.rank(pct=True)
    cities = sorted(t.city.unique())
    tiles = []
    for c, r in t.iterrows():
        v = []
        for la, lo in h3.cell_to_boundary(c):
            v += [round((la - 28.3) * 1e4), round((lo - 76.8) * 1e4)]
        tiles.append([v, round(r.score * 1000), int(r.served), cities.index(r.city), int(round(r["pop"], -1)),
                      int(r.office), int(r.college + r.coaching), int(r.pg), int(r.food), int(r.premium), int(r.night),
                      round(r.pct * 100)] + [round(r[f"s_{k}"] * 100) for k in sites["weights"]])
    for s in sites["sites"]:
        c = dict(s["counts"]); c["km"] = s["nearest_kitchen"]["km"]
        c["commercial_pct"] = round(c["commercial_share"] * 100)
        who, signals, unserved, orders = WHY[s["h3"]]
        s["one"] = ONE.get(s["h3"], "").format(**c)
        s["text"] = {"who": who, "signals": signals.format(**c), "unserved": unserved.format(**c), "orders": orders}
        s["menu"] = MENU[s["type"]]
        s["fp"] = [[[round(a, 5), round(b, 5)] for a, b in h3.cell_to_boundary(x)] for x in h3.grid_disk(s["h3"], 1)]
    data = {"cities": cities, "tiles": tiles, "sites": sites, "sens": sens, "kitchens": kit, "cap": cap}
    html = open(TPL, encoding="utf-8").read()
    html = html.replace("/*__LEAFCSS__*/", open(LEAF + "leaflet.css").read())
    html = html.replace("/*__LEAFJS__*/", open(LEAF + "leaflet.js").read())
    html = html.replace("__DATA__", json.dumps(data, separators=(",", ":"), ensure_ascii=False))
    open(OUT, "w", encoding="utf-8").write(html)
    print("wrote", OUT, len(html) // 1024, "KB")


if __name__ == "__main__":
    main()
