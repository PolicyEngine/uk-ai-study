#!/bin/bash
# Runs the 2026 main case one year at a time (docs/dynamics/LONG_RUN.md). One array
# set covers both paths. Each year is scored when its runs end; this script then
# commits and pushes dynamics_results/run_path/main2026 only (aggregates, no
# household records). Safe to stop at any point: start it again with the same
# arguments and it makes, scores and pushes only what is missing.
#   bash analysis/dynamics/main_runs.sh [--dry-run] HEAVY_WRAPPER PYTHON BRANCH [FLAGS...]
# FLAGS go to run_path.py, for example --penalty 0.145 (a scenario set: run it after the main one).
set -u
dry=0
[ "${1:-}" = "--dry-run" ] && { dry=1; shift; }
[ $# -ge 3 ] || { echo "usage: main_runs.sh [--dry-run] HEAVY_WRAPPER PYTHON BRANCH [FLAGS...]"; exit 2; }
heavy=$1; py=$2; branch=$3; shift 3
for flag in "$@"; do
  case $flag in --years*|--preset*|--plan|--summarise|--families) echo "$flag is set by this script"; exit 2;; esac
done
cd "$(dirname "$0")/../.." || exit 1
out=dynamics_results/run_path/main2026
name="main case${*:+ ($*)}"

save() {  # $1: what was done. Nothing in here stops the runs.
  if [ $dry = 1 ]; then echo "would commit and push $out: $1"; return 0; fi
  git add -- "$out" && { git diff --cached --quiet -- "$out" || git commit -q -m "Dynamics $1 scored

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" -- "$out"; } || { echo "$(date +%T) COMMIT FAILED $1"; return 0; }
  # a push sends every unpushed commit, so push only if all of them hold results and nothing else
  other=$(git log --format= --name-only "origin/$branch..HEAD" -- . ":(exclude)$out") \
    || { echo "$(date +%T) NOT PUSHED $1: origin/$branch is unknown"; return 0; }
  if [ -n "$other" ]; then
    echo "$(date +%T) NOT PUSHED $1: unpushed commits change other files; push them by hand"; return 0
  fi
  if git push -q origin "HEAD:refs/heads/$branch"; then echo "$(date +%T) PUSHED $1"
  else echo "$(date +%T) PUSH FAILED $1 (committed here; tried again after the next year)"; fi
}

if [ $dry = 0 ] && [ "$(git branch --show-current)" != "$branch" ]; then echo "not on $branch"; exit 1; fi
unscored=""
for year in 2027 2028 2029 2030 2031; do
  cmd=(bash "$heavy" "$PWD" "dyn-main-$year" "$py" -W ignore analysis/dynamics/run_path.py --preset main2026 --years "$year" "$@")
  if [ $dry = 1 ]; then echo "${cmd[*]}"; save "$name $year"; continue; fi
  "${cmd[@]}"; rc=$?
  if [ $rc = 3 ]; then  # run_path.py: the runs are saved, only the scoring failed
    echo "$(date +%T) SCORING FAILED $year; the runs go on"; unscored="$unscored $year"
  elif [ $rc != 0 ]; then echo "$(date +%T) FAILED $year (exit $rc)"; exit 1; fi
  save "$name $year"
done
[ -z "$unscored" ] || { echo "$(date +%T) RUNS DONE, NOT SCORED:$unscored"; exit 3; }
echo "$(date +%T) ALL DONE"
