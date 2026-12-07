#!/bin/bash
# (Tier 2 audit round 1) Detached driver for the Tier 2 replay sets at tier2-2 (grid_married: tier2_rev, tier2; the
# tier2-1 cells were moved to raw/replay_tier2-1 for the identity check checks/audit_t2/cell_identity.py), then the
# couples' "today" truth (tier2_truth_today, 12 cells). The F03 truth runs in run_tier2_grid.sh. Resumable: finished
# cells are skipped; capped at 6,900 s (restart to resume). pid in raw/tier2_replay.pid, log in raw/tier2_grid.out
# (and raw/run.log).
M=/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/married
PY=/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/integrate/.venv/bin/python
echo $$ > $M/raw/tier2_replay.pid
export ANALYST_AGENT_ENGINES=owl OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONWARNINGS=ignore
cd $M/run || exit 1
START=$(date +%s)
# partial files a killed run left (only the Tier 2 cases)
for c in couple_doc tests_couple couple50 big_ira_couple modest_couple age_gap_couple; do
  rm -f $M/raw/replay/$c/*.tmp $M/raw/replay/$c@rev/*.tmp
done
echo "$(date '+%F %T') start tier2 replay (tier2-2)" >> $M/raw/tier2_grid.out
timeout 6600 $PY replay_tier2.py tier2_rev,tier2 --workers 4 --chunk 24 >> $M/raw/tier2_grid.out 2>&1
echo "$(date '+%F %T') replay exit $?" >> $M/raw/tier2_grid.out
LEFT=$(( 6900 - ($(date +%s) - START) ))
if [ "$LEFT" -gt 120 ]; then
  echo "$(date '+%F %T') start tier2 truth today (${LEFT}s left)" >> $M/raw/tier2_grid.out
  CFG=today timeout $LEFT $PY truth_tier2.py --set tier2_truth_today >> $M/raw/tier2_grid.out 2>&1
  echo "$(date '+%F %T') truth today exit $?" >> $M/raw/tier2_grid.out
fi
rm -f $M/raw/tier2_replay.pid
