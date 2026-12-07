#!/bin/sh
# After the final clean rebuild: compare the 72 earlier tables with their stored checksums, compare the review
# tables with the copies made against the set-aside outputs, and write the final checksum file.
set -e
A=/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/broad/topup/analysis
cd "$A"
md5sum $(awk '{print $2}' dev/tables_md5_after_rerun.txt) > /tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/broad/topup/finalize/md5_72_now.txt
if diff -q dev/tables_md5_after_rerun.txt /tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/broad/topup/finalize/md5_72_now.txt; then echo "72 earlier tables: identical"; else echo "72 earlier tables: DIFFER"; fi
for f in tables/R_*.csv tables/R.md; do
  b=dev/before_final/$f
  if cmp -s "$f" "$b"; then echo "same  $f"; else echo "DIFF  $f"; fi
done
ls tables | wc -l
md5sum tables/* > dev/tables_md5_final.txt
wc -l dev/tables_md5_final.txt
grep -h '"ok"' data/detail_check.json data/attrib_check.json
