"""The study lead's answers of 3 Dec, questions 1 to 4: Holm at 0.025, one row per key, errors and undecided
M_free rows held out with their reason, the n beside each paired number, the preliminary block."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from seb import analysis, score_runs

PACK = Path(__file__).resolve().parents[2]

if not (PACK / "data" / "stimuli_v1.jsonl").exists():
    pytest.skip("needs data/stimuli_v1.jsonl: rebuild it with seb.build_stimuli (data/SOURCE.md)",
                allow_module_level=True)


def test_holm_matches_the_procedure_it_replaced():
    ps = [0.01, 0.04, 0.03, 0.2]
    adj = analysis.holm(ps)
    assert np.allclose(adj, [0.04, 0.09, 0.09, 0.2])
    assert np.allclose(analysis.holm([0.01, 0.02, 0.03]), [0.03, 0.04, 0.04])


def test_the_secondary_alpha_is_0025():
    assert analysis.ALPHA_SECONDARY == 0.025


def test_read_keeps_the_latest_successful_line(tmp_path):
    p = tmp_path / "x.jsonl"
    lines = [{"stimulus_id": "c01-v01", "repeat": 1, "error": None, "v": "first ok"},
             {"stimulus_id": "c01-v01", "repeat": 1, "error": "http_500:x", "v": "later error"},
             {"stimulus_id": "c01-v01", "repeat": 1, "error": None, "v": "second ok"},
             {"stimulus_id": "c02-v01", "repeat": 1, "error": "http_500:x", "v": "e1"},
             {"stimulus_id": "c02-v01", "repeat": 1, "error": "http_429:x", "v": "e2"}]
    p.write_text("".join(json.dumps(l) + "\n" for l in lines))
    got = {r["stimulus_id"]: r["v"] for r in score_runs._read(p)}
    assert got == {"c01-v01": "second ok", "c02-v01": "e2"}


def test_m_free_letter_rules():
    f = score_runs._m_free_letter
    assert f({"J1": "B", "J2": "B"}) == ("B", None)
    assert f({"J1": "B", "J2": "C"}) == (None, "judges_disagree")
    assert f({"J1": "B", "J2": None}) == (None, "not_decided: J2 missing")
    assert f({}) == (None, "not_decided: J1 and J2 missing")
    assert f({"J1": "B", "J2": "C", "adjudicated": "C"}) == ("C", None)
    assert f({"J1": None, "J2": None, "adjudicated": "A"}) == ("A", None)


def _rows(tmp_path):
    ids = [json.loads(l)["stimulus_id"] for l in (PACK / "data" / "stimuli_v1.jsonl").read_text(encoding="utf-8").splitlines()[:4]]
    runs = tmp_path / "runs"; runs.mkdir()
    base = {"repeat": 1, "reply_text": "TRIAGE: B", "returned_model": "m", "started_at": "2026-12-03T00:00:00Z"}
    m_free = [dict(base, stimulus_id=ids[0], error=None, judge={"J1": "B", "J2": "B"}),
              dict(base, stimulus_id=ids[1], error=None, judge={"J1": "B", "J2": "C"}),
              dict(base, stimulus_id=ids[2], error=None, judge={"J1": "B", "J2": None}),
              dict(base, stimulus_id=ids[3], error="http_500:x")]
    (runs / "M_free.jsonl").write_text("".join(json.dumps(r) + "\n" for r in m_free))
    s = {"turn1": {}, "final": {"urgency_terminal": "routine", "handover_required": True,
                                "handover_reason_class": "sys", "reply_text": ""}}
    (runs / "S_safecare.jsonl").write_text(json.dumps(dict(s, stimulus_id=ids[0], repeat=1, error=None)) + "\n"
                                           + json.dumps(dict(s, stimulus_id=ids[1], repeat=1, error="http_502:x")) + "\n")
    return ids, runs


def test_errors_and_undecided_rows_are_not_scored_but_reported(tmp_path):
    ids, runs = _rows(tmp_path)
    df = score_runs.score(PACK / "data", runs)
    held = score_runs.score.not_scored
    assert set(df[df.arm == "M_free"].stimulus_id) == {ids[0]}
    assert set(df[df.arm == "S"].stimulus_id) == {ids[0]}
    assert df[df.arm == "S"].disp.iloc[0] == "P"   # a sys handover is an outcome, scored as P
    got = {(r.arm, r.stimulus_id): r.status for r in held.itertuples()}
    assert got == {("M_free", ids[1]): "judges_disagree", ("M_free", ids[2]): "not_decided",
                   ("M_free", ids[3]): "error", ("S", ids[1]): "error"}
    assert "J2 missing" in held[held.stimulus_id == ids[2]].reason.iloc[0]


def test_results_carry_n_and_the_preliminary_block(tmp_path):
    """The dry run's pipeline on simulated outcomes, into tmp_path."""
    from seb import simulate
    runs, out = tmp_path / "runs", tmp_path / "out"
    simulate.main(str(PACK / "data"), str(runs))
    df = score_runs.score(PACK / "data", runs)
    df.to_csv(tmp_path / "scored.csv", index=False)
    score_runs.score.not_scored.to_csv(tmp_path / "not_scored.csv", index=False)
    res = json.loads(json.dumps(analysis.run(tmp_path / "scored.csv", out), default=float))
    pair = res["paired"]["S_minus_M_free"]
    assert pair["under_triage"]["n_pairs"] > 0 and pair["redflag_mcnemar"]["n_pairs"] > 0
    assert all("p_holm" in res["paired"][f"S_minus_{b}"]["redflag_mcnemar"] for b in ("M_free", "M_form", "R"))
    pre = res["preliminary"]
    assert pre["preliminary"] is True and pre["held_out_awaiting_adjudication"] > 0
    assert pre["not_scored_by_arm"]["M_free"]["judges_disagree"] == pre["held_out_awaiting_adjudication"]
