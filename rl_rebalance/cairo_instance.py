"""Cairo-specific instance (SIMULATED demand: there are NO Cairo trip records).

build() needs the project .venv (geopandas/pyarrow) and writes rl_rebalance/data/cairo_instance.npz (small).
load() needs only numpy and returns a generic sim.Instance.

Demand construction (all of it simulated from the calibrated gravity model):
- hubs: the hubs that are profitable at base in the revealed-behaviour (v2) demand model, the same model as the web app's
  Explore and Plan tabs (analysis_v2/out/hub_zones_v2_revealed.csv, profit_month > 0; 59 hubs, 381 vehicles).
- rides/day per hub: that file's rides_day (alighters x revealed paid last-leg share x ASSUMED share won w = 8% x gravity band factor).
  The fare per ride depends only on ride length and is taken from outputs/hub_zones.csv (same hub, same ride_km).
- outbound destination split: pairs_beta_grid.parquet f2 (base beta) -> each destination cell mapped to the NEAREST SELECTED
  HUB ('region'); dockless trips end in that hub's service catchment and the vehicle is part of that region's inventory.
- return trips (region j -> hub x), volume = outbound * ret_x, ret = board_day/alight_day clipped 0.5-1.5 (design B).
- hourly shape: microbus alighting profile h00..h23 of the interchange (clusters.parquet; flat inside the service window),
  times an ASSUMED commuter shape (AM peak outbound, PM peak return) so that the busiest hour carries ~12% of daily rides
  (the same peak share assumed in docs/OR_MODEL.md). tidal=0 gives the flat profile.
"""
import json
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[1]
DATA = Path(__file__).resolve().parent / "data"


def _shape(h, kind, tidal):
    g = lambda mu, sg: np.exp(-0.5 * ((h - mu) / sg) ** 2)
    if kind == "out":
        return 1 + tidal * (2.2 * g(8.0, 1.3) + 0.6 * g(17.5, 1.5))
    return 1 + tidal * (2.2 * g(17.5, 1.5) + 0.6 * g(8.0, 1.3))


