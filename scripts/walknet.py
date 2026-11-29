"""Pedestrian network shortest paths (OSM Geofabrik walk graph from sibling project)."""
import numpy as np, pandas as pd, geopandas as gpd
from scipy import sparse
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree
from common import *
_g = {}
def graph():
    if _g: return _g
    nd = pd.read_parquet(RAW/"walk_nodes.parquet"); ed = pd.read_parquet(RAW/"walk_edges.parquet")
    idx = pd.Series(np.arange(len(nd)), index=nd.osmid.values)
    u = idx.reindex(ed.u.values).values; v = idx.reindex(ed.v.values).values; ok = ~(np.isnan(u) | np.isnan(v))
    u, v, l = u[ok].astype(int), v[ok].astype(int), ed.length.values[ok]
    A = sparse.coo_matrix((np.r_[l, l], (np.r_[u, v], np.r_[v, u])), shape=(len(nd), len(nd))).tocsr()
    p = gpd.GeoSeries(gpd.points_from_xy(nd.x, nd.y), crs=4326).to_crs(32636)
    _g.update(A=A, tree=cKDTree(np.c_[p.x, p.y]), n=len(nd))
    return _g
def walk_dist(src_xy, dst_xy_list, limit=6000):
    """src_xy: (x,y) UTM; dst list of (x,y) UTM -> network metres (inf if not reached) incl. snap distances."""
    g = graph(); ds, s = g["tree"].query(src_xy)
    dd, t = g["tree"].query(np.asarray(dst_xy_list))
    D = dijkstra(g["A"], indices=s, limit=limit)
    return D[t] + ds + dd
