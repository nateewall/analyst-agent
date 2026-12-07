#!/bin/bash
cd /tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/verify_rules
export ANALYST_AGENT_ENGINES=owl
PY=/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/integrate/.venv/bin/python
LOCK=/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/perf/cpu.lock
flock $LOCK timeout 1100 $PY vpinned2.py demo_CA s7331x200 R7 optimized 64,98,99,189 2>&1 | grep -v "Warn\|slope ="
flock $LOCK timeout 1100 $PY vpinned2.py demo_CA s7331x200 R7 base 77,99 2>&1 | grep -v "Warn\|slope ="
flock $LOCK timeout 1100 $PY vpinned2.py widow72_FL s2002x200 R7 base 6,29 2>&1 | grep -v "Warn\|slope ="
flock $LOCK timeout 1100 $PY vtails.py demo:mc100:rules,demo:s2002x200:rules,late_claim_62_70:mc100:rules,late_claim_62_70:s2002x200:rules,torpedo_single:s2002x200:rules,widow72_FL:s2002x200:rules,demo:s7331x200:verify,demo_CA:s7331x200:verify 2>&1 | grep -v "Warn\|slope ="
echo ALLDONE
