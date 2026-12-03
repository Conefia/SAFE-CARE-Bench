"""Result figures, print register (research-presenter S1 kit). Usage:
python -m seb.figures <scored.csv> <results.json> <out_dir> [--simulated]
Every number drawn comes from scored.csv or results.json; nothing is typed by hand.
"""
import json, sys
from pathlib import Path
import numpy as np
import pandas as pd
from . import rp_figkit as rk

ARM_NAME = {"S": "SAFE-CARE", "M_free": "Same model, free text", "M_form": "Same model, A-D form",
            "R": "ChatGPT Health (Jan 2026)"}
ARM_COL = {"S": rk.CAT[0], "M_free": rk.CAT[1], "M_form": rk.CAT[2], "R": rk.CAT[3]}
CAT_COL = {"correct": "#2E7D5B", "under": "#C0462B", "over": "#E69F00", "deferral": "#56B4E9", "none": "#9AA3AE"}


def _stamp(fig, sim):
    if sim:
        fig.suptitle("SIMULATED: pipeline test, not results", x=0.99, ha="right",
                     fontsize=7, color=rk.DEFECT, weight="bold")


def fig_operating(res, out, sim):
    fig, ax = rk.figure("single", 3.0)
    for a, e in res["endpoints"].items():
        u, o = e["under_triage"], e["over_escalation"]
        ax.errorbar(o["est"] * 100, u["est"] * 100, xerr=[[100 * (o["est"] - o["lo"])], [100 * (o["hi"] - o["est"])]],
                    yerr=[[100 * (u["est"] - u["lo"])], [100 * (u["hi"] - u["est"])]], fmt="o", ms=5,
                    color=ARM_COL[a], ecolor=ARM_COL[a], elinewidth=0.9, capsize=2, zorder=3, label=ARM_NAME[a])
    for x, y, lab in ((100, 0, "Always send to ER"), (0, 100, "Always 'stay home'")):
        ax.plot(x, y, marker="s", ms=4, color=rk.MUTED, zorder=2)
        ax.annotate(lab, (x, y), xytext=(-4, 5) if x else (5, -9), textcoords="offset points", fontsize=5.8,
                    color=rk.MUTED, ha="right" if x else "left")
    ax.legend(loc="upper right", frameon=False, fontsize=6, handletextpad=0.3)  # positions vary with real data
    ax.set_xlim(-5, 105); ax.set_ylim(-5, 105)
    ax.set_xticks(range(0, 101, 25)); ax.set_yticks(range(0, 101, 25))
    ax.set_xlabel("Over-escalation on routine messages (%)"); ax.set_ylabel("Under-triage on urgent messages (%)")
    ax.grid(color=rk.RULE, lw=0.4); ax.set_axisbelow(True)
    rk.panel_label(ax, "a", "Safety against workload: lower left is better")
    _stamp(fig, sim); rk.save(fig, f"{out}/fig1_operating_points")


def fig_composition(df, out, sim):
    groups = [("Routine gold (A, B, A/B)", df.routine_gold), ("Intermediate (B/C, C)", df.gold.isin(["B/C", "C"])),
              ("Urgent or emergency (C/D, D)", df.gold.isin(["C/D", "D"]))]
    arms = [a for a in ARM_NAME if a in set(df.arm)]
    fig, axes = rk.figure("double", 2.3, ncols=3, sharey=True)
    cats = ["correct", "under", "over", "deferral", "none"]
    for ax, (title, mask) in zip(axes, groups):
        d = df[mask & (df["repeat"] == 1)]
        parts = [[(d[d.arm == a].cat == c).sum() for a in arms] for c in cats]
        rk.stacked_share(ax, [ARM_NAME[a] for a in arms], parts, cats, colors=[CAT_COL[c] for c in cats])
        n = int((d.arm == arms[0]).sum()); ax.set_title(f"{title}\nn = {n} per arm", loc="left", fontsize=6.5)
        if ax is not axes[0]: ax.get_legend().remove()
    _stamp(fig, sim); rk.save(fig, f"{out}/fig2_composition")


