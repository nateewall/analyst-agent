#!/bin/bash
# Ground truth for every case and both banks; one flock per (bank, case) so other agents can interleave.
cd "$(dirname "$0")"
export ANALYST_AGENT_ENGINES=owl
PY=../../integrate/.venv/bin/python
LOCK=../../perf/cpu.lock
for bank in mc100 s2002x200; do
  for c in demo widow72_FL modest_single torpedo_single late_claim_62_70 other_inc_single demo_ns58; do
    [ -f out/truth_${bank}_${c}.json ] && continue
    flock $LOCK timeout 1100 $PY truth.py $bank $c 2>>out/truth.err
  done
done
echo ALLDONE
