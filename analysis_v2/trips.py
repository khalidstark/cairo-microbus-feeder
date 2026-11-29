"""Load TfC OD survey trips with parsed mode chains, income, hour; core filter. Shared by the v2 analyses."""
import sys, numpy as np, pandas as pd, geopandas as gpd
sys.path.insert(0, "scripts")
from common import *
INC_MID = {"0-2000": 1000, "2001-4000": 3000, "4001-6000": 5000, "6001-8000": 7000, "8001-10000": 9000, "10001-12000": 11000,
           "12001-14000": 13000, "14001-16000": 15000, "16000+": 20000}
TRANSIT = {"microbus", "minibus", "public_bus", "metro", "suzuki_8", "shared_bus", "private_bus", "train"}
def load():
    g = gpd.read_file(RAW/"tfc/trip_lines.json")
    gp = g.to_crs(32636)
    o = np.array([l.coords[0] for l in gp.geometry]); d = np.array([l.coords[-1] for l in gp.geometry])
    olon = np.array([l.coords[0] for l in g.geometry]); dlon = np.array([l.coords[-1] for l in g.geometry])
    df = pd.DataFrame(dict(mode=g["mode"].values, purpose=g.trip_purpose.values, income=g.income.values, time=g.survey_time.values,
                           ox=o[:,0], oy=o[:,1], dx=d[:,0], dy=d[:,1], olon=olon[:,0], olat=olon[:,1], dlon=dlon[:,0], dlat=dlon[:,1]))
    df["km"] = np.hypot(df.ox-df.dx, df.oy-df.dy)/1000
    df = df[df["mode"].notna()].copy(); df["chain"] = df["mode"].str.split(", ")
    df["first"] = df.chain.str[0]; df["last"] = df.chain.str[-1]; df["nleg"] = df.chain.str.len()
    df["hour"] = pd.to_numeric(df.time.astype(str).str[:2], errors="coerce")
    df["inc_mid"] = df.income.map(INC_MID)
    df["core"] = df.olon.between(31.0, 31.7) & df.dlon.between(31.0, 31.7) & df.olat.between(29.8, 30.2) & df.dlat.between(29.8, 30.2)
    df["has_micro"] = df.chain.apply(lambda c: any(m in ("microbus", "minibus", "public_bus", "suzuki_8") for m in c))
    return df
if __name__ == "__main__":
    df = load(); df = df[df.core & (df.km > 0.3) & (df.km < 40)]
    print(len(df)); print(df.income.value_counts(dropna=False))
    m = df[df.has_micro]
    print("microbus-containing trips", len(m))
    ch = m.chain.apply(lambda c: ",".join(c))
    print(m.last.value_counts().head(8)); print(m["first"].value_counts().head(8))
