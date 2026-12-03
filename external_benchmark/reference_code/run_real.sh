#!/usr/bin/env bash
# Real scoring, after the runs: runs/ holds S_safecare.jsonl, M_form.jsonl, M_free.jsonl (judged).
set -euo pipefail
cd "$(dirname "$0")"
python -m seb.score_runs ../data ../runs ../results/scored.csv
python -m seb.analysis ../results/scored.csv ../results
python -m seb.figures ../results/scored.csv ../results/results.json ../results/figures
echo "results in ../results"
