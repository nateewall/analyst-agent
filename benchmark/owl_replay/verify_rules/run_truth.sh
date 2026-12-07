#!/bin/bash
cd /tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/verify_rules
export ANALYST_AGENT_ENGINES=owl
PY=/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/integrate/.venv/bin/python
LOCK=/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/perf/cpu.lock
for cb in "demo mc100" "demo s7331x200" "demo_CA mc100" "demo_CA s7331x200" "torpedo_maxspend mc100" "late_claim_62_70 s7331x200" "modest_single s7331x200"; do
  set -- $cb
  [ -f out/truth_$2_$1.json ] && continue
  flock $LOCK timeout 1100 $PY vtruth.py $1 $2 2>&1 | grep -v "Warn\|slope =" 
done
echo ALLDONE
