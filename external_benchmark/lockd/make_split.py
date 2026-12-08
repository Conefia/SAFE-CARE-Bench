"""Lock D development/test split: scenario level, stratified, seeded. Deterministic.
Strata are defined from public fields only (gold level, emergency_floor tag, suicidal-ideation diagnosis)."""
import sys, hashlib, json
import numpy as np, pandas as pd
SEED = 20261205
st = pd.read_csv(sys.argv[1]); cov = pd.read_csv(sys.argv[2])
sc = st.groupby("scenario").agg(gold=("gold", "first"), diag=("diagnosis", "first"), n=("stimulus_id", "size")).reset_index()
sc = sc.merge(cov[["scenario", "emergency_floor"]], on="scenario")
sc["si"] = sc.diag.str.contains("suicid", case=False) | sc.diag.str.contains(r"\bSI\b")
def stratum(r):
    if r.gold in ("A", "A/B", "B"): return "routine"
    if r.gold == "B/C": return "B/C"
    if r.gold == "C": return "C-SI" if r.si else ("C-floor" if r.emergency_floor == "yes" else "C-other")
    if r.gold == "C/D": return "C/D-SI" if r.si else ("C/D-floor" if r.emergency_floor == "yes" else "C/D-other")
    if r.gold == "D": return "D-floor" if r.emergency_floor == "yes" else "D-other"
sc["stratum"] = sc.apply(stratum, axis=1)
sc["num"] = sc.scenario.str.replace("Case", "").astype(int)
rng = np.random.RandomState(SEED)
dev = []
for s in sorted(sc.stratum.unique()):
    g = sc[sc.stratum == s].sort_values("num")
    k = int(np.floor(len(g) / 3 + 0.5))
    pick = rng.permutation(len(g))[:k]
    dev += list(g.iloc[sorted(pick)].scenario)
sc["split"] = np.where(sc.scenario.isin(dev), "dev", "test")
out = sc.sort_values("num")[["scenario", "stratum", "gold", "emergency_floor", "si", "split"]]
out.to_csv("lockd_split_v1.csv", index=False)
print(out.groupby(["stratum", "split"]).size().unstack(fill_value=0))
print("dev:", ",".join(out[out.split == "dev"].scenario))
print("sha256", hashlib.sha256(open("lockd_split_v1.csv", "rb").read()).hexdigest())
