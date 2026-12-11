#!/bin/bash
# The long runs of docs/dynamics/LONG_RUN.md, one year at a time, both ends of the AI-cost range.
# Safe to stop at any point: every simulation is saved when it ends, and starting this script
# again skips what is done. After each finished year it scores all rows and pushes the aggregate
# results. Arrays hold licensed household data and stay on this machine.
#   bash analysis/dynamics/long_run.sh HEAVY_WRAPPER PYTHON BRANCH YEAR...
set -u
heavy="$1"; py="$2"; branch="$3"; shift 3
[ $# -gt 0 ] || { echo "give at least one year"; exit 1; }
cd "$(dirname "$0")/../.." || exit 1
score_and_push() {
  "$py" -B -W ignore analysis/dynamics/long_run_score.py || { echo "scoring failed after $1"; return 1; }
  git add dynamics_results/run_path/long_run
  git diff --cached --quiet || git commit -qm "Long runs: results after $1

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
  for i in 1 2 3; do git push -q origin "HEAD:refs/heads/$branch" && { echo "$(date +%T) pushed after $1"; return 0; }; sleep 60; done
  echo "push failed after $1 (results are committed here)"
}
for year in "$@"; do
  for end in "--kappa 0.3 --rho 0.15" "--kappa 1 --rho 0.15"; do
    # shellcheck disable=SC2086
    bash "$heavy" "$PWD" "longrun-$year" "$py" -W ignore analysis/dynamics/run_path.py \
      --path linear --years "$year" --closure c $end || { echo "run failed: $year $end"; exit 1; }
    score_and_push "$year $end"
  done
done
echo "$(date +%T) ALL DONE"