def build(tidal=3.5, fname="cairo_instance.npz"):
    import pandas as pd
    from pyproj import Transformer
    hz = pd.read_csv(ROOT / "analysis_v2/out/hub_zones_v2_revealed.csv")     # v2 revealed-behaviour demand model (w = 8%)
    hz["selected"] = hz.profit_month > 0
    hz = hz.merge(pd.read_csv(ROOT / "outputs/hub_zones.csv")[["x", "fare"]], on="x", how="left")
    cl = pd.read_parquet(ROOT / "data/processed/clusters.parquet")
    pt = pd.read_parquet(ROOT / "data/processed/pairs_beta_grid.parquet")
    sel = hz[hz.selected].reset_index(drop=True)
    N = len(sel)
    tr = Transformer.from_crs("EPSG:4326", "EPSG:32636", always_xy=True)
    hx, hy = tr.transform(sel.lon.values, sel.lat.values)
    P = np.c_[hx, hy]
    d_euc = np.sqrt(((P[:, None] - P[None]) ** 2).sum(-1)) / 1000.0
    dist = d_euc * 1.32
    hc = [f"h{i:02d}" for i in range(24)]
    out = np.zeros((N, N))   # outbound daily trips hub x -> region j
    ret_ratio = np.zeros(N)
    prof = np.zeros((N, 24))
    for a, r in sel.iterrows():
        x = int(r.x)
        c = cl.loc[x]
        ret = float(np.clip(c.board_day / c.alight_day, 0.5, 1.5))
        ret_ratio[a] = ret
        rides_out = r.rides_day / (1 + ret)
        pp = pt[pt.x == x]
        w = pp.f2.values / pp.f2.sum()
        cell = np.c_[pp.cx.values, pp.cy.values]
        dd = np.sqrt(((cell[:, None] - P[None]) ** 2).sum(-1))
        reg = dd.argmin(1)
        for j, wj in zip(reg, w):
            out[a, j] += rides_out * wj
        pr = c[hc].values.astype(float)
        prof[a] = pr / pr.sum()
    # trip km: outbound ride distance per pair: use mean dn of the cells mapping to j (fallback hub distance)
    trip_km = np.full((N, N), 2.3)
    for a, r in sel.iterrows():
        pp = pt[pt.x == int(r.x)]
        cell = np.c_[pp.cx.values, pp.cy.values]
        reg = np.sqrt(((cell[:, None] - P[None]) ** 2).sum(-1)).argmin(1)
        for j in np.unique(reg):
            m = reg == j
            trip_km[a, j] = np.average(pp.dn.values[m] * 1.0, weights=pp.f2.values[m]) / 1000.0
            trip_km[j, a] = trip_km[a, j] if trip_km[j, a] == 2.3 else trip_km[j, a]
    np.fill_diagonal(trip_km, np.where(np.diag(trip_km) == 2.3, 2.3, np.diag(trip_km)))
    ret_flow = out.T * ret_ratio[None, :]        # region j -> hub x : out[x,j]*ret_x  => ret[j_idx, x_idx]
    hours = np.arange(24)
    rates = np.zeros((24, N, N))
    for h in range(24):
        so = _shape(h, "out", tidal)
        sr = _shape(h, "ret", tidal)
        rates[h] += out * (prof[:, h] * so)[:, None]
        rates[h] += ret_flow * (prof.T[h][None, :] * sr)      # return profile = profile of the destination hub x
    # normalise so each hub's daily volume equals the design (shape factor changes the mean): rescale by total
    tot_design = sel.rides_day.sum()
    rates *= tot_design / rates.sum()
    cap = np.maximum(8, np.ceil(1.5 * sel.vehicles.values)).astype(int)
    meta = dict(source="SIMULATED from the v2 revealed-behaviour demand model (assumed share won 8%) and the calibrated gravity model; no Cairo trip records", demand_model="v2_revealed_w8", tidal=tidal, n_hubs=N,
                rides_day=float(rates.sum()), peak_hour_share=float(rates.sum((1, 2)).max() / rates.sum()),
                fleet=int(sel.vehicles.sum()))
    DATA.mkdir(exist_ok=True)
    np.savez_compressed(DATA / fname, names=sel.name.astype(str).values.astype("U80"), lon=sel.lon.values, lat=sel.lat.values, xid=sel.x.values,
                        cap=cap, fleet0=sel.vehicles.values, rates=rates, dist=dist, trip_km=trip_km, fare=sel.fare.values,
                        profit_month=sel.profit_month.values, rides_day=sel.rides_day.values, meta=json.dumps(meta))
    return meta


def load(params=None, fname="cairo_instance.npz"):
    from sim import Instance, SimParams
    z = np.load(DATA / fname, allow_pickle=False)
    meta = json.loads(str(z["meta"]))
    return Instance(names=[str(s) for s in z["names"]], lonlat=np.c_[z["lon"], z["lat"]], cap=z["cap"], fleet0=z["fleet0"],
                    rates=z["rates"], dist_km=z["dist"], trip_km=z["trip_km"], fare=z["fare"], params=params or SimParams(), meta=meta)


if __name__ == "__main__":
    import sys
    t = float(sys.argv[1]) if len(sys.argv) > 1 else 3.5
    print(build(t, "cairo_instance.npz" if t == 3.5 else f"cairo_instance_tidal{t:g}.npz"))


def scenarios(inst):
    """Held-out scenarios. surge: x1.8 departures at the 5 busiest hubs 13:00-16:00 (e.g. a campus event, NOT forecast);
    outage: the busiest hub closed all day (policies see the open mask; its fleet is moved to the nearest open hub overnight)."""
    order = np.argsort(-inst.rates.sum((0, 1, 3)))
    return {"base": None,
            "surge": dict(surge=dict(hubs=[int(i) for i in order[:5]], hours=(13, 16), mult=1.8)),
            "outage": dict(outage=int(order[0]))}
