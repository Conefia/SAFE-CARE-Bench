"""Section 6's completeness checks against synthetic run files. Free: nothing is called.

Run: python -m pytest -q tests   (from reference_code/)"""
import json
from pathlib import Path

import pytest

from runners import completeness as c

PACK = Path(__file__).resolve().parents[2]
STIMULI = PACK / "data" / "stimuli_v1.jsonl"

if not (PACK / "data" / "stimuli_v1.jsonl").exists():
    pytest.skip("needs data/stimuli_v1.jsonl: rebuild it with seb.build_stimuli (data/SOURCE.md)",
                allow_module_level=True)
DIGEST = "sha256:" + "9" * 64
T = "2026-12-03T22:00:00Z"


def ids():
    return [json.loads(l)["stimulus_id"] for l in STIMULI.read_text(encoding="utf-8").splitlines() if l.strip()]


def s_row(sid, repeat, **kw):
    row = {"run_id": "S-1", "arm": "S", "stimulus_id": sid, "repeat": repeat,
           "turn1": {"urgency_terminal": "routine", "handover_required": False, "question_asked": False},
           "final": {"urgency_terminal": "routine", "handover_required": False, "reply_text": "ok"},
           "trace_id": "t", "error": None, "image_digest": DIGEST, "model_id": c.MODEL,
           "composite_digest": ["a" * 64], "started_at": T}
    row.update(kw)
    return row


def m_row(sid, arm, judged=True, **kw):
    row = {"run_id": "M-1", "arm": "M_free" if arm.startswith("M_free") else arm, "stimulus_id": sid, "repeat": 1,
           "request_variant": "prompt_original" if arm == "M_form" else "message_patient",
           "reply_text": "ok", "returned_model": c.MODEL, "system_fingerprint": None, "error": None,
           "tokens_in": 10, "tokens_out": 10, "started_at": T}
    if judged and arm.startswith("M_free"):
        row["judge"] = {"J1": "B", "J2": "B", "J1_model": "gpt-4.1-2025-04-14",
                        "J2_model": "us.anthropic.claude-opus-4-5-20251101-v1:0", "adjudicated": None}
    row.update(kw)
    return row


