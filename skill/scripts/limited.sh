#!/usr/bin/env bash
# Runs a helper's own script inside the limits of every idea run: 4 GB of memory, 10 minutes, no GPU.
# usage: bash limited.sh COMMAND [ARGUMENT ...]        for example: bash limited.sh python3 toy.py
#
# Why: one checker's test once took 16.4 GB, the machine ran out of memory, and the whole run was killed.
# IDEA_LIMIT_MB and IDEA_LIMIT_SECONDS can lower the limits (the self-test does that); they cannot raise them.
[ $# -gt 0 ] || { sed -n '2,3s/^# //p' "$0" >&2; exit 2; }
mb=4096 seconds=600
[ "${IDEA_LIMIT_MB:-$mb}" -lt $mb ] && mb=$IDEA_LIMIT_MB
[ "${IDEA_LIMIT_SECONDS:-$seconds}" -lt $seconds ] && seconds=$IDEA_LIMIT_SECONDS
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}" CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2
{ echo 1000 > /proc/self/oom_score_adj; } 2>/dev/null  # several tests can run at once: if the machine still runs short, they go first, not the run
clock=(timeout -k 10 "$seconds")
command -v timeout >/dev/null || clock=(perl -e 'alarm shift; exec @ARGV or exit 127' "$seconds")  # macOS has no timeout; there an alarm ends the script (code 142)
command=(nice -n 15 "${clock[@]}" "$@")
scope=()
# OOMPolicy=continue: otherwise systemd stops the rest of the scope too, and the exit code may say "too slow" when it was "too big". Older versions do not know it.
for policy in "-p OOMPolicy=continue" ""; do
  try=(systemd-run --user --scope --quiet --collect -p "MemoryMax=${mb}M" -p MemorySwapMax=0 $policy)
  if [ -z "$IDEA_LIMIT_NO_SYSTEMD" ] && "${try[@]}" true 2>/dev/null; then scope=("${try[@]}"); break; fi
done
if [ ${#scope[@]} -gt 0 ]; then
  "${scope[@]}" "${command[@]}"
else
  (ulimit -v $((mb * 1024)); "${command[@]}")  # per process, and counts reserved memory too, so it is a little stricter
fi
code=$?
if [ $SECONDS -ge "$seconds" ] && { [ $code -eq 124 ] || [ $code -eq 137 ] || [ $code -eq 142 ]; }; then
  echo "STOPPED at the time limit ($seconds seconds). Make the test smaller, or say in your answer that it could not be done within the limits." >&2
elif [ $code -eq 137 ]; then
  echo "STOPPED at the memory limit ($mb MB). Make the test smaller, or say in your answer that it could not be done within the limits." >&2
fi
exit $code
