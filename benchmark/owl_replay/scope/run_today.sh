#!/bin/bash
# today (Owl as committed, the adapter's thread pool)
S=/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad
cd $S/replay_scope/scope
PY=$S/integrate/.venv/bin/python
r() { echo "== $(date +%T) $*" >> out/run.log; env ANALYST_AGENT_ENGINES=owl CFG=today timeout 900 $PY e2e.py "$@" >> out/run.log 2>> out/run.err; }
r demo mc100 base 2
r widow72_FL mc100 base 1
r demo mc100 social_security_cut 1
r demo s1001x1000 base 1
echo TODAYDONE >> out/run.log
