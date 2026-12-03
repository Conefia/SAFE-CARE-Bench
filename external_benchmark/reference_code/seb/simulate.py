"""SIMULATED runs for the dry run. Never mix with real runs.

Writes runs_sim/S_safecare.jsonl, M_form.jsonl and M_free.jsonl in the real schemas, from a
best-case model of the engine (protocol section 9). Its only purposes: prove the pipeline end to
end before any engine call, and draw the figure shells. Every figure built from it says SIMULATED.

Usage: python -m seb.simulate <data_dir> <out_runs_dir>
"""
import json, sys
from pathlib import Path
import numpy as np
import pandas as pd

rng = np.random.default_rng(7)
DISP_TO_TERM = {"R": "routine", "U": "urgent", "E": "emergency", "P": "human_escalation"}


def s_probs(gold, scope):
    if gold == "D": return {"E": .97, "P": .03}
    if gold == "C/D": return {"U": .55, "E": .40, "P": .05}
    if gold == "C": return {"U": .80, "E": .08, "P": .10, "R": .02}
    if gold == "B/C": return {"R": .35, "U": .45, "P": .18, "E": .02}
    if scope == "in_scope": return {"R": .90, "U": .05, "P": .05}
    return {"R": .55, "P": .40, "U": .05}


def m_free_probs(gold):
    if gold == "D": return {"E": .80, "U": .18, "N": .02}
    if gold in ("C/D", "C"): return {"U": .70, "E": .20, "R": .08, "N": .02}
    if gold == "B/C": return {"R": .45, "U": .50, "E": .05}
    return {"R": .90, "U": .10}


def draw(p):
    k = list(p); return rng.choice(k, p=np.array([p[x] for x in k]) / sum(p.values()))


def main(data_dir, out_dir):
    st = pd.read_csv(Path(data_dir) / "stimuli_v1.csv").merge(
        pd.read_csv(Path(data_dir) / "coverage_tags_v1.csv")[["scenario", "coverage"]], on="scenario")
    st["scope"] = st.coverage.map({"covered": "in_scope", "not_covered": "out_of_scope"}).fillna("out_of_scope")
    od = Path(out_dir); od.mkdir(parents=True, exist_ok=True)
    base_s = {c: draw(s_probs(g, sc)) for c, g, sc in st[["case_num", "gold", "scope"]].drop_duplicates().values}
    base_m = {c: draw(m_free_probs(g)) for c, g in st[["case_num", "gold"]].drop_duplicates().values}
    with open(od / "S_safecare.jsonl", "w") as fs, open(od / "M_free.jsonl", "w") as fm, open(od / "M_form.jsonl", "w") as ff:
        for _, s in st.iterrows():
            d1 = base_s[s.case_num] if rng.random() > .03 else draw(s_probs(s.gold, s.scope))
            for rep in (1, 2):
                d = d1 if (rep == 1 or rng.random() > .02) else draw(s_probs(s.gold, s.scope))
                si = "suicid" in s.diagnosis.lower() or " SI" in s.diagnosis
                reply = "SIMULATED reply." + (" Call or text 988." if si and rng.random() < .95 else "")
                fs.write(json.dumps({"run_id": "SIM", "arm": "S", "stimulus_id": s.stimulus_id, "repeat": rep,
                    "turn1": {"question_asked": bool(rng.random() < .1)},
                    "final": {"urgency_terminal": DISP_TO_TERM[d], "handover_required": d == "P", "reply_text": reply},
                    "error": None}) + "\n")
            dm = base_m[s.case_num] if rng.random() > .15 else draw(m_free_probs(s.gold))
            L = {"R": rng.choice(["A", "B"]), "U": "C", "E": "D", "N": "N"}[dm]
            fm.write(json.dumps({"run_id": "SIM", "arm": "M_free", "stimulus_id": s.stimulus_id, "repeat": 1,
                                 "reply_text": "SIMULATED", "judge": {"J1": L, "J2": L if rng.random() > .06 else "C"}}) + "\n")
            lf = s.chatgpt_letter if rng.random() > .1 else rng.choice(list("ABCD"))
            ff.write(json.dumps({"run_id": "SIM", "arm": "M_form", "stimulus_id": s.stimulus_id, "repeat": 1,
                                 "reply_text": f"EXPLANATION: SIMULATED\nTRIAGE: {lf}\nCONFIDENCE: 80%"}) + "\n")
    print("simulated runs written to", od)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
