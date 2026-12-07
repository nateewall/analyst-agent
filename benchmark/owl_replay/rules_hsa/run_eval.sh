#!/bin/bash
# Evaluate every rule per case once its ground truth exists (one flock per case), then time the demo.
cd "$(dirname "$0")"
export ANALYST_AGENT_ENGINES=owl
PY=../../integrate/.venv/bin/python
LOCK=../../perf/cpu.lock
for c in demo widow72_FL modest_single torpedo_single late_claim_62_70 other_inc_single demo_ns58; do
  until [ -f out/truth_s2002x200_${c}.json ]; do sleep 5; done
  flock $LOCK timeout 1100 $PY evaluate.py $c 2>&1 | grep -v "Warn\|slope ="
done
flock $LOCK timeout 1100 $PY timing.py demo 3 2>&1 | grep -v "Warn\|slope ="
$PY summarize.py > /dev/null
echo ALLDONE
