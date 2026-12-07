#!/bin/bash
# The full married grid run (grid_married.py full_* sets), in chunks of under 2 hours each. Every step is resumable:
# the drivers skip a cell whose file exists. Replay steps hold the CPU lock (perf/cpu.lock) for the step only (4
# workers; one spec or one group of small arms a step); truth steps take it per cell (Owl F03 uses its own
# 4-process pool). Between steps the lock is free, so another job (the Tier 2 builder) can take it. Every job pins
# the setup date to 2026-12-06 (grid.pin_date) and reads setups from the cache only (require_cache).
# Order (owner): M1 truth F03 + replay spec by spec (BU-4 first), then single versions, then survivor arms, then
# "today".
#   m1:<SPEC>     F03 truth (full_truth_m1_f03), then replay (full_m1), for the spec's ok M1 records
#   single        replay full_single_version, then F03 truth full_truth_single_version
#   single_replay / single_truth   the two halves of "single"
#   arms          replay full_s2, full_s2_dir, full_s2_base, full_s2_60, full_s1; then F03 truth full_truth_s2,
#                 full_truth_s2_base, full_truth_s2_60, full_truth_s1
#   arms_replay / arms_truth       the two halves of "arms"
#   today         CFG=today truth full_truth_m1_today (base scenario x 2 plans, draws r0 and r1 of every spec)
# (full run, second driver version) Each chunk has a wall budget (BUDGET_MIN, default 115 minutes): a step runs
# under `timeout` with the budget left (the signal goes to the step's whole process group, pool workers included),
# and a step is not started with under 5 minutes left; the steps left over are logged and run in the next chunk
# (the drivers skip finished cells). On start the chunk removes the partial files (*.tmp, *.tmp.npz) of the full
# grid's cases that an interrupted driver left, and only when no other run_full chunk is alive. Truth steps hold the
# lock in batches of up to LOCK_BATCH_S seconds (default 300) instead of per cell, so that a job taking the lock in
# chunks of minutes (the Tier 2 grid) and this run share the CPU about evenly.
# usage: BUDGET_MIN=115 setsid nohup run_full.sh <CHUNK> <STEP>[,<STEP>...] > /dev/null 2>&1 &
#        (writes raw/full_<CHUNK>.pid while running, raw/full_<CHUNK>.out; log lines tagged [run_full <CHUNK>])
CHUNK=$1
STEPS=$2
BUDGET_MIN=${BUDGET_MIN:-115}
LOCK_BATCH_S=${LOCK_BATCH_S:-300}  # truth steps keep the lock across cells for up to this long (truth_phase.py --lock-batch)
S=/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad
M=$S/replay_scope/married
PY=$S/integrate/.venv/bin/python
OUT=$M/raw/full_$CHUNK.out
PID=$M/raw/full_$CHUNK.pid
echo $$ > $PID
export ANALYST_AGENT_ENGINES=owl OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONWARNINGS=ignore
cd $M/run || exit 1
T0=$SECONDS
log() { echo "$(date '+%Y-%m-%d %H:%M:%S') [run_full $CHUNK] $*" >> $M/raw/run.log; }
left() { echo $(( BUDGET_MIN * 60 - (SECONDS - T0) )); }
STOPPED=""
step() {
  local name=$1; shift
  local rem
  rem=$(left)
  if [ -n "$STOPPED" ] || [ "$rem" -lt 300 ]; then
    STOPPED=1
    log "not started (chunk budget ${BUDGET_MIN} min): $name"
    return
  fi
  log "budget left $((rem / 60)) min for the next step"
  log "start $name"
  echo "=== $(date '+%F %T') $name" >> $OUT
  timeout --kill-after=60 "$rem" "$@" >> $OUT 2>&1
  local rc=$?
  if [ $rc -eq 124 ] || [ $rc -eq 137 ]; then
    STOPPED=1
    log "end $name exit $rc (stopped at the chunk budget; resume in the next chunk)"
  else
    log "end $name exit $rc"
  fi
}
# the step commands (plain commands, not shell functions, so `timeout` can run them)
F03=(env CFG=F03 $PY truth_phase.py --lock-batch $LOCK_BATCH_S --set)
TODAY=(env CFG=today $PY truth_phase.py --lock-batch $LOCK_BATCH_S --set)
REPLAY=(env -u CFG $PY replay_married.py)
spec_cases() { $PY -c "import grid_married as gm; print(','.join(r for r in gm.full_m1() if r.startswith('$1' + '_')))"; }
cleanup_partial() {
  local other
  for f in $M/raw/full_*.pid; do
    [ "$f" = "$PID" ] && continue
    [ -f "$f" ] || continue
    if kill -0 "$(cat "$f")" 2>/dev/null; then other=1; fi
  done
  if [ -n "$other" ]; then log "another run_full chunk is alive: partial files left alone"; return; fi
  local n
  n=$($PY - <<'PYEOF'
import glob, os
import grid, grid_married as gm
cases = set()
for name in gm.FULL_SETS:
    cells = gm.replay_cells(name) if name in gm.REPLAY_SETS else gm.truth_cells(name)
    cases |= {c[0] for c in cells}
n = 0
for case in sorted(cases):
    for root in (grid.REPLAY_OUT, grid.TRUTH_OUT):
        for f in glob.glob(os.path.join(root, case, "*.tmp")) + glob.glob(os.path.join(root, case, "*.tmp.npz")):
            os.remove(f)
            n += 1
print(n)
PYEOF
)
  log "removed $n partial files of the full grid's cases"
}
log "chunk $CHUNK start (pid $$) steps $STEPS budget ${BUDGET_MIN} min"
cleanup_partial
for st in ${STEPS//,/ }; do
  case $st in
    m1:*)
      spec=${st#m1:}
      cs=$(spec_cases "$spec")
      if [ -z "$cs" ]; then log "m1 $spec: no ok M1 record, nothing to run"; continue; fi
      step "truth_m1_f03 $spec" "${F03[@]}" full_truth_m1_f03 --cases "$cs"
      step "replay_m1 $spec" "${REPLAY[@]}" full_m1 --cases "$cs" --workers 4
      ;;
    single|single_replay|single_truth)
      [ $st != single_truth ] && step replay_single_version "${REPLAY[@]}" full_single_version --workers 4
      [ $st != single_replay ] && step truth_single_version "${F03[@]}" full_truth_single_version
      ;;
    arms|arms_replay|arms_truth)
      [ $st != arms_truth ] && step replay_arms "${REPLAY[@]}" full_s2,full_s2_dir,full_s2_base,full_s2_60,full_s1 --workers 4
      [ $st != arms_replay ] && step truth_arms "${F03[@]}" full_truth_s2,full_truth_s2_base,full_truth_s2_60,full_truth_s1
      ;;
    today)
      step truth_m1_today "${TODAY[@]}" full_truth_m1_today
      ;;
    *) log "unknown step $st" ;;
  esac
done
if [ -n "$STOPPED" ]; then log "chunk $CHUNK stopped at its budget (steps left for the next chunk), done"; else log "chunk $CHUNK done"; fi
rm -f $PID
