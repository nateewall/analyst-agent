#!/bin/sh
# Rebuild every married analysis table from raw, in two parts:
#
# 1. the pilot (IV-1 r0-r7 and its arms, the 8 single versions, the single side grid): data/ and tables/, as the
#    pilot report has them;
# 2. the full grid (MARRIED_ANALYSIS_SCOPE=full: every ok M1 record, the pilot's IV-1 cells pooled with the new
#    records, the single versions, the survivor arms, the single side grid): data_full/ and tables_full/, then the
#    Tier 2 couples (analysis_t2/t2_summary.py at the full grid's b_m) into tables_full/T2/ and the combined single +
#    married table (j_combined.py) into tables_full/.
#
# Inputs: married/raw/ (replay and Owl truth cells), married/cases, married/rules/out/setup_cache (plans, read only),
# married/checks/out (check files, read only), married/map (draws, read only) and, read only, broad/raw/truth,
# broad/cases and broad/topup/analysis/data/b_paths.parquet (the single side grid's stored truth, V6 and V7). No Owl
# solve and no optimizer call anywhere; the two extract.py runs hold the CPU lock because they read every raw cell.
# Run from any folder.
#
# Order matters. Pilot: b_fail.py writes tables/B_bm.json (the married band b_m), which c-g read; c_classes.py writes
# the per-path frames that e-g read; f writes F_t5.json and e writes E_t6.json, which g reads. Full grid: the same,
# with a_full.py for section A; b2_specs.py and d2_specs.py read c and d's outputs; g_full.py reads E_t6.json,
# F_t5.json and the check file checks/out/vm4_overlap.json, which must hold the full sets (made on the check side,
# under the lock: flock <lock> <python> ../checks/vm4_overlap.py full_m1 full_single_version); t2_summary.py and
# j_combined.py read tables_full/B_bm.json.
set -e
cd "$(dirname "$0")"
PY=/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/integrate/.venv/bin/python
LOCK=/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/perf/cpu.lock
export ANALYST_AGENT_ENGINES=owl
unset MARRIED_ANALYSIS_DATA MARRIED_ANALYSIS_TABLES

# ---- 1. pilot (clean rebuild: every data file and table below is written fresh)
unset MARRIED_ANALYSIS_SCOPE
rm -rf data tables
mkdir -p data tables
flock "$LOCK" "$PY" extract.py
for s in b_fail.py a_plans.py c_classes.py d_guardrails.py e_paired.py f_survivor.py g_adoption.py s_summary.py; do
  echo "== pilot $s"
  "$PY" "$s"
done

# ---- 2. full grid (clean rebuild of data_full/ and tables_full/)
export MARRIED_ANALYSIS_SCOPE=full
"$PY" -c "
import json, sys
d = json.load(open('../checks/out/vm4_overlap.json'))
d = d.get('sets', d)
miss = [k for k in ('full_m1', 'full_single_version') if k not in d]
sys.exit('checks/out/vm4_overlap.json lacks ' + ', '.join(miss) + ' (run checks/vm4_overlap.py full_m1 '
         'full_single_version under the lock first)' if miss else 0)"
rm -rf data_full tables_full
mkdir -p data_full tables_full
flock "$LOCK" "$PY" extract.py
for s in b_fail.py a_full.py c_classes.py d_guardrails.py b2_specs.py d2_specs.py e_full.py f_full.py g_full.py; do
  echo "== full $s"
  "$PY" "$s"
done
echo "== full t2_summary.py"
"$PY" ../analysis_t2/t2_summary.py --tables tables_full/T2
echo "== full j_combined.py"
"$PY" j_combined.py
echo "done"
