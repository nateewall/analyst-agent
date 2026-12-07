#!/bin/bash
# (Tier 2 audit round 1) The checks after the rules2.py change (tier2-2), one after the other, each under the CPU lock
# (each check takes it itself): E5 Tier 2, E9, the E9 conversion-split probe, E8, E7 Tier 2. pid in
# checks/audit_t2/round1_checks.pid, log checks/audit_t2/round1_checks.log. Previous outputs: checks/out/pre_tier2_round1/.
C=/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/married/checks
PY=/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/integrate/.venv/bin/python
echo $$ > $C/audit_t2/round1_checks.pid
export ANALYST_AGENT_ENGINES=owl OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONWARNINGS=ignore
cd $C || exit 1
for s in ${1//,/ }; do
  echo "=== $(date '+%F %T') start $s" >> $C/audit_t2/round1_checks.log
  timeout 3000 $PY $s.py >> $C/audit_t2/round1_checks.log 2>&1
  echo "=== $(date '+%F %T') end $s exit $?" >> $C/audit_t2/round1_checks.log
done
rm -f $C/audit_t2/round1_checks.pid
