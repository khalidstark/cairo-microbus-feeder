"""Export the shared functional-unit population surface (/Users/khalid/projects/_shared_data/population, VTG-Pop style units) as a small GeoJSON for the web app."""
import geopandas as gpd, json, sys
from common import *
SH = "/Users/khalid/projects/_shared_data/population/"
u = gpd.read_parquet(SH + "units.parquet")[["unit_id", "pop_est", "pop_lo", "pop_hi", "area_m2", "geometry"]]
u["dens"] = (u.pop_est / (u.area_m2 / 1e6)).round(0)
u["geometry"] = u.geometry.simplify(25, preserve_topology=True)
u = u.to_crs(4326); u["geometry"] = u.geometry.set_precision(1e-5)
u["pop_est"] = u.pop_est.round(0).astype(int); u["pop_lo"] = u.pop_lo.round(0).astype(int); u["pop_hi"] = u.pop_hi.round(0).astype(int)
u[["unit_id", "pop_est", "pop_lo", "pop_hi", "dens", "geometry"]].to_file(WEB / "population_units.geojson", driver="GeoJSON", COORDINATE_PRECISION=5)
import os; print(len(u), os.path.getsize(WEB / "population_units.geojson") / 1e6, "MB")
