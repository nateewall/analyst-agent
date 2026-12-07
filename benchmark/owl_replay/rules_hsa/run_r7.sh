#!/bin/bash
# After run_eval.sh: evaluate the added rule R7 (merged into eval_<case>.json), time it, redo the pinned check.
cd "$(dirname "$0")"
export ANALYST_AGENT_ENGINES=owl
PY=../../integrate/.venv/bin/python
LOCK=../../perf/cpu.lock
until grep -q ALLDONE out/eval.log; do sleep 5; done
flock $LOCK timeout 1100 $PY evaluate.py demo,widow72_FL,modest_single,torpedo_single,late_claim_62_70,other_inc_single,demo_ns58 R7 2>&1 | grep -v "Warn\|slope ="
flock $LOCK timeout 1100 $PY timing.py demo 3 R7 2>&1 | grep -v "Warn\|slope ="
flock $LOCK timeout 1100 $PY owl_pinned.py demo,widow72_FL,modest_single,torpedo_single,late_claim_62_70,other_inc_single,demo_ns58 2>&1 | grep -v "Warn\|slope =" > out/pinned.log
$PY summarize.py > /dev/null
echo R7DONE
