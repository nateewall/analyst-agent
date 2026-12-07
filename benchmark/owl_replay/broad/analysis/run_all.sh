#!/bin/sh
# Rebuild every analysis table from raw/ (including the side checks in raw/checks/) and rerun/meanpath_v0.json.
# No replay and no Owl solve. Run from this folder.
set -e
PY=/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/integrate/.venv/bin/python
LOCK=/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/perf/cpu.lock
export ANALYST_AGENT_ENGINES=owl
flock "$LOCK" "$PY" extract.py
for s in a_failure_rates.py b_why.py b2_timing_tax.py c_guardrails.py c2_pivots.py df_figures.py e_approach.py s_totals.py x_checks.py z_final_checks.py; do
  "$PY" "$s"
done
