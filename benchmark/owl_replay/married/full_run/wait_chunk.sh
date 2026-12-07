#!/bin/bash
# Wait (at most ~9.5 min) for a run_full chunk to end, then print its step lines, new ERROR lines and the last
# progress line. usage: wait_chunk.sh <CHUNK>
M=/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/married
C=$1
end=$((SECONDS+560))
alive() { kill -0 $(cat $M/raw/full_$C.pid 2>/dev/null || echo 999999) 2>/dev/null; }
until [ $SECONDS -ge $end ] || ! alive; do sleep 10; done
if alive; then echo "STATE: $C running"; else echo "STATE: $C ended (pid file $( [ -f $M/raw/full_$C.pid ] && echo present || echo removed))"; fi
grep "\[run_full $C\]" $M/raw/run.log | tail -6
st=$(grep -n "\[run_full $C\] chunk $C start" $M/raw/run.log | tail -1 | cut -d: -f1)
echo "ERROR lines since chunk start: $(tail -n +${st:-1} $M/raw/run.log | grep -c 'ERROR')"
tail -n +${st:-1} $M/raw/run.log | grep -E "replay phase .*cells,|truth F03|truth today|finished" | tail -2
