#!/bin/bash
# The structural case of penalty_score.py: 20% pay penalty on re-employment, 2027-2029, both ends of kappa.
# Runs that do not depend on the penalty are copied (never linked) from the main arrays first. Safe to
# stop and start again: finished simulations are skipped. After each year and end it scores and pushes
# the aggregate results. Arrays hold licensed household data and stay on this machine.
#   bash analysis/dynamics/penalty_run.sh HEAVY_WRAPPER PYTHON BRANCH YEAR...
set -u
heavy="$1"; py="$2"; branch="$3"; shift 3
[ $# -gt 0 ] || { echo "give at least one year"; exit 1; }
cd "$(dirname "$0")/../.." || exit 1
root="$HOME/uk-ai-study-rescue/dynamics-arrays"
score_and_push() {
  "$py" -B -W ignore analysis/dynamics/penalty_score.py || { echo "scoring failed after $1"; return 1; }
  git add dynamics_results/run_path/penalty
  git diff --cached --quiet || git commit -qm "Pay penalty 20%: results after $1

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
  for i in 1 2 3; do git push -q origin "HEAD:refs/heads/$branch" && { echo "$(date +%T) pushed after $1"; return 0; }; sleep 60; done
  echo "push failed after $1 (results are committed here)"
}
for year in "$@"; do
  for rk in 0.045 0.15; do
    [ "$rk" = 0.045 ] && end="--kappa 0.3 --rho 0.15" || end="--kappa 1 --rho 0.15"
    src="$root/linear_exposure_pairK4_risk_uc-rk$rk/$year"; dst="$root/linear_exposure_pairK4_risk_uc-rk${rk}_pen0.2/$year"
    [ -f "$src/DONE" ] || { echo "main arrays missing: $src"; exit 1; }
    for f in f0.95 f1.20; do
      mkdir -p "$dst/$f"
      for g in "$src/$f"/*_out.npz "$src/$f"/*_out_jsa.npz "$src/$f"/*_tax12.npz "$src/$f"/s00_flag_re.npz; do
        cp -n "$g" "$dst/$f/"
      done
    done
    cp -n "$src/baseline_flag.npz" "$dst/"
    # shellcheck disable=SC2086
    bash "$heavy" "$PWD" "penalty-$year" "$py" -W ignore analysis/dynamics/run_path.py \
      --path linear --years "$year" --closure c $end --penalty 0.2 || { echo "run failed: $year $end"; exit 1; }
    score_and_push "$year $end"
  done
done
echo "$(date +%T) ALL DONE"
