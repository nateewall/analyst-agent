#!/bin/bash
# (Tier 2 audit round 2) Detached run of checks/e9_split_probe.py (args passed through). pid in round2_fix/probe.pid,
# log in round2_fix/probe.log.
D=/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/married/checks/audit_t2/round2_fix
PY=/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/integrate/.venv/bin/python
echo $$ > $D/probe.pid
export ANALYST_AGENT_ENGINES=owl OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONWARNINGS=ignore
cd $D/../.. || exit 1
echo "=== $(date '+%F %T') start e9_split_probe $*" >> $D/probe.log
timeout 6000 $PY e9_split_probe.py "$@" >> $D/probe.log 2>&1
echo "=== $(date '+%F %T') end exit $?" >> $D/probe.log
rm -f $D/probe.pid
