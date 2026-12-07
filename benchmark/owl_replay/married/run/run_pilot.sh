#!/bin/bash
# The married pilot run (grid_married.py sets), in chunks of under 2 hours each. Every step is resumable: the
# drivers skip a cell whose file exists (replay_married.py re-runs a VM4 cell with another threshold rule id).
# Replay steps hold the CPU lock for the step (4 workers); truth steps take it per cell (Owl F03 uses its own
# 4-process pool). Every job pins the setup date to 2026-12-06 (grid.pin_date) and reads setups from the cache.
#   A: Owl truth F03 and today for the 8 M1 records, then their replay cells (m1)
#   B: single versions (replay, truth F03), then S2 (replay s2 + s2_dir, truth F03)
#   C: the single side grid's new variants (side_vm), then the small arms S2-60, S1, xmax167 (replay, truth F03)
# usage: setsid nohup run_pilot.sh <A|B|C> > /dev/null 2>&1 &   (writes raw/pilot_<chunk>.pid and .out)
CHUNK=$1
S=/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad
M=$S/replay_scope/married
PY=$S/integrate/.venv/bin/python
OUT=$M/raw/pilot_$CHUNK.out
echo $$ > $M/raw/pilot_$CHUNK.pid
export ANALYST_AGENT_ENGINES=owl OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONWARNINGS=ignore
cd $M/run || exit 1
log() { echo "$(date '+%Y-%m-%d %H:%M:%S') [run_pilot $CHUNK] $*" >> $M/raw/run.log; }
step() {
  local name=$1; shift
  log "start $name"
  echo "=== $(date '+%F %T') $name" >> $OUT
  "$@" >> $OUT 2>&1
  log "end $name exit $?"
}
f03() { env CFG=F03 $PY truth_phase.py --set "$1"; }
today() { env CFG=today $PY truth_phase.py --set "$1"; }
replay() { env -u CFG $PY replay_married.py "$1" --workers 4; }
log "chunk $CHUNK start (pid $$)"
case $CHUNK in
  A)
    step truth_m1_f03 f03 truth_m1_f03
    step truth_m1_today today truth_m1_today
    step replay_m1 replay m1
    ;;
  B)
    step replay_single_version replay single_version
    step truth_single_version f03 truth_single_version
    step replay_s2 replay s2,s2_dir
    step truth_s2 f03 truth_s2
    ;;
  C)
    step replay_side_vm replay side_vm
    step replay_small_arms replay s2_60,s1,xmax167
    step truth_small_arms f03 truth_s2_60,truth_s1,truth_xmax167
    ;;
  *) log "unknown chunk $CHUNK"; exit 2 ;;
esac
log "chunk $CHUNK done"
