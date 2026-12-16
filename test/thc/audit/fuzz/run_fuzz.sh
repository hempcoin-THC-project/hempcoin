#!/bin/bash
# Run each fuzz target for SECS seconds, two at a time. Logs and crash files per target.
B=/home/claude/audit/fuzz/tree/build-fuzz/bin/fuzz
SECS=${SECS:-600}
cd /home/claude/audit/fuzz
run() { t=$1; mkdir -p corpus/$t out/$t; FUZZ=$t timeout $((SECS+120)) $B -max_total_time=$SECS -rss_limit_mb=2500 -artifact_prefix=out/$t/ corpus/$t > out/$t.log 2>&1; echo "$t exit $? $(grep -o 'stat::number_of_executed_units: [0-9]*' out/$t.log | head -1) crashes $(ls out/$t | wc -l)" >> fuzz_summary.txt; }
pairs=("thc_pq_verify_any thc_pq_no_forgery" "thc_block_sig script" "script_flags script_interpreter" "block block_header" "transaction tx_in")
for p in "${pairs[@]}"; do set -- $p; run $1 & run $2 & wait; done
echo FUZZDONE >> fuzz_summary.txt
