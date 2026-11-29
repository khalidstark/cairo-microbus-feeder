"""Export model results for the web app (small JSON)."""
import json, numpy as np, pandas as pd, geopandas as gpd
import econ
from common import *
cl = pd.read_parquet(PROC/"clusters.parquet"); Zb = pd.read_csv(OUT/"hub_zones.csv"); Zp = pd.read_csv(OUT/"hub_zones_premium.csv"); PT = pd.read_parquet(PROC/"pairs_beta_grid.parquet")
tt = pd.read_csv(OUT/"tomtom_pairs.csv")
Zb = Zb.sort_values("rides_day", ascending=False).head(200).reset_index(drop=True)
pm = Zp.set_index("x")
def ll(x, y): s = gpd.GeoSeries(gpd.points_from_xy(x, y), crs=32636).to_crs(4326); return s.x.values, s.y.values
zones = []; arcs = {}
for i, r in Zb.iterrows():
    x = int(r.x); c = cl.iloc[x]
    be = econ.breakeven_fare(r.rides_day, r.ride_km, dict(econ.BASE))
    zones.append(dict(id=x, name=str(r["name"]), lon=round(float(r.lon), 5), lat=round(float(r.lat), 5), rank=int(r["rank"]), alight_day=round(float(r.alight_day)), routes=int(c.n_routes), micro_routes=int(c.n_micro_routes),
        terminating=int(c.n_terminating), metro_dist_m=round(float(r.metro_dist_m)), band_flow=round(float(r.band_flow), 1), rides_day=round(float(r.rides_day), 1), ride_km=round(float(r.ride_km), 2),
        vehicles=int(r.vehicles), profit_month=round(float(r.profit_month)), profit_premium=round(float(pm.loc[x].profit_month)) if x in pm.index else None, selected_premium=bool(pm.loc[x].selected) if x in pm.index else False,
        prob_profit=round(float(r.prob_profit), 3) if "prob_profit" in Zb.columns else None, breakeven_fare=round(float(be), 1), hourly=[round(float(c.get(f"h{h:02d}", 0) or 0)) for h in range(24)]))
    s = PT[PT.x == x].sort_values("f2", ascending=False).head(10)
    lo, la = ll(s.cx.values, s.cy.values)
    tot = float(PT[PT.x == x].f2.sum())
    arcs[x] = [[round(float(a), 5), round(float(b), 5), round(float(f / tot), 4), round(float(d) / 1000, 2)] for a, b, f, d in zip(lo, la, s.f2.values, s.dn.values)]
json.dump(zones, open(WEB/"zones.json", "w"), separators=(",", ":")); json.dump(arcs, open(WEB/"arcs.json", "w"), separators=(",", ":"))
kp = dict(calibration=json.load(open(OUT/"od_calibration.json")), flow_validation=json.load(open(OUT/"flow_validation.json")), mc=json.load(open(OUT/"montecarlo.json")), hub=json.load(open(OUT/"hub_design.json")),
          hub_premium=json.load(open(OUT/"hub_design_premium.json")), interchanges=json.load(open(OUT/"interchanges_meta.json")), circuity=json.load(open(OUT/"circuity.json")),
          econ_base={k: v for k, v in econ.BASE.items()}, fixed_vehicle_month=econ.vehicle_fixed_month(econ.BASE))
import math
def clean(o):
    if isinstance(o, float) and not math.isfinite(o): return None
    if isinstance(o, dict): return {k: clean(v) for k, v in o.items()}
    if isinstance(o, list): return [clean(v) for v in o]
    return o
json.dump(clean(kp), open(WEB/"kpis.json", "w"), indent=1, default=float)
tt["mc"] = tt.x.map(cl["name"].to_dict()); tt.to_json(WEB/"tomtom.json", orient="records")
import os; print({f: os.path.getsize(WEB/f)/1e3 for f in os.listdir(WEB)})
