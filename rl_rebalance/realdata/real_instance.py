"""Build sim.Instance objects from the preprocessed Citi Bike instance (rl_rebalance/realdata/instance.npz).
REAL: trip counts per (day, hour, origin region, destination region), station coordinates, median trip durations.
ASSUMED (documented in docs/REBALANCING_REAL.md): capacity = 30 docks x stations in region, fleet0 = 50% of capacity at 00:00 each day,
van fleet / van cost / speed, fare, goodwill, overflow cost, road distance = 1.3 x haversine."""
import sys
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[0]))
import sim

TRAIN_DAYS = list(range(0, 24))      # 2024-01-01 .. 01-24
TEST_DAYS = list(range(24, 31))      # 2024-01-25 .. 01-31 (Thu..Wed; includes Sat 27 and Sun 28)
DOCKS_PER_STATION = 30
FLEET_FRAC = 0.5


def haversine_km(lon, lat):
    la, lo = np.radians(lat), np.radians(lon)
    dla = la[:, None] - la[None]; dlo = lo[:, None] - lo[None]
    a = np.sin(dla / 2) ** 2 + np.cos(la)[:, None] * np.cos(la)[None] * np.sin(dlo / 2) ** 2
    return 2 * 6371.0 * np.arcsin(np.sqrt(a))


def params(**kw):
    p = dict(steps_per_hour=4, n_vans=12, van_cap=20, van_speed_kmh=15.0, van_load_min=6.0, van_cost_km=4.0, deadhead=1.0, goodwill=2.0,
             battery=False, swap_cost=0.0, overflow_cost_hour=0.2, noise=False, fee=0.0)
    p.update(kw)
    return sim.SimParams(**p)


def load_raw():
    z = np.load(HERE / "instance.npz", allow_pickle=False)
    return {k: z[k] for k in z.files}


def build(fleet_frac=FLEET_FRAC, fare=3.5, **pkw):
    """Returns (inst_train, inst_test_resample, counts) ; counts (31,24,N,N) realised hourly OD trips.
    inst_train: rates = realised counts of train days (resampled with Poisson), forecast = mean over train days.
    inst_test:  rates = realised counts of test days (Poisson resampling), SAME train forecast (no look-ahead)."""
    z = load_raw()
    cnt = z["counts"].astype(float)
    N = cnt.shape[2]
    dist = 1.3 * haversine_km(z["lon"], z["lat"])
    dist_near = np.maximum(dist, 0.3)
    np.fill_diagonal(dist_near, 0.0)
    dur = z["dur"].copy()
    fb = dist * 60.0 / 10.0               # fallback 10 km/h riding
    dur = np.where(np.isnan(dur), fb, dur)
    lag = np.maximum(1, np.ceil(dur / 15.0)).astype(int)
    cap = DOCKS_PER_STATION * z["n_stations"]
    fleet0 = np.round(fleet_frac * cap).astype(int)
    fc = cnt[TRAIN_DAYS].mean(0)
    kw = dict(names=[str(s) for s in z["names"]], lonlat=np.c_[z["lon"], z["lat"]], cap=cap, fleet0=fleet0, dist_km=dist_near, trip_km=dist,
              fare=np.full(N, fare), trip_lag=lag, rates_fc=fc, params=params(**pkw),
              meta=dict(source="Citi Bike NYC 2024-01, REAL trips; capacities/fleet/van costs ASSUMED"))
    tr = sim.Instance(rates=cnt[TRAIN_DAYS], **kw)
    te = sim.Instance(rates=cnt[TEST_DAYS], **kw)
    return tr, te, cnt
