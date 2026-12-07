#!/bin/sh
# Rebuild every top-up analysis table from raw/ (replay cells V0, V6, V7 and the Owl F03 truth cells) and the
# build checks' mean-path file (topup/checks/out/meanpath_v0_v6_v7.json). No Owl solve anywhere.
# c_detail.py and c_attrib.py replay mc100 cells again from the setup cache (main replay only, no Owl solve) to
# read the rule's per-year quantities; both check themselves against the grid cells. Run from any folder.
set -e
cd "$(dirname "$0")"
PY=/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/integrate/.venv/bin/python
LOCK=/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/perf/cpu.lock
export ANALYST_AGENT_ENGINES=owl
unset TOPUP_ANALYSIS_DATA TOPUP_ANALYSIS_TABLES TOPUP_DEV
# clean rebuild: every data file and table below is written fresh from raw/
rm -rf data tables
mkdir -p data tables
flock "$LOCK" "$PY" extract.py
"$PY" a_fail.py
"$PY" b_classes.py
flock "$LOCK" "$PY" c_detail.py
flock "$LOCK" "$PY" c_attrib.py
for s in c_breaks.py c3_break_phases.py c2_attrib_tables.py d_roth_last.py e_cap.py f_figures.py h_meanpath.py s_summary.py r_review.py; do
  "$PY" "$s"
done
