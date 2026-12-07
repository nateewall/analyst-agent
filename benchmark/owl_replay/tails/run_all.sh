#!/bin/bash
# Every timed or CPU-heavy run, one flock each (perf/cpu.lock), so other agents can interleave.
cd "$(dirname "$0")"
export ANALYST_AGENT_ENGINES=owl
PY=../../integrate/.venv/bin/python
LOCK=../../perf/cpu.lock
run() { # cfg script args... ; log to out/run_all.log
  echo "== $(date +%T) CFG=$1 ${@:2}" >> out/run_all.log
  flock $LOCK env CFG=$1 timeout 1150 $PY "${@:2}" >> out/run_all.log 2>> out/run_all.err
}
# Part 3 (timing) and part 2 (Owl values on the tails)
for cfg in today F03; do
  run $cfg tail_time.py mc100 demo 3
  run $cfg tail_time.py s2002x200 demo 2
  run $cfg tail_time.py s1001x1000 demo 1
  for c in widow72_FL torpedo_single; do
    run $cfg tail_time.py mc100 $c 2
    run $cfg tail_time.py s2002x200 $c 1
  done
done
for c in widow72_FL torpedo_single; do run F03 tail_time.py s1001x1000 $c 1; done
# Part 4: advisor shocks (demo)
for sh in social_security_cut early_drop higher_inflation; do
  run F03 tail_time.py mc100 demo 2 $sh
  run F03 tail_time.py s1001x1000 demo 1 $sh
  run today tail_time.py mc100 demo 1 $sh
done
# Part 5: latency
run F03 latency.py mc100 demo 3
run F03 latency.py s1001x1000 demo 2
run today latency.py mc100 demo 2
run today latency.py s1001x1000 demo 1
echo ALLDONE >> out/run_all.log
