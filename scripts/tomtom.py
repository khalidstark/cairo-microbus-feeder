"""TomTom Routing API client with disk cache. Key is read from the cairo-traffic .env at runtime and sent only to api.tomtom.com."""
import json, hashlib, time, requests, pathlib
from common import RAW, UA
ENV = pathlib.Path("/Users/khalid/projects/cairo-traffic/.env")
CACHE = RAW / "tomtom_cache"; CACHE.mkdir(exist_ok=True)
CALLS = RAW / "tomtom_calls.log"
def _key():
    for l in ENV.read_text().splitlines():
        if l.startswith("TOMTOM_API_KEY="): return l.split("=", 1)[1].strip().strip('"\'')
    raise SystemExit("TOMTOM_API_KEY missing")
def route(o, d, depart="now", travel_mode="car", sleep=0.25):
    """o,d = (lat,lon). Returns dict(length_m, time_s, traffic_delay_s, no_traffic_s)."""
    tag = hashlib.md5(f"{o}{d}{depart}{travel_mode}".encode()).hexdigest()
    f = CACHE / f"{tag}.json"
    if f.exists(): return json.loads(f.read_text())
    url = f"https://api.tomtom.com/routing/1/calculateRoute/{o[0]:.6f},{o[1]:.6f}:{d[0]:.6f},{d[1]:.6f}/json"
    p = {"key": _key(), "traffic": "true", "travelMode": travel_mode, "computeTravelTimeFor": "all", "departAt": depart if depart != "now" else None}
    p = {k: v for k, v in p.items() if v}
    r = requests.get(url, params=p, timeout=30, headers={"User-Agent": UA}); time.sleep(sleep)
    open(CALLS, "a").write(f"{time.strftime('%F %T')} {r.status_code}\n")
    if r.status_code != 200:
        return {"error": r.status_code}
    s = r.json()["routes"][0]["summary"]
    out = dict(length_m=s["lengthInMeters"], time_s=s["travelTimeInSeconds"], traffic_delay_s=s.get("trafficDelayInSeconds", 0),
               no_traffic_s=s.get("noTrafficTravelTimeInSeconds"), live_s=s.get("liveTrafficIncidentsTravelTimeInSeconds"), fetched=time.strftime("%Y-%m-%dT%H:%M:%S"))
    f.write_text(json.dumps(out)); return out
if __name__ == "__main__":
    print(route((30.0163, 31.4339), (29.9876, 31.4418)))
