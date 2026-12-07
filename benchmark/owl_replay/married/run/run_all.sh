#!/bin/bash
# (married copy) broad's driver, kept for reference only: it writes under broad/. Refuses to run.
echo "married copy of broad/run/run_all.sh: reference only (writes under broad/); use the married drivers" >&2; exit 1
# The broad run, in order: base scenario first (replay, then Owl truth F03, then Owl truth today on
# the persona records), then the other 10 scenarios (replay, then Owl truth F03), then the index.
# Each phase is resumable. Replay phases hold the CPU lock for the phase; truth cells take it per cell.
S=/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad
B=$S/replay_scope/broad
PY=$S/integrate/.venv/bin/python
export ANALYST_AGENT_ENGINES=owl OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONWARNINGS=ignore
cd $B/run
log() { echo "$(date '+%Y-%m-%d %H:%M:%S') [run_all] $*" >> $B/raw/run.log; }
PERSONAS=$($PY -c "import grid; print(','.join(grid.persona_ok_cases()))")
log "start"
log "phase 1: replay, base scenario"; env -u CFG $PY replay_phase.py base >> $B/raw/phase1_replay_base.out 2>&1; log "phase 1 exit $?"
log "phase 2: truth F03, base scenario"; CFG=F03 $PY truth_phase.py base >> $B/raw/phase2_truth_f03_base.out 2>&1; log "phase 2 exit $?"
log "phase 3: truth today, base scenario, persona records"; CFG=today $PY truth_phase.py base --cases $PERSONAS >> $B/raw/phase3_truth_today_base.out 2>&1; log "phase 3 exit $?"
log "phase 4: replay, other scenarios"; env -u CFG $PY replay_phase.py scen >> $B/raw/phase4_replay_scen.out 2>&1; log "phase 4 exit $?"
log "phase 5: truth F03, other scenarios"; CFG=F03 $PY truth_phase.py scen >> $B/raw/phase5_truth_f03_scen.out 2>&1; log "phase 5 exit $?"
log "ALL PHASES DONE"
