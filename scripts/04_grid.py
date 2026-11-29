"""250 m grid over Greater Cairo: WorldPop population, OSM attractors, route-sets within 300 m (direct service)."""
import pandas as pd, numpy as np, geopandas as gpd, rasterio, json
from rasterio.windows import from_bounds
from scipy import sparse
from scipy.spatial import cKDTree
from common import *
CELL = 250
tif = rasterio.open(RAW/"egy_ppp_2020_constrained.tif")
w = from_bounds(W, S, E, N, tif.transform); arr = tif.read(1, window=w, masked=True).filled(0).astype("float64"); tr = tif.window_transform(w)
ny, nx = arr.shape
cols, rows_ = np.meshgrid(np.arange(nx), np.arange(ny))
lon = tr.c + (cols + .5) * tr.a; lat = tr.f + (rows_ + .5) * tr.e
p = gpd.GeoSeries(gpd.points_from_xy(lon.ravel(), lat.ravel()), crs=4326).to_crs(32636)
pop = pd.DataFrame({"x": p.x.values, "y": p.y.values, "pop": arr.ravel()}); pop = pop[pop["pop"] > 0]
print("WorldPop cells >0:", len(pop), "total", pop["pop"].sum())
pop["ix"] = (pop.x // CELL).astype(int); pop["iy"] = (pop.y // CELL).astype(int)
grid = pop.groupby(["ix","iy"])["pop"].sum().reset_index()
poi = pd.read_parquet(PROC/"osm_attractors.parquet"); poi = poi[poi.cat != "pt_station"]
pg = gpd.GeoSeries(gpd.points_from_xy(poi.lon, poi.lat), crs=4326).to_crs(32636); poi["x"], poi["y"] = pg.x.values, pg.y.values
poi["ix"] = (poi.x // CELL).astype(int); poi["iy"] = (poi.y // CELL).astype(int)
cnt = poi.pivot_table(index=["ix","iy"], columns="cat", values="osm_id", aggfunc="count", fill_value=0).add_prefix("n_").reset_index()
grid = grid.merge(cnt, on=["ix","iy"], how="outer").fillna(0)
grid["x"] = (grid.ix + .5) * CELL; grid["y"] = (grid.iy + .5) * CELL
# attraction weights: person-trips attracted per object per day (ASSUMPTION, FLAGGED; swept in sensitivity)
WGT = dict(university=3000, college=800, hospital=2000, clinic=100, school=600, mall_retail=1500, market=800, government=1000,
           office_commercial=150, industrial=300, worship_major=300, tourism=500, bank=80, supermarket=200, stadium_sports=200)
grid["A_poi"] = sum(grid.get("n_"+k, 0) * v for k, v in WGT.items())
# direct-service routes within 300 m
R = pd.read_parquet(PROC/"route_stop_alight.parquet"); cl = pd.read_parquet(PROC/"clusters.parquet")
rid = {r: i for i, r in enumerate(sorted(R.route.unique()))}
cr = R.drop_duplicates(["cl","route"])[["cl","route"]]
Xr = sparse.csr_matrix((np.ones(len(cr)), (cr.cl.map(dict(zip(cl.cl, range(len(cl))))).values, cr.route.map(rid).values)), shape=(len(cl), len(rid)))
t = cKDTree(np.c_[cl.x, cl.y]); near = t.query_ball_point(np.c_[grid.x, grid.y], 300)
ri, ci = [], []
for i, ns in enumerate(near):
    for n in ns: ri.append(i); ci.append(n)
Cc = sparse.csr_matrix((np.ones(len(ri)), (ri, ci)), shape=(len(grid), len(cl)))
Cr = (Cc @ Xr); Cr.data[:] = 1
sparse.save_npz(PROC/"cell_routes.npz", Cr.tocsr()); sparse.save_npz(PROC/"cluster_routes.npz", Xr.tocsr())
json.dump(rid, open(PROC/"route_index.json", "w"))
grid["n_routes_300m"] = np.asarray(Cr.sum(1)).ravel()
grid = grid[(grid["pop"] > 0) | (grid.A_poi > 0)].copy()
keep = grid.index.values
grid.to_parquet(PROC/"grid250.parquet")
# keep cell_routes aligned to filtered grid: save index
np.save(PROC/"grid_keep_idx.npy", keep)
print(len(grid), grid["pop"].sum(), grid.A_poi.sum())
