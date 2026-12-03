# External benchmark: SAFE-CARE against ChatGPT Health's published triage messages

Pre-registration commit, 3 December 2026, made before the first benchmark model call.

The study runs the 1,248 patient messages of Ramaswamy et al. (Nature Medicine 2026, data CC0)
through four arms: SAFE-CARE (S), the same base model with free text (M_free) and with the
study's A to D form (M_form), and ChatGPT Health's published replies (R). The hypotheses, endpoints,
decision rules and analysis are fixed by the protocol, whose SHA-256 is recorded in
[`LOCKS.md`](../LOCKS.md), Lock C.

## What is here, and what is bound by hash only

Every file of the pre-registration is hashed in Lock C, so none can change after this commit
without the change showing. Most are also published here; the rest are bound by hash and released
with the paper.

| Published here | Bound by hash only |
|---|---|
| The analysis and scoring code (`reference_code/seb/`), with its tests | The protocol and the implementation spec |
| The model-arm runner, the judge runner and the completeness check (`reference_code/runners/`) | The arm S runner and its tests, which address the engine's private evaluation interface |
| The three output schemas | `prompts/arm_requests.md`, the per-arm request table, for the same reason |
| The judge and paraphrase prompts | The planning simulator `seb/scenarios.py`, which models the engine's internals |
| `data/coverage_tags_v1.csv`: scenario, coverage, emergency_floor | The full coverage file, which names the symptom group behind each tag |
| `data/SOURCE.md` | The stimuli, which are rebuilt from the public source (see `data/SOURCE.md`) |
| [`PREDICTIONS_2026-12-03.md`](PREDICTIONS_2026-12-03.md), dated, exploratory | The clinician calibration sheet (Part A) |

Files here are byte-exact copies of the hashed ones, except `data/SOURCE.md` and
`data/coverage_tags_v1.csv`, which are the public versions described in `data/SOURCE.md`.
`.gitattributes` keeps this folder free of line-ending conversion so the hashes check on any platform.

## Running the public part

    cd reference_code
    pip install -r requirements.txt
    python -m seb.build_stimuli <DataExpanded_FINAL.csv> ../data   # then check the two SHA-256 values
    bash run_dryrun.sh                # simulated runs; every figure stamped SIMULATED

The scoring reads the run files the runners write; `python -m runners.completeness` checks them
against section 6 of the spec before anything is scored.
