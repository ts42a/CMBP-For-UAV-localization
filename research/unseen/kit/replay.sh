#!/bin/zsh
set -eu
umask 077
cd "$(dirname "$0")/.."
ROOT="$(cd ../../../../.. && pwd)"
PY="$ROOT/.venv/bin/python"
export OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
if [[ "${1:-verify}" == fresh ]]; then
  export MAP_RUN="$(mktemp -d "$PWD/private/rerun.XXXXXXXX")"
  echo "Fresh working directory $MAP_RUN"
  "$PY" -B kit/test_score.py
  "$PY" -B kit/run.py forecast
  "$PY" -B kit/run.py match
elif [[ "${1:-verify}" != verify ]]; then
  echo "Use verify or fresh"
  exit 2
fi
"$PY" -B kit/score.py
if [[ -n "${MAP_RUN:-}" ]]; then
  for f in roster forecast matches predictions results; do cmp "private/run/$f.json" "$MAP_RUN/$f.json"; done
  echo "Fresh run agrees with original"
fi
