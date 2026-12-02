#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
venv_dir="${COSMOSIM_VENV:-.venv}"
source "$venv_dir/bin/activate"
smoke_dir="$PWD/data/onboarding"
export XDG_CACHE_HOME="$smoke_dir/cache"
export MPLCONFIGDIR="$XDG_CACHE_HOME/matplotlib"
export MPLBACKEND=Agg
mkdir -p "$MPLCONFIGDIR" "$XDG_CACHE_HOME/fontconfig"
mkdir -p "$smoke_dir"
python - "$smoke_dir/constellation.yaml" <<'PY'
import sys
from pathlib import Path
import yaml
c = yaml.safe_load(Path('constellation_configurations/sample_constellation.yaml').read_text())
c['name'] = 'onboarding'
c['nice_name'] = 'Onboarding two-shell smoke constellation'
c['shells'] = c['shells'][:2]
for shell in c['shells']:
    shell['num_orbits'] = 12
    shell['sats_per_orbit'] = 22
Path(sys.argv[1]).write_text(yaml.safe_dump(c))
PY
python terminal_deployment/generate_cell_allocations.py tonga 100 uniform
constellation="$smoke_dir/constellations/onboarding"
python constellation_configurations/generate_constellation.py "$smoke_dir/constellation.yaml" --output-root "$smoke_dir/constellations"
python graph_generation/generate_graphs.py -c onboarding --constellation-root "$smoke_dir/constellations" -g ground_stations_starlink -n tonga --duration 1 --graphs-dir "$smoke_dir/graphs"
graph_dir="$smoke_dir/graphs/onboarding/tonga"
terminals=terminal_deployment/terminals/cells_tonga_0_100_uniform.txt
python workflows/generate_flows.py "$smoke_dir/tonga" "$graph_dir" "$constellation" ground_stations_starlink "$terminals" tonga 0 greedy-uncoordinated 1.28
python workflows/generate_capacities.py "$smoke_dir/tonga" "$graph_dir" "$constellation" ground_stations_starlink "$terminals" tonga 0 greedy-uncoordinated 1.28 --duration 1
