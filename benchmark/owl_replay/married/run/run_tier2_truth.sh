#!/bin/bash
# (Tier 2 audit round 2) Detached driver for the couples' Owl truth: F03 (tier2_truth_f03, 120 cells) then "today"
# (tier2_truth_today, 12 cells), with truth_tier2.py holding the CPU lock in batches of up to 300 s (--lock-batch).
# Resumable: finished cells are skipped (and re-checked once the lock is held, so the replay driver's own "today" step
# does not repeat a cell). Capped at 6,900 s; restart to resume. pid in raw/tier2_truth.pid, log in raw/tier2_grid.out
# (and raw/run.log).
M=/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/married
PY=/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/integrate/.venv/bin/python
echo $$ > $M/raw/tier2_truth.pid
export ANALYST_AGENT_ENGINES=owl OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONWARNINGS=ignore
cd $M/run || exit 1
START=$(date +%s)
for c in couple_doc tests_couple couple50 big_ira_couple modest_couple age_gap_couple; do
  rm -f $M/raw/truth/$c/*.tmp $M/raw/truth/$c/*.tmp.npz
done
echo "$(date '+%F %T') start tier2 truth F03 (lock batches of 300 s)" >> $M/raw/tier2_grid.out
CFG=F03 timeout 6600 $PY truth_tier2.py --set tier2_truth_f03 --lock-batch 300 >> $M/raw/tier2_grid.out 2>&1
echo "$(date '+%F %T') truth F03 exit $?" >> $M/raw/tier2_grid.out
LEFT=$(( 6900 - ($(date +%s) - START) ))
if [ "$LEFT" -gt 120 ]; then
  echo "$(date '+%F %T') start tier2 truth today (${LEFT}s left, lock batches of 300 s)" >> $M/raw/tier2_grid.out
  CFG=today timeout $LEFT $PY truth_tier2.py --set tier2_truth_today --lock-batch 300 >> $M/raw/tier2_grid.out 2>&1
  echo "$(date '+%F %T') truth today exit $?" >> $M/raw/tier2_grid.out
fi
rm -f $M/raw/tier2_truth.pid
