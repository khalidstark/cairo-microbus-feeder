"""Doubly-constrained gravity model (Furness/IPF) from all stop clusters (origins) to 250 m cells (destinations)."""
import numpy as np, pandas as pd, json
from scipy import sparse
from scipy.spatial import cKDTree
from common import *
RMAX = 10000.0
_cache = {}
def load():
    if "d" in _cache: return _cache["d"]
    cl = pd.read_parquet(PROC/"clusters.parquet"); gr = pd.read_parquet(PROC/"grid250.parquet")
    keep = np.load(PROC/"grid_keep_idx.npy")
    Cr = sparse.load_npz(PROC/"cell_routes.npz").tocsr()[keep]; Xr = sparse.load_npz(PROC/"cluster_routes.npz").tocsr()
    tc = cKDTree(np.c_[gr.x, gr.y]); pairs = tc.sparse_distance_matrix(cKDTree(np.c_[cl.x, cl.y]), RMAX, output_type="coo_matrix")
    # pairs: rows = grid cells, cols = clusters (tc is self, other = clusters)
    i, j, d = pairs.row, pairs.col, pairs.data
    # direct service flag: cluster j shares a route with a stop within 300 m of cell i
    XrC = Xr.tocsr(); direct = np.zeros(len(i), dtype=bool)
    # compute in blocks to limit memory
    for s in range(0, len(i), 500000):
        sl = slice(s, s+500000)
        a = Cr[i[sl]]; b = XrC[j[sl]]
        direct[sl] = np.asarray(a.multiply(b).sum(1)).ravel() > 0
    _cache["d"] = (cl, gr, i, j, d.astype(float), direct); return _cache["d"]
def fit_flows(beta, kind="exp", Dattr=None, O=None, iters=60, d_floor=250.0):
    cl, gr, i, j, d, direct = load()
    dd = np.maximum(d, d_floor) / 1000.0
    f = np.exp(-beta * dd) if kind == "exp" else dd ** (-beta)
    O = cl["alight_day"].values if O is None else O
    A = gr["A_poi"].values if Dattr is None else Dattr
    A = np.maximum(A, 1e-9)
    Dj = A / A.sum() * O.sum()           # destination totals balanced to total origins
    a = np.ones(len(cl)); b = np.ones(len(gr))
    for _ in range(iters):
        den = np.bincount(j, weights=b[i] * Dj[i] * f, minlength=len(cl)); a = O / np.maximum(den, 1e-12)
        den2 = np.bincount(i, weights=a[j] * O[j] * f, minlength=len(gr)); b = 1.0 / np.maximum(den2, 1e-12)
    # T_ij = a_i O_i b_j D_j f
    T = a[j] * O[j] * b[i] * Dj[i] * f
    # scale so that sum_j T_ij = O_i exactly (IPF residual)
    return T, (cl, gr, i, j, d, direct)
