#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
venv_dir="${COSMOSIM_VENV:-.venv}"
export PIP_CACHE_DIR="${PIP_CACHE_DIR:-$PWD/data/setup-cache/pip}"
if [ ! -x "$venv_dir"/bin/python ]; then
  python3 -m venv "$venv_dir"
fi
"$venv_dir"/bin/python -m pip install -r requirements.txt
"$venv_dir"/bin/python -m pip check