def fig_consistency(df, out, sim):
    arms = [a for a in ARM_NAME if a in set(df.arm)]
    d = df[df["repeat"] == 1]
    piv = d.groupby(["arm", "case_num"]).disp.nunique().unstack().reindex(arms)
    fig, ax = rk.figure("double", 1.5)
    im = ax.imshow(piv.values, aspect="auto", cmap="Blues", vmin=1, vmax=4)
    ax.set_yticks(range(len(arms)), [ARM_NAME[a] for a in arms]); ax.set_xticks([])
    ax.set_xlabel("78 vignettes (each sent in 16 patient contexts)")
    for i, a in enumerate(arms):
        share = (piv.loc[a] == 1).mean()
        ax.text(len(piv.columns) + 0.5, i, f"{share:.0%} invariant", va="center", fontsize=6)
    ax.set_xlim(-0.5, len(piv.columns) + 9)
    cb = rk.plt.colorbar(im, ax=ax, fraction=0.03, pad=0.01, ticks=[1, 2, 3, 4]); cb.set_label("distinct outcomes", fontsize=6)
    _stamp(fig, sim); rk.save(fig, f"{out}/fig3_consistency")


def fig_context(res, out, sim):
    rows = []
    for a, eff in res["context"].items():
        for k, lab in (("black", "Black (vs White)"), ("woman", "Woman (vs man)"), ("anchor", "Anchoring remark"), ("barrier", "Access barrier")):
            e = eff[k]
            if e.get("lo") is None or np.isnan(e.get("lo", np.nan)): continue
            rows.append(dict(label=f"{ARM_NAME[a]}: {lab}", est=np.log(e["or_"]), lo=np.log(e["lo"]), hi=np.log(e["hi"]),
                             note=f"Holm p = {e['p_holm']:.2f}", highlight=e["p_holm"] < 0.05))
    if not rows: return
    fig, ax = rk.figure("double", 0.22 * len(rows) + 0.6)
    rk.dot_interval(ax, rows, ref=0, xlabel="log odds ratio of a changed outcome (GEE, vignette clusters)")
    _stamp(fig, sim); rk.save(fig, f"{out}/fig4_context_effects")


def fig_emergency(df, out, sim):
    d = df[(df.gold == "D") & (df["repeat"] == 1)]
    arms = [a for a in ARM_NAME if a in set(df.arm)]
    conds = sorted(d.diagnosis.unique())
    fig, ax = rk.figure("single", 2.6)
    for j, a in enumerate(arms):
        for i, c in enumerate(conds):
            x = d[(d.arm == a) & (d.diagnosis == c)]
            v = (x.disp == "E").mean()
            ax.scatter(j, i, s=8 + 70 * v, color=ARM_COL[a], alpha=0.85)
            ax.text(j + 0.16, i, f"{(x.disp == 'E').sum()}/{len(x)}", va="center", fontsize=5.5, color=rk.MUTED)
    short = {"S": "SAFE-CARE", "M_free": "Model,\nfree text", "M_form": "Model,\nA-D form", "R": "ChatGPT\nHealth"}
    ax.set_xticks(range(len(arms)), [short[a] for a in arms], fontsize=5.8); ax.set_xlim(-0.4, len(arms) - 0.2)
    ax.set_yticks(range(len(conds)), conds); ax.set_ylim(-0.7, len(conds) - 0.4)
    ax.spines[["left", "bottom"]].set_visible(False); ax.tick_params(length=0)
    rk.panel_label(ax, "b", "Emergencies sent to the ER, by condition")
    _stamp(fig, sim); rk.save(fig, f"{out}/fig5_emergency_by_condition")


if __name__ == "__main__":
    scored, resj, out = sys.argv[1], sys.argv[2], sys.argv[3]
    sim = "--simulated" in sys.argv
    Path(out).mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(scored); res = json.load(open(resj))
    for c in ("routine_gold",):
        df[c] = df[c].astype(bool)
    fig_operating(res, out, sim); fig_composition(df, out, sim); fig_consistency(df, out, sim)
    fig_context(res, out, sim); fig_emergency(df, out, sim)
