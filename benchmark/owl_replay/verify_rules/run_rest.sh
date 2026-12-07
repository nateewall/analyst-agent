#!/bin/bash
cd /tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/verify_rules
export ANALYST_AGENT_ENGINES=owl
PY=/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/integrate/.venv/bin/python
LOCK=/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/perf/cpu.lock
F='Warn\|slope ='
flock $LOCK timeout 1100 $PY vpinned_floor.py widow72_FL,modest_single R7,R0 2>&1 | grep -v "$F"
flock $LOCK timeout 1100 $PY vpinned.py demo_CA s7331x200 R7 6 2>&1 | grep -v "$F"
flock $LOCK timeout 1100 $PY vpinned.py widow72_FL s2002x200 R7 6 2>&1 | grep -v "$F"
until grep -q ALLDONE out/truth.log; do sleep 5; done
for cb in "demo s7331x200" "demo_CA mc100" "demo_CA s7331x200" "torpedo_maxspend mc100" "late_claim_62_70 s7331x200" "modest_single s7331x200"; do
  set -- $cb
  flock $LOCK timeout 1100 $PY veval.py $1 $2 verify 2>&1 | grep -v "$F"
done
flock $LOCK timeout 1100 $PY vtime.py demo 3 2>&1 | grep -v "$F"
echo ALLDONE
