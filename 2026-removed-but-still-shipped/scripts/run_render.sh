#!/bin/bash
# runs the rendering steps in sequence (niced); logs in raw/
set -u
cd "$(dirname "$0")/.."
PY=.venv/bin/python
nice -n 19 $PY scripts/03_cross_section.py 1.35.0 1 > raw/03.log 2>&1; echo "EXIT $?" >> raw/03.log
nice -n 19 $PY scripts/07_stock_vs_emulated.py 1.35.0 600 > raw/07.log 2>&1; echo "EXIT $?" >> raw/07.log
for W in 1.22.0 1.25.0 1.16.0; do
  nice -n 19 $PY scripts/04_waves.py $W 1 > raw/04_$W.log 2>&1; echo "EXIT $?" >> raw/04_$W.log
done
for W in 1.22.0 1.25.0 1.16.0; do
  nice -n 19 $PY scripts/05_monotonic.py $W 40 60 > raw/05_$W.log 2>&1; echo "EXIT $?" >> raw/05_$W.log
done
echo ALLDONE > raw/render.done
