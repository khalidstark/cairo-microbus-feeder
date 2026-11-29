"""Thin wrapper to load the sibling cairo-microbus-map RAPTOR (read-only) without clashing with our common.py."""
import sys, importlib, os
SIB = "/Users/khalid/projects/cairo-microbus-map"
def load_net():
    saved = list(sys.path); mods = {k: sys.modules.pop(k) for k in ("common",) if k in sys.modules}
    sys.path.insert(0, SIB + "/src")
    try:
        r = importlib.import_module("router")
        net = r.Net(SIB + "/data/processed/network.json")
    finally:
        sys.path[:] = saved; sys.modules.pop("common", None); sys.modules.update(mods)
    return r, net