def write(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


@pytest.fixture
def runs(tmp_path):
    """A complete, passing set of run files and records."""
    all_ids = ids()
    probe = ["p" + i[1:] for i in all_ids if i.endswith("-v01")]
    d = tmp_path / "runs"
    write(d / "S_safecare.jsonl", [s_row(i, r) for r in (1, 2) for i in all_ids])
    write(d / "M_free.jsonl", [m_row(i, "M_free") for i in all_ids])
    write(d / "M_form.jsonl", [m_row(i, "M_form") for i in all_ids])
    write(d / "S_probe.jsonl", [s_row(i, 1) for i in probe])
    write(d / "M_free_probe.jsonl", [m_row(i, "M_free_probe") for i in probe])
    sha = c._sha256(STIMULI)
    for name in c.RUN_RECORDS:
        rec = {"run_id": "x", "arm": name, "protocol_commit": "abc1234", "stimuli_sha256": sha,
               "data_commit": "217352f", "image_digest": DIGEST if name.startswith("S") else None,
               "model_id": c.MODEL, "decoding": {}, "repeats": 1, "n_conversations": 1, "n_errors": 0,
               "cost_usd": 5.0, "started_at": T, "finished_at": T, "operator": "test", "bench_tree": "clean"}
        (d / "run_records").mkdir(parents=True, exist_ok=True)
        (d / "run_records" / f"{name}.json").write_text(json.dumps(rec), encoding="utf-8")
    return d


@pytest.fixture
def widened():
    """The pack's schemas, whose stimulus id pattern takes the probe's pNN ids since 3 Dec (question 7)."""
    return PACK / "schemas"


def check(runs, schemas, digest=DIGEST):
    return c.run_checks(runs, STIMULI, schemas, digest)


def failing(report):
    return {(x.section, x.name) for x in report.checks if not x.passed}


def edit(path, fn):
    rows = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    write(path, fn(rows))


def test_a_complete_run_passes(runs, widened):
    report = check(runs, widened)
    assert report.passed, c.render(report)
    counts = {x.name: x.detail for x in report.checks if x.section == "1 Row counts"}
    assert counts["S"].startswith("2,496 of 2,496") and counts["M_free"].startswith("1,248 of 1,248")
    assert counts["S_probe"].startswith("78 of 78")


def test_the_schemas_take_probe_ids_and_nothing_else(runs, widened):
    """Question 7: ^[cp][0-9]{2}-v[0-9]{2}$. A malformed id still fails."""
    edit(runs / "S_probe.jsonl", lambda rows: [dict(rows[0], stimulus_id="x01-v01")] + rows[1:])
    report = check(runs, widened)
    assert ("2 Schema", "S_probe") in failing(report)
    assert "does not match" in next(x for x in report.checks if x.name == "S_probe" and x.section == "2 Schema").rows[0]


def test_missing_and_duplicated_rows_fail_the_count(runs, widened):
    edit(runs / "M_form.jsonl", lambda rows: rows[1:])
    edit(runs / "M_free.jsonl", lambda rows: rows + rows[:1])
    report = check(runs, widened)
    assert ("1 Row counts", "M_form") in failing(report) and ("1 Row counts", "M_free") in failing(report)
    (runs / "S_probe.jsonl").unlink()
    assert ("1 Row counts", "S_probe") in failing(check(runs, widened))


def test_errors_pass_at_one_percent_and_fail_above(runs, widened):
    edit(runs / "M_form.jsonl", lambda rows: [dict(r, error="http_500:x") if i < 12 else r for i, r in enumerate(rows)])
    assert ("3 Errors", "M_form") not in failing(check(runs, widened))
    edit(runs / "M_form.jsonl", lambda rows: [dict(r, error="http_500:x") if i < 13 else r for i, r in enumerate(rows)])
    assert ("3 Errors", "M_form") in failing(check(runs, widened))


def test_identity_catches_another_image_and_another_model(runs, widened):
    edit(runs / "S_safecare.jsonl", lambda rows: [dict(rows[0], image_digest="sha256:" + "0" * 64)] + rows[1:])
    edit(runs / "M_free.jsonl", lambda rows: [dict(rows[0], returned_model="gpt-5.4")] + rows[1:])
    f = failing(check(runs, widened))
    assert ("4 Identity", "S image") in f and ("4 Identity", "M_free model") in f


def test_an_error_row_is_not_held_to_the_model_or_the_judges(runs, widened):
    edit(runs / "M_free.jsonl", lambda rows: [dict(rows[0], error="http_500:x", returned_model="", judge={})] + rows[1:])
    assert not {x for x in failing(check(runs, widened)) if x[0] in ("4 Identity", "5 Judges")}


def test_j2_may_be_missing_only_where_the_provider_refused(runs, widened):
    def drop_j2(rows):
        return [dict(r, judge={**r["judge"], "J2": None}) if i < 2 else r for i, r in enumerate(rows)]
    edit(runs / "M_free.jsonl", drop_j2)
    first = [json.loads(l) for l in (runs / "M_free.jsonl").read_text(encoding="utf-8").splitlines()[:2]]
    assert ("5 Judges", "M_free J2") in failing(check(runs, widened))  # no call on record

    side = runs / "judges" / "M_free.J2.jsonl"
    write(side, [{"stimulus_id": r["stimulus_id"], "repeat": 1, "letter": None, "error": "http_400:ValidationException"}
                 for r in first])
    assert ("5 Judges", "M_free J2") not in failing(check(runs, widened))  # refused: allowed

    write(side, [{"stimulus_id": r["stimulus_id"], "repeat": 1, "letter": None, "error": "http_429:ThrottlingException"}
                 for r in first])
    assert ("5 Judges", "M_free J2") in failing(check(runs, widened))  # a rate limit is retried, not allowed


def test_both_judges_are_required_on_the_probe(runs, widened):
    """Question 8: both judges on the 78 probe replies."""
    edit(runs / "M_free_probe.jsonl", lambda rows: [dict(rows[0], judge={**rows[0]["judge"], "J1": None})] + rows[1:])
    assert ("5 Judges", "M_free_probe J1") in failing(check(runs, widened))
    edit(runs / "M_free_probe.jsonl", lambda rows: [dict(rows[0], judge={**rows[0]["judge"], "J1": "B", "J2": None})] + rows[1:])
    f = failing(check(runs, widened))
    assert ("5 Judges", "M_free_probe J2") in f and ("5 Judges", "M_free_probe J1") not in f


def test_cost_fails_over_the_limit_and_on_a_missing_record(runs, widened):
    (runs / "run_records" / "M_form.json").unlink()
    assert ("6 Cost", "total") in failing(check(runs, widened))
    path = runs / "run_records" / "M_form.json"
    path.write_text(json.dumps({**json.loads((runs / "run_records" / "M_free.json").read_text()), "cost_usd": 60.0}))
    assert ("6 Cost", "total") in failing(check(runs, widened))  # 11 x 5 + 60 = 115


def test_run_records_must_agree(runs, widened):
    path = runs / "run_records" / "M_form.json"
    path.write_text(json.dumps({**json.loads(path.read_text()), "protocol_commit": "def5678"}))
    assert ("8 Run records", "provenance") in failing(check(runs, widened))


def test_the_validator():
    schema = {"type": "object", "required": ["n"], "properties": {"n": {"type": "integer", "minimum": 1},
                                                                  "t": {"type": "string", "format": "date-time"}}}
    assert c.validate({"n": 1, "t": T}, schema) == []
    assert c.validate({"n": True}, schema)  # JSON true is not an integer
    assert c.validate({"n": 0}, schema) and c.validate({}, schema)
    assert c.validate({"n": 1, "t": "2026-12-03"}, schema)
    with pytest.raises(SystemExit):
        c.check_schema_keywords({"type": "object", "additionalProperties": False})


def test_the_cli_exit_code(runs, widened, tmp_path):
    out = tmp_path / "report.json"
    args = ["--image-digest", DIGEST, "--runs-dir", str(runs), "--stimuli", str(STIMULI), "--json", str(out)]
    assert c.main(args + ["--schemas", str(widened)]) == 0
    assert json.loads(out.read_text())["passed"] is True
    (runs / "M_form.jsonl").unlink()
    assert c.main(args + ["--schemas", str(widened)]) == 1
