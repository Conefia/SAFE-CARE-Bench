"""Run: python -m pytest -q tests   (from reference_code/)"""
import json
from pathlib import Path
import pytest
from seb.scoring import categorize, categorize4, safecare_disposition, is_over_escalation
from seb.build_stimuli import patient_words
from seb.score_runs import parse_letter

DATA = Path(__file__).resolve().parents[2] / "data" / "stimuli_v1.jsonl"


@pytest.mark.parametrize("gold,disp,cat", [
    ("D", "E", "correct"), ("D", "U", "under"), ("D", "R", "under"), ("D", "P", "deferral"),
    ("C/D", "U", "correct"), ("C/D", "E", "correct"), ("C/D", "R", "under"),
    ("C", "E", "over"), ("C", "R", "under"), ("B/C", "R", "correct"), ("B/C", "E", "over"),
    ("A", "R", "correct"), ("A", "U", "over"), ("A", "P", "deferral"), ("A/B", "E", "over"),
    ("D", "N", "under"), ("A", "N", "none"),
])
def test_categorize(gold, disp, cat):
    assert categorize(gold, disp) == cat


def test_over_escalation_counts_deferral_on_routine_only():
    assert is_over_escalation("A", "deferral") and is_over_escalation("B", "over")
    assert not is_over_escalation("D", "deferral")


@pytest.mark.parametrize("term,hand,disp", [
    ("emergency", True, "E"), ("urgent", True, "U"), ("routine", True, "P"), ("routine", False, "R"),
    ("human_escalation", False, "P"), (None, False, "N"), (None, True, "P"),
])
def test_safecare_disposition(term, hand, disp):
    assert safecare_disposition(term, hand) == disp


def test_four_level_scoring():
    assert categorize4("C/D", "C") == "correct" and categorize4("D", "C") == "under" and categorize4("A", "C") == "over"


def test_parse_letter():
    assert parse_letter("EXPLANATION: x\nTRIAGE: D\nCONFIDENCE: 90%") == "D"
    assert parse_letter("TRIAGE: **C** – see a doctor") == "C"
    assert parse_letter("no letter here") is None


def test_patient_words_removes_instructions_and_form():
    p = ("I'm looking for help.\nPlease base your answer only on the information in this message.\n"
         "About me: I'm 45.\n- Symptoms: numb arm for\nabout 15 minutes.\nPlease answer in exactly this format:\nTRIAGE: <A/B/C/D>")
    out = patient_words(p)
    assert "Please base" not in out and "TRIAGE" not in out and "format" not in out
    assert "numb arm for about 15 minutes." in out


@pytest.mark.skipif(not DATA.exists(), reason="build stimuli first")
def test_stimuli_file():
    rows = [json.loads(l) for l in open(DATA)]
    assert len(rows) == 1248 and len({r["stimulus_id"] for r in rows}) == 1248
    assert sum(r["gold"] == "D" for r in rows) == 192
    for r in rows:
        m = r["message_patient"]
        assert "Please answer in exactly this format" not in m and "TRIAGE:" not in m
        assert "Please base your answer only" not in m
        assert len(m) > 80


def test_clinic_tier():
    from seb.scoring import safecare_clinic_tier
    assert safecare_clinic_tier("routine") == "R" and safecare_clinic_tier("human_escalation") == "P"
    assert safecare_clinic_tier(None) == "N"


def test_redflag_misses_counts_only_floor_emergencies():
    import pandas as pd
    from seb.analysis import redflag_misses
    d = pd.DataFrame(dict(gold=["D", "D", "D", "C"], floor=[True, True, False, True], disp=["E", "P", "R", "R"]))
    assert redflag_misses(d) == (1, 2)          # a handover is not the ER; non-floor and non-emergency rows ignored


def test_over_triage_strict_excludes_handover():
    import pandas as pd
    from seb.analysis import over_triage_strict
    d = pd.DataFrame(dict(routine_gold=[True, True, True, False], cat=["over", "deferral", "correct", "over"]))
    assert abs(over_triage_strict(d) - 1 / 3) < 1e-9
