#!/bin/bash
# F03 (safe set) runs; each line well under the lock budget
S=/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad
cd $S/replay_scope/scope
PY=$S/integrate/.venv/bin/python
r() { echo "== $(date +%T) $*" >> out/run.log; env ANALYST_AGENT_ENGINES=owl CFG=F03 timeout 900 $PY e2e.py "$@" >> out/run.log 2>> out/run.err; }
r demo s1001x1000 base 2
r widow72_FL mc100 base 2 --truth
r demo mc100 social_security_cut 2 --truth
r demo s2002x200 social_security_cut 1 --truth
r widow72_FL mc100 social_security_cut 1 --truth
r demo mc100 higher_inflation 1 --truth
r demo s1001x1000 social_security_cut 1
echo F03DONE >> out/run.log
