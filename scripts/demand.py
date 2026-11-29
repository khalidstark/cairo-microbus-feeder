"""Demand library: X (stop cluster) -> Y (500 m super-cell) onward flows in the 1.5-3 km band, not directly served.
Periods tie demand to microbus frequencies: AM/mid/PM alighting from the GTFS hourly profile use different attraction vectors
(AM: jobs/education POIs, PM: residential population, mid: mix) - a tidal model."""
import numpy as np, pandas as pd, json
import gravity
from common import *
CIRC = json.load(open(OUT/"circuity.json"))["median"] if (OUT/"circuity.json").exists() else 1.32
PER = dict(am=range(7, 10), mid=range(10, 16), pm=range(16, 20))
def attr_vectors(gr, mode="tidal", w_home_in_work=0.15):
    pop = gr["pop"].values; poi = gr.A_poi.values
    if mode == "pop_only": return dict(am=pop, mid=pop, pm=pop)
    if mode == "poi_only": return dict(am=poi + 1e-6, mid=poi + 1e-6, pm=poi + 1e-6)
    if mode == "uniform": u = np.ones(len(gr)); return dict(am=u, mid=u, pm=u)
    if mode == "cal":   # attraction weights from the OD maximum-likelihood fit: jobs + wp*pop + wj*poi (each normalised to unit sum)
        c = json.load(open(OUT/"od_calibration.json"))["mix"]["params"]; jb = gr["jobs"].values
        work = jb / jb.sum() + c[1] * pop / pop.sum() + c[2] * poi / poi.sum()
        sc_ = pop.sum()
        return dict(am=work, mid=0.5 * work + 0.5 * pop / pop.sum(), pm=pop / pop.sum() + 0.15 * work)
    work = poi + w_home_in_work * pop           # destinations of AM alighters: jobs/education/health + some residential
    return dict(am=work, mid=0.5 * work + 0.5 * pop, pm=pop + 0.15 * poi)
def period_O(cl):
    h = cl[[f"h{k:02d}" for k in range(24)]].fillna(0).values
    o = {p: h[:, list(r)].sum(1) for p, r in PER.items()}
    o["other"] = h.sum(1) - sum(o.values())
    return o
def flows(beta, kind="exp", attr="tidal", band=(1500, 3000), circ=None, d_floor=250.0):
    circ = circ or CIRC
    cl, gr, i, j, d, direct = gravity.load()
    av = attr_vectors(gr, attr); Op = period_O(cl)
    T = np.zeros(len(i)); Tall = np.zeros(len(i))
    for p, O in Op.items():
        a = av.get(p, av["mid"])
        t, _ = gravity.fit_flows(beta, kind, Dattr=a, O=O, d_floor=d_floor)
        Tall += t
    dn = d * circ
    inb = (dn >= band[0]) & (dn <= band[1]) & ~direct
    return dict(T=Tall, i=i, j=j, d=d, dn=dn, inband=inb, direct=direct, cl=cl, gr=gr)
def pairs(F, ysize=500):
    """Aggregate in-band flows to X x Y-supercell pairs."""
    gr, cl = F["gr"], F["cl"]; m = F["inband"]
    iy = (gr.ix.values[F["i"][m]] // 2) * 100000 + (gr.iy.values[F["i"][m]] // 2)
    df = pd.DataFrame(dict(x=F["j"][m], ysc=iy, f=F["T"][m], d=F["dn"][m], cell=F["i"][m]))
    g = df.groupby(["x", "ysc"]).apply(lambda s: pd.Series(dict(flow=s.f.sum(), dn=np.average(s.d, weights=s.f + 1e-9),
            lon_cell=np.average(gr.x.values[s.cell], weights=s.f + 1e-9), lat_cell=np.average(gr.y.values[s.cell], weights=s.f + 1e-9)))).reset_index()
    return g
