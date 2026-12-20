"""Part B: one kitchen's orders vs capacity by hour, and what the "protect the bestsellers" rule changes.

Everything here is an ASSUMPTION or a number derived from public reports - none of it is Swish data.
The page (index.html) runs the same maths in the browser so the assumptions can be edited live.
Run:  python code/model.py   ->  data/capacity_model.json
"""
import json

A = {
    # ~30,000 orders a day across ~55 kitchens (Inc42, Sep 2026) = ~545 a day per kitchen, network average
    "orders_per_day_network_avg": 545,
    # a kitchen next to unserved areas gets extra orders from the edge of its zone (my guess: +25%)
    "edge_uplift": 0.25,
    # cooking stations working at the same time in one compact kitchen (my guess)
    "stations": 4,
    # public figure: average prep "under 4 minutes"; I use 4 to be safe
    "avg_prep_min": 4.0,
    # above this share of capacity, I treat orders as rushed (see page for why 85%)
    "protect_threshold": 0.85,
    # share of orders that are the top 10 dishes (my guess; menus are usually top-heavy)
    "bestseller_share": 0.50,
    # slow-to-make, low-margin items: share of orders and how much longer they take than a normal dish
    "slow_share": 0.15, "slow_prep_x": 1.75, "slow_switch": 0.60,
    # new-launch dishes: share of orders, prep multiple, share of customers who pick something else when paused
    "new_share": 0.05, "new_prep_x": 1.5, "new_switch": 0.80,
    # pre-prepping bestseller components before the peak cuts their prep time by this much
    "preprep_cut": 0.15,
}
# share of a day's orders in each hour (my assumption: lunch and dinner peaks, since public reports say
# lunch and dinner are now the biggest occasions). Hours are 8 am to 2 am.
HOURS = [8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 0, 1]
SHARE = [3, 4, 4, 6, 10, 11, 7, 4, 4, 5, 6, 8, 10, 9, 5, 2, 1, 1]


def run(a=A):
    day = a["orders_per_day_network_avg"] * (1 + a["edge_uplift"])
    bs, sl, nw = a["bestseller_share"], a["slow_share"], a["new_share"]
    rest = 1 - bs - sl - nw
    # base dish time t so that the menu average equals avg_prep_min
    t = a["avg_prep_min"] / (bs + rest + sl * a["slow_prep_x"] + nw * a["new_prep_x"])
    cap = a["stations"] * 60 / a["avg_prep_min"]          # orders per hour at full tilt, today
    rows, tot = [], dict(orders=0, rushed_before=0, rushed_after=0, lost=0, hours_protected=0)
    for h, s in zip(HOURS, SHARE):
        o = day * s / 100
        rb = max(0.0, o - a["protect_threshold"] * cap)
        if o > a["protect_threshold"] * cap:               # rule switches on this hour
            switched = o * (sl * a["slow_switch"] + nw * a["new_switch"])
            lost = o * (sl * (1 - a["slow_switch"]) + nw * (1 - a["new_switch"]))
            o2 = o - lost
            # switched customers spread over bestsellers and the rest in proportion
            b2 = o * bs + switched * bs / (bs + rest)
            r2 = o * rest + switched * rest / (bs + rest)
            minutes = b2 * t * (1 - a["preprep_cut"]) + r2 * t
            cap2 = a["stations"] * 60 / (minutes / o2)
            ra = max(0.0, o2 - a["protect_threshold"] * cap2)
            tot["hours_protected"] += 1
        else:
            lost, cap2, ra, o2 = 0.0, cap, rb, o
        rows.append(dict(hour=h, orders=round(o, 1), capacity=round(cap, 1), capacity_protected=round(cap2, 1),
                         rushed_before=round(rb, 1), rushed_after=round(ra, 1), lost=round(lost, 1)))
        tot["orders"] += o; tot["rushed_before"] += rb; tot["rushed_after"] += ra; tot["lost"] += lost
    tot = {k: round(v, 1) for k, v in tot.items()}
    return {"assumptions": a, "hours": HOURS, "share_pct": SHARE, "orders_per_day": round(day),
            "capacity_per_hour": cap, "rows": rows, "totals": tot}


if __name__ == "__main__":
    r = run()
    json.dump(r, open("data/capacity_model.json", "w"), indent=1)
    print(r["orders_per_day"], r["capacity_per_hour"], r["totals"])
    for x in r["rows"]:
        print(x)
