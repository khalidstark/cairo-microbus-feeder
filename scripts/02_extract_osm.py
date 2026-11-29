"""Extract attraction POIs + big land-use polygons from the Geofabrik Egypt PBF (no Overpass needed)."""
import osmium, pandas as pd, json
from common import *
PBF = RAW / "egypt-latest.osm.pbf"
def classify(t):
    a, am, lu, sh, of, bd, rel, ld = (t.get(k, "") for k in ("amenity","amenity","landuse","shop","office","building","religion","leisure"))
    if a in ("university",) or t.get("building") == "university": return "university"
    if a == "college": return "college"
    if a == "hospital" or t.get("healthcare") == "hospital": return "hospital"
    if a in ("clinic",): return "clinic"
    if a == "school": return "school"
    if a == "kindergarten": return None
    if sh in ("mall","department_store") or bd == "retail" or lu == "retail": return "mall_retail"
    if a == "marketplace" or sh == "market": return "market"
    if of in ("government",) or a in ("townhall","courthouse","police") or t.get("government"): return "government"
    if of or bd in ("office","commercial") or lu == "commercial": return "office_commercial"
    if lu == "industrial" or bd == "industrial": return "industrial"
    if a == "place_of_worship" and bd in ("mosque","church","cathedral") : return "worship_major"
    if t.get("tourism") in ("attraction","museum","zoo") : return "tourism"
    if a == "bank": return "bank"
    if a == "pharmacy": return None
    if sh in ("supermarket",): return "supermarket"
    if ld in ("stadium","sports_centre") or t.get("building") == "stadium": return "stadium_sports"
    if a in ("bus_station",) or t.get("public_transport") == "station": return "pt_station"
    return None
rows = []
fp = osmium.FileProcessor(str(PBF), osmium.osm.NODE | osmium.osm.WAY).with_locations()
for o in fp:
    if not o.tags: continue
    t = {k: v for k, v in o.tags}
    c = classify(t)
    if c is None: continue
    if o.is_node():
        lon, lat = o.lon, o.lat; area_hint = 0
    else:
        try:
            pts = [(n.lon, n.lat) for n in o.nodes if n.location.valid()]
        except Exception: continue
        if len(pts) < 3: continue
        lon = sum(p[0] for p in pts)/len(pts); lat = sum(p[1] for p in pts)/len(pts)
        xs=[p[0] for p in pts]; ys=[p[1] for p in pts]
        area_hint = (max(xs)-min(xs))*111320*0.866*(max(ys)-min(ys))*110574   # bbox area m2 (rough)
    if not (W <= lon <= E and S <= lat <= N): continue
    rows.append(dict(osm_type="n" if o.is_node() else "w", osm_id=o.id, lon=lon, lat=lat, cat=c, bbox_m2=area_hint, name=t.get("name:en") or t.get("name") or "", religion=t.get("religion",""), building=t.get("building","")))
df = pd.DataFrame(rows)
# drop tiny land-use-like duplicates: a way and its inner node would double count; keep
df.to_parquet(PROC / "osm_attractors.parquet")
print(df.cat.value_counts()); print(len(df))
