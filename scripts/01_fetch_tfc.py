"""Fetch Transport for Cairo open data layers (WFS, CC BY-NC 4.0, attribution required) into data/raw/tfc."""
import requests, pathlib
from common import *
B = "https://data.transportforcairo.com/geoserver/ows"
d = RAW / "tfc"; d.mkdir(exist_ok=True)
for t in ["trip_lines", "passenger_flow_mpp", "cairo_population__employment_access___hexagons"]:
    f = d / f"{t}.json"
    if f.exists(): continue
    r = requests.get(B, params=dict(service="WFS", version="1.1.0", request="GetFeature", outputFormat="application/json", srsName="EPSG:4326", typeName=f"geonode:{t}"), headers={"User-Agent": UA}, timeout=600)
    f.write_bytes(r.content); print(t, len(r.content))
