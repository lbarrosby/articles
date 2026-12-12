#!/bin/bash
# re-runs the waves with SCAN_CAP (cached renders are reused) and the validation (1 worker, nice 19).
# Shared host: each step starts only when >= 1.2 GB is available; steps already finished are skipped.
set -u
cd "$(dirname "$0")/.."
PY=.venv/bin/python
wait_mem() { while [ "$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo)" -lt 1200 ]; do sleep 60; done; }
step() { # log, command...
  local log=$1; shift
  grep -q "^EXIT 0" "$log" 2>/dev/null && return
  while true; do
    wait_mem
    nice -n 19 "$@" > "$log" 2>&1; rc=$?; echo "EXIT $rc" >> "$log"
    [ $rc -ne 75 ] && break   # 75 = stopped for low memory; retry later
  done
}
for W in 1.22.0 1.25.0 1.16.0; do step raw/04_$W.log $PY scripts/04_waves.py $W 1; done
for W in 1.22.0 1.25.0 1.16.0; do step raw/05_$W.log $PY scripts/05_monotonic.py $W 25 40; done
echo ALLDONE > raw/render.done
