"""Shared paths and constants."""
import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"; PROC = ROOT / "data" / "processed"; OUT = ROOT / "outputs"; WEB = ROOT / "web" / "data"
for p in (RAW, PROC, OUT, WEB): p.mkdir(parents=True, exist_ok=True)
W, S, E, N = 31.0, 29.7, 31.9, 30.3   # Greater Cairo bbox (lon/lat), same as sibling projects
UA = "GIW26-cairo-microbus-feeder/0.1 (academic hackathon; contact: github.com/khalidstark)"
SIB_LASTMILE = pathlib.Path("/Users/khalid/projects/cairo-lastmile-micromobility")
SIB_MAP = pathlib.Path("/Users/khalid/projects/cairo-microbus-map")
