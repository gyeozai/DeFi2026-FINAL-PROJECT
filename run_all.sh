#!/usr/bin/env bash
# Rebuild every number, table and figure of the report, and check the report against them. Needs no network.
# Uses the active Python environment; set PYTHON to use another interpreter.
set -euo pipefail
cd "$(dirname "$0")"
python=${PYTHON:-python}
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
MPLCONFIGDIR=$(mktemp -d "$PWD/.mplcache.XXXX")
export MPLCONFIGDIR
trap 'rm -rf "$MPLCONFIGDIR"' EXIT

"$python" -m pytest -q -p no:cacheprovider tests/test_model.py   # formulas, contracts, arbitrage
"$python" -m amm                                                 # experiments, figures, LaTeX values
"$python" -m pytest -q -p no:cacheprovider tests/test_report.py  # the report agrees with the results
