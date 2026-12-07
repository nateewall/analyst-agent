#!/bin/bash
# E10 driver (detached): section A (F03 on each plan's mean path), the sample truth cells (F03, base scenario,
# one per arm on IV-1_r2 plus the M1 base plan) through run/truth_phase.py, then section B (per-person sums).
# Resumable: truth_phase skips cells already written; section A is rewritten whole.
set -u
M=/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/married
PY=/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/integrate/.venv/bin/python
export PYTHONWARNINGS=ignore PYTHONDONTWRITEBYTECODE=1
LOG=$M/checks/out/e10_driver.log
cd $M/checks
echo "start $(date -u +%FT%TZ)" >> $LOG
CFG=F03 $PY e10_truth.py --mean >> $LOG 2>&1 || { echo "FAILED section A rc=$?" >> $LOG; exit 1; }
CFG=F03 $PY $M/run/truth_phase.py base --cases IV-1_r2,IV-1_r2@single,IV-1_r2@S2,IV-1_r2@S2-60,IV-1_r2@S1,IV-1_r2@xmax167 --plans optimized >> $LOG 2>&1 || { echo "FAILED truth rc=$?" >> $LOG; exit 1; }
CFG=F03 $PY $M/run/truth_phase.py base --cases IV-1_r2 --plans base >> $LOG 2>&1 || { echo "FAILED truth base rc=$?" >> $LOG; exit 1; }
$PY e10_truth.py --decisions IV-1_r2,IV-1_r2@single,IV-1_r2@S2,IV-1_r2@S2-60,IV-1_r2@S1,IV-1_r2@xmax167 >> $LOG 2>&1 || { echo "FAILED section B rc=$?" >> $LOG; exit 1; }
echo "DONE $(date -u +%FT%TZ)" >> $LOG
