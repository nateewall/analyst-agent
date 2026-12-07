#!/bin/bash
# Chunk F1 (started by the earlier attempt with the first driver version, no wall budget) would pass 2 hours if it
# ran its last step (replay_m1 IV-2). Stop it at the step boundary: when the IV-2 F03 truth step ends, kill F1's
# process group (the replay step has only just started; finished cells stay, the next chunk resumes it). Gives up
# after 75 minutes.
M=/tmp/claude-0/-home-user-analyst-agent/a2454e89-90a8-512c-b67b-5bbaf705b71c/scratchpad/replay_scope/married
echo $$ > $M/full_run/stop_f1.pid
end=$((SECONDS+4500))
until [ $SECONDS -ge $end ]; do
  if ! kill -0 20440 2>/dev/null; then echo "$(date '+%F %T') F1 already ended" >> $M/full_run/stop_f1.out; break; fi
  if grep -q "\[run_full F1\] end truth_m1_f03 IV-2" $M/raw/run.log; then
    kill -TERM -20440
    sleep 5
    kill -KILL -20440 2>/dev/null
    t="$(date '+%Y-%m-%d %H:%M:%S')"
    echo "$t [run_full F1] end replay_m1 IV-2 exit stopped by the run at its start (2-hour chunk limit); runs in the next chunk" >> $M/raw/run.log
    echo "$t [run_full F1] chunk F1 stopped at the step boundary after truth_m1_f03 IV-2 (2-hour chunk limit), done" >> $M/raw/run.log
    rm -f $M/raw/full_F1.pid
    echo "$(date '+%F %T') stopped F1" >> $M/full_run/stop_f1.out
    break
  fi
  sleep 2
done
rm -f $M/full_run/stop_f1.pid
