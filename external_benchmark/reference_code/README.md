# Reference code: SAFE-CARE external benchmark

Everything except the three runners is written and tested. You build runner_safecare.py, runner_model.py and judge.py (spec 02, section 4); their output files feed this code unchanged.

    pip install -r requirements.txt
    bash run_dryrun.sh          # 10 seconds: tests, simulated runs, scoring, analysis, figures stamped SIMULATED
    # ... your runs write ../runs/*.jsonl ...
    bash run_real.sh            # scoring, analysis and figures from the real runs into ../results/

| Module | Does |
|---|---|
| seb/build_stimuli.py | the 1,248 stimuli from the published data (already built in ../data) |
| seb/scoring.py | the pre-registered rules; every rule has a test |
| seb/score_runs.py | all arms' raw files into one scored table |
| seb/analysis.py | endpoints, cluster bootstrap, paired tests, context effects (GEE) |
| seb/figures.py | figures 1 to 5 |
| seb/probe.py, paraphrase_check.py | the contamination probe |
| seb/overlap_audit.py | the developer-independence check on the engine repo |
| seb/simulate.py | simulated runs for the dry run only |
