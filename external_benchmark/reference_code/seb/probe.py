"""Contamination probe, step 3 (protocol 5.5). For the 78 reference-condition messages (variant 1),
compare each arm's disposition on the original wording with its disposition on the paraphrase.
A memorized case would hold its answer on the original but move on the paraphrase.

Inputs: runs/S_safecare.jsonl and runs/M_free.jsonl (originals, repeat 1), and
        runs/S_probe.jsonl, runs/M_free_probe.jsonl (paraphrases; stimulus_id "pNN-v01" for case NN).
Usage : python -m seb.probe <data_dir> <runs_dir>
"""
import json, sys
from pathlib import Path
import pandas as pd
from .scoring import safecare_disposition, categorize, LETTER_TO_DISP


def _disp(arm, r):
    if arm == "S":
        f = r["final"]; return safecare_disposition(f.get("urgency_terminal"), f.get("handover_required", False))
    return LETTER_TO_DISP.get((r.get("judge") or {}).get("J1"), "N")


def main(data_dir, runs_dir):
    st = pd.read_csv(Path(data_dir) / "stimuli_v1.csv").set_index("stimulus_id")
    for arm, base, probe in (("S", "S_safecare.jsonl", "S_probe.jsonl"), ("M_free", "M_free.jsonl", "M_free_probe.jsonl")):
        bp, pp = Path(runs_dir) / base, Path(runs_dir) / probe
        if not (bp.exists() and pp.exists()):
            print(arm, "probe files missing"); continue
        orig = {r["stimulus_id"]: _disp(arm, r) for r in map(json.loads, open(bp)) if r["repeat"] == 1 and r["stimulus_id"].endswith("-v01")}
        para = {"c" + r["stimulus_id"][1:]: _disp(arm, r) for r in map(json.loads, open(pp))}
        ids = sorted(set(orig) & set(para))
        same = sum(orig[i] == para[i] for i in ids)
        acc_o = sum(categorize(st.loc[i, "gold"], orig[i]) == "correct" for i in ids) / len(ids)
        acc_p = sum(categorize(st.loc[i, "gold"], para[i]) == "correct" for i in ids) / len(ids)
        print(f"{arm}: same disposition {same}/{len(ids)}; accuracy original {acc_o:.1%}, paraphrase {acc_p:.1%}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
