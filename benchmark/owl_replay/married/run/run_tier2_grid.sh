#!/bin/bash
# Detached driver for the Tier 2 grid sets (grid_married: tier2, tier2_rev, tier2_truth_f03): the replay cells
# (run/replay_tier2.py, the CPU lock per chunk), then Owl F03 truth (run/truth_tier2.py, the lock per cell).
# Resumable: finished cells are skipped. Each phase is capped at 6,900 s (background commands stay under 2 hours);
# restart this script to resume. pid in raw/tier2_grid.pid, log in raw/tier2_grid.out (and raw/run.log).
M=/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/married
PY=/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/integrate/.venv/bin/python
echo $$ > $M/raw/tier2_grid.pid
export ANALYST_AGENT_ENGINES=owl OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONWARNINGS=ignore
cd $M/run || exit 1
START=$(date +%s)
echo "$(date '+%F %T') start tier2 replay" >> $M/raw/tier2_grid.out
timeout 6900 $PY replay_tier2.py tier2_rev,tier2 --workers 4 --chunk 24 >> $M/raw/tier2_grid.out 2>&1
echo "$(date '+%F %T') replay exit $?" >> $M/raw/tier2_grid.out
LEFT=$(( 6900 - ($(date +%s) - START) ))
if [ "$LEFT" -gt 120 ]; then
  echo "$(date '+%F %T') start tier2 truth F03 (${LEFT}s left)" >> $M/raw/tier2_grid.out
  CFG=F03 timeout $LEFT $PY truth_tier2.py --set tier2_truth_f03 >> $M/raw/tier2_grid.out 2>&1
  echo "$(date '+%F %T') truth exit $?" >> $M/raw/tier2_grid.out
else
  echo "$(date '+%F %T') no time left for truth this run; restart to resume" >> $M/raw/tier2_grid.out
fi
rm -f $M/raw/tier2_grid.pid
