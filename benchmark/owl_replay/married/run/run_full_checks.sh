#!/bin/bash
# The full married grid's preparation checks, in order (each writes checks/out/full_*.json):
#   feasibility summary; E2 (converter, solved plans); E4 (data pieces, state income tax at Owl's flows);
#   E3 (mean path, every ok plan and arm); the state-tax check on the mean path; E10 section A (Owl F03 on the mean
#   path; Owl solves); E7 (Owl pinned to V0's mean-path decisions; Owl solves, 4 workers).
# Every step takes the CPU lock (perf/cpu.lock) for its own duration only (E7 and E10 take it inside the script);
# cases.date is pinned to 2026-12-06 by mcommon. No step builds or writes a setup (the cache is read only).
# usage: setsid nohup run_full_checks.sh [STEP,...] > /dev/null 2>&1 &   (full_prep/checks.pid, checks.out)
STEPS=${1:-feas,e2,e4,e3,state,e10,e7}
S=/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad
M=$S/replay_scope/married
PY=$S/integrate/.venv/bin/python
LOCK=$S/perf/cpu.lock
OUT=$M/full_prep/checks.out
echo $$ > $M/full_prep/checks.pid
export ANALYST_AGENT_ENGINES=owl OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONWARNINGS=ignore
cd $M/checks || exit 1
log() { echo "$(date '+%Y-%m-%d %H:%M:%S') [full_checks] $*" >> $M/raw/run.log; }
run() {
  local name=$1; shift
  echo "=== $(date '+%F %T') $name" >> $OUT
  log "start $name"
  "$@" >> $OUT 2>&1
  local rc=$?
  log "end $name exit $rc"
  echo "=== $(date '+%F %T') end $name exit $rc" >> $OUT
}
for st in ${STEPS//,/ }; do
  case $st in
    feas) run feas flock $LOCK $PY full_feasibility.py ;;
    e2) run e2 flock $LOCK $PY e2_converter.py --full ;;
    e4) run e4 flock $LOCK $PY e4_data.py --full ;;
    e3) run e3 flock $LOCK $PY e3_meanpath.py --full ;;
    state) run state flock $LOCK $PY full_state_tax.py ;;
    e10) run e10 env CFG=F03 $PY e10_truth.py --mean --full ;;
    e7) run e7 $PY e7_owl_pinned.py --workers 4 --full ;;
    *) log "unknown step $st" ;;
  esac
done
echo "=== $(date '+%F %T') done" >> $OUT
rm -f $M/full_prep/checks.pid
