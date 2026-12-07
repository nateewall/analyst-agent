#!/bin/bash
cd /tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/verify_rules
export ANALYST_AGENT_ENGINES=owl
PY=/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/integrate/.venv/bin/python
LOCK=/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/perf/cpu.lock
for c in demo late_claim_62_70 torpedo_single; do
  for b in mc100 s2002x200; do
    flock $LOCK timeout 1100 $PY veval.py $c $b rules 2>&1 | grep -v "Warn\|slope ="
  done
done
echo ALLDONE
