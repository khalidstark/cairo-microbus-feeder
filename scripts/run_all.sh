#!/bin/bash
# Full model chain after data fetch. Usage: bash scripts/run_all.sh
set -e; cd "$(dirname "$0")/.."; . .venv/bin/activate
python scripts/01_fetch_tfc.py; python scripts/02_extract_osm.py; python scripts/03_interchanges.py; python scripts/04_grid.py; python scripts/05_circuity.py
python scripts/06_calibrate_od.py; python scripts/07a_flows.py; python scripts/07b_optimize.py
python scripts/07d_hub_design.py base 1.0; python scripts/07d_hub_design.py premium 1.6; python scripts/07c_montecarlo.py
python scripts/08_export_routes.py; python scripts/09_tomtom_pairs.py; python scripts/10_export_web.py
