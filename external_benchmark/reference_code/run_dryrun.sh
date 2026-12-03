#!/usr/bin/env bash
# Dry run on SIMULATED outcomes: proves the whole pipeline before any engine call. ~10 seconds.
set -euo pipefail
cd "$(dirname "$0")"
python -m pytest -q tests
python -m seb.simulate ../data ../_dryrun/runs
python -m seb.score_runs ../data ../_dryrun/runs ../_dryrun/scored.csv
python -m seb.analysis ../_dryrun/scored.csv ../_dryrun/out
python -m seb.figures ../_dryrun/scored.csv ../_dryrun/out/results.json ../_dryrun/figures --simulated
echo "dry run complete: see ../_dryrun/figures (every figure is stamped SIMULATED)"
