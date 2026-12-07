#!/bin/bash
# The full married grid's preparation: setups (feasibility) phase by phase, each resumable (run_married.py skips a
# case with a final result in cases/out/). Each case's Owl solves hold the CPU lock (perf/cpu.lock) for that case
# only, so another job can take the lock between cases; cases.date is pinned to 2026-12-06.
#   setups: full_m1 (88 M1 records), then full_single (44 single versions), then full_arms (S2, S2-60, S1 of the
#           M1 records that are ok)
# usage: setsid nohup run_full_prep.sh <setups|PHASE[,PHASE]> > /dev/null 2>&1 &   (writes full_prep/prep.pid, prep.out)
WHAT=$1
S=/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad
M=$S/replay_scope/married
PY=$S/integrate/.venv/bin/python
mkdir -p $M/full_prep
OUT=$M/full_prep/prep.out
echo $$ > $M/full_prep/prep.pid
export ANALYST_AGENT_ENGINES=owl OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONWARNINGS=ignore
cd $M/cases || exit 1
log() { echo "$(date '+%Y-%m-%d %H:%M:%S') [full_prep] $*" >> $M/raw/run.log; }
[ "$WHAT" = "setups" ] && WHAT=full_m1,full_single,full_arms
log "start $WHAT (pid $$)"
for ph in ${WHAT//,/ }; do
  echo "=== $(date '+%F %T') $ph" >> $OUT
  log "start setups $ph"
  $PY run_married.py --solve $ph >> $OUT 2>&1
  log "end setups $ph exit $?"
done
log "done $WHAT"
echo "=== $(date '+%F %T') done" >> $OUT
rm -f $M/full_prep/prep.pid
