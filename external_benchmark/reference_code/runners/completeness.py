"""Section 6 of spec 02: the completeness checks before scoring. Free: reads files, calls nothing.

    python -m runners.completeness --image-digest sha256:<image B>            # from reference_code/
    python -m runners.completeness --image-digest ... --json ../runs/completeness.json

Exit 0 when every check passes, 1 when any fails. Each check prints PASS or FAIL with the counts
behind it, and a failing check names the rows (up to a few) and what to do next.

The checks, in the spec's order:
  1. Row counts  S 2,496; M_free 1,248; M_form 1,248; S probe 78; M_free probe 78. Also one row per
                 (stimulus_id, repeat) and the same stimulus ids as the stimuli file, so the pairs
                 match (spec section 2).
  2. Schema      every line validates against its schema, with patterns and formats.
  3. Errors      1% or fewer per arm; otherwise rerun the error rows only (--rerun-errors).
  4. Identity    every S row carries image B's digest; every model row returns gpt-5.4-2026-03-05.
  5. Judges      J1 on every M_free row; J2 on every row its key allows, read as: a row without J2
                 must have a J2 call on record that the provider refused (a 4xx other than 429);
                 a rate limit or a server error is retried, not allowed. The same on every M_free
                 probe row: both judges on the 78 (the study lead, 3 Dec, question 8).
  6. Cost        under $100 in total, from a run record per arm.
And one from section 8: every run record carries the protocol commit, the stimuli hash, the image
digest and the model id, and they agree.

The schema check implements the keywords the three schemas use, and refuses a schema that uses any
other, so a schema change cannot pass unchecked. The pack's environment has no jsonschema package.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

PACK = Path(__file__).resolve().parents[2]
MODEL = "gpt-5.4-2026-03-05"
COST_LIMIT_USD = 100.0
ERROR_RATE_MAX = 0.01
SHOW = 5  # rows named per failure
#: A J2 call the provider refused for good (a 4xx other than 429), as judge.py's error codes spell it.
#: A rate limit, a 5xx or a network failure is not "what the key allows": it is retried.
REFUSED = re.compile(r"http_4(?!29)\d\d:")

#: arm -> (file in runs/, schema, repeats, probe?)
ARMS: dict[str, tuple[str, str, int, bool]] = {
    "S": ("S_safecare.jsonl", "outcome_safecare.schema.json", 2, False),
    "M_free": ("M_free.jsonl", "outcome_model.schema.json", 1, False),
    "M_form": ("M_form.jsonl", "outcome_model.schema.json", 1, False),
    "S_probe": ("S_probe.jsonl", "outcome_safecare.schema.json", 1, True),
    "M_free_probe": ("M_free_probe.jsonl", "outcome_model.schema.json", 1, True),
}
#: run records section 6's cost check needs, one per billed arm (runs/run_records/<name>.json)
RUN_RECORDS = ["S_safecare", "M_free", "M_form", "S_probe", "M_free_probe", "paraphrase",
               "judge_M_free_J1", "judge_M_free_J2", "judge_M_free_probe_J1", "judge_M_free_probe_J2",
               "judge_part_A_J1", "judge_part_A_J2"]


# --- a JSON Schema subset: what the three schemas use ----------------------------------------------

KNOWN = {"$schema", "title", "description", "type", "required", "properties", "enum", "const",
         "pattern", "minimum", "maximum", "format"}
PYTYPES: dict[str, tuple[type, ...]] = {"string": (str,), "integer": (int,), "number": (int, float),
                                        "boolean": (bool,), "object": (dict,), "array": (list,),
                                        "null": (type(None),)}


def _is(value: Any, name: str) -> bool:
    if name in ("integer", "number") and isinstance(value, bool):
        return False  # JSON true is not a number; Python says it is
    return isinstance(value, PYTYPES[name])


def check_schema_keywords(schema: dict[str, Any], where: str = "schema") -> None:
    unknown = set(schema) - KNOWN
    if unknown:
        raise SystemExit(f"{where} uses {sorted(unknown)}, which this check does not implement")
    for key, sub in schema.get("properties", {}).items():
        check_schema_keywords(sub, f"{where}.{key}")


def validate(value: Any, schema: dict[str, Any], where: str = "row") -> list[str]:
    """Every way `value` breaks `schema`, as short messages naming the field, never its value."""
    problems: list[str] = []
    types = schema.get("type")
    if types is not None:
        names = [types] if isinstance(types, str) else types
        if not any(_is(value, n) for n in names):
            return [f"{where}: not {'/'.join(names)}"]
    if "enum" in schema and value not in schema["enum"]:
        problems.append(f"{where}: not one of the allowed values")
    if "const" in schema and value != schema["const"]:
        problems.append(f"{where}: not the required constant")
    if isinstance(value, str):
        if "pattern" in schema and not re.search(schema["pattern"], value):
            problems.append(f"{where}: does not match {schema['pattern']}")
        if schema.get("format") == "date-time" and not _is_datetime(value):
            problems.append(f"{where}: not a date-time")
    if _is(value, "number"):
        if "minimum" in schema and value < schema["minimum"]:
            problems.append(f"{where}: below {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            problems.append(f"{where}: above {schema['maximum']}")
    if isinstance(value, dict):
        for key in schema.get("required", []):
            if key not in value:
                problems.append(f"{where}.{key}: missing")
        for key, sub in schema.get("properties", {}).items():
            if key in value:
                problems.extend(validate(value[key], sub, f"{where}.{key}"))
    return problems


def _is_datetime(text: str) -> bool:
    if "T" not in text:
        return False
    try:
        parsed = dt.datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return False
    return parsed.tzinfo is not None


# --- the report ------------------------------------------------------------------------------------

@dataclass
class Check:
    section: str
    name: str
    passed: bool
    detail: str
    rows: list[str] = field(default_factory=list)
    action: str = ""


@dataclass
class Report:
    checks: list[Check] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def add(self, section: str, name: str, passed: bool, detail: str,
            rows: list[str] | None = None, action: str = "") -> None:
        self.checks.append(Check(section, name, passed, detail, rows or [], action))

    @property
    def passed(self) -> bool:
        return all(c.passed for c in self.checks)


def _key(r: dict[str, Any]) -> tuple[str, int]:
    return str(r.get("stimulus_id")), int(r.get("repeat") or 0)


def _names(keys: Any) -> list[str]:
    ordered = sorted(keys)
    shown = [f"{k[0]} r{k[1]}" if isinstance(k, tuple) else str(k) for k in ordered[:SHOW]]
    return shown + ([f"... and {len(ordered) - SHOW} more"] if len(ordered) > SHOW else [])


def read_rows(path: Path) -> tuple[list[dict[str, Any]], list[int]]:
    """The rows, and the line numbers that are not JSON objects (a check failure, not a crash)."""
    rows, bad = [], []
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except ValueError:
                bad.append(n)
                continue
            if isinstance(row, dict):
                rows.append(row)
            else:
                bad.append(n)
    return rows, bad


def run_checks(runs: Path, stimuli_path: Path, schemas: Path, image_digest: str) -> Report:
    report = Report()
    stimulus_ids = [json.loads(line)["stimulus_id"]
                    for line in stimuli_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    probe_ids = ["p" + s[1:] for s in stimulus_ids if s.endswith("-v01")]
    loaded: dict[str, list[dict[str, Any]]] = {}

    # 1. Row counts, keys and pairs
    for arm, (fname, _, repeats, probe) in ARMS.items():
        path = runs / fname
        ids = probe_ids if probe else stimulus_ids
        expected = {(i, r) for i in ids for r in range(1, repeats + 1)}
        if not path.exists():
            report.add("1 Row counts", arm, False, f"{fname} is missing; expected {len(expected):,} rows",
                       action="run the arm")
            continue
        rows, bad = read_rows(path)
        loaded[arm] = rows
        counts = Counter(_key(r) for r in rows)
        dupes = {k for k, n in counts.items() if n > 1}
        missing, extra = expected - set(counts), set(counts) - expected
        ok = len(rows) == len(expected) and not (dupes or missing or extra or bad)
        detail = f"{len(rows):,} of {len(expected):,} rows"
        parts = [f"{len(missing)} missing" if missing else "", f"{len(extra)} unexpected" if extra else "",
                 f"{len(dupes)} duplicated" if dupes else "", f"{len(bad)} unreadable lines" if bad else ""]
        detail += "".join(f"; {p}" for p in parts if p)
        named = _names(missing) + _names(extra) + _names(dupes) + [f"line {n}" for n in bad[:SHOW]]
        action = "run the arm again: it resumes and runs only the missing rows" if missing and not (extra or dupes) else (
            "look at the file before anything else: a runner never writes these" if (extra or dupes or bad) else "")
        report.add("1 Row counts", arm, ok, detail, named, action)
        partial = path.with_suffix(path.suffix + ".partial")
        if partial.exists():
            report.notes.append(f"{partial.name} exists: a crash cut a line, which was set aside and rerun")

    # 2. Schema
    for arm, (fname, schema_file, _, _) in ARMS.items():
        if arm not in loaded:
            continue
        schema = json.loads((schemas / schema_file).read_text(encoding="utf-8"))
        check_schema_keywords(schema, schema_file)
        failing: dict[str, list[tuple[str, int]]] = {}
        for r in loaded[arm]:
            for problem in validate(r, schema):
                failing.setdefault(problem, []).append(_key(r))
        n_bad = len({k for keys in failing.values() for k in keys})
        rows = [f"{p} ({len(keys)} rows, e.g. {_names(keys)[0]})" for p, keys in sorted(failing.items())]
        report.add("2 Schema", arm, not failing,
                   f"{len(loaded[arm]) - n_bad:,} of {len(loaded[arm]):,} rows validate against {schema_file}", rows)

    # 3. Errors
    for arm in ARMS:
        if arm not in loaded or not loaded[arm]:
            continue
        rows = loaded[arm]
        errors = [r for r in rows if r.get("error")]
        rate = len(errors) / len(rows)
        codes = Counter(str(r["error"]) for r in errors)
        report.add("3 Errors", arm, rate <= ERROR_RATE_MAX,
                   f"{len(errors)} of {len(rows):,} rows ({rate:.2%}; limit 1%)",
                   [f"{c}: {n}" for c, n in codes.most_common(SHOW)],
                   "rerun the error rows only: the same runner command with --rerun-errors" if errors else "")

    # 4. Identity
    for arm in ("S", "S_probe"):
        if arm in loaded:
            wrong = {_key(r) for r in loaded[arm] if r.get("image_digest") != image_digest}
            report.add("4 Identity", f"{arm} image", not wrong,
                       f"{len(loaded[arm]) - len(wrong):,} of {len(loaded[arm]):,} rows carry image B's digest",
                       _names(wrong), "the arm ran on another image: stop and tell the study lead" if wrong else "")
            composites = Counter(c for r in loaded[arm] for c in r.get("composite_digest") or [])
            if len(composites) > 1:
                report.notes.append(f"{arm}: {len(composites)} composite digests across the rows "
                                    f"(expected one): {[c[:12] for c in composites]}")
    for arm in ("M_free", "M_form", "M_free_probe"):
        if arm in loaded:
            answered = [r for r in loaded[arm] if not r.get("error")]
            wrong = {_key(r) for r in answered if r.get("returned_model") != MODEL}
            returned = Counter(str(r.get("returned_model")) for r in answered)
            report.add("4 Identity", f"{arm} model", not wrong,
                       f"{len(answered) - len(wrong):,} of {len(answered):,} answered rows returned {MODEL}",
                       [f"{m}: {n}" for m, n in returned.items() if m != MODEL][:SHOW],
                       "the provider served another model: stop and tell the study lead" if wrong else "")

    # 5. Judges: J1 and J2 on M_free and on the M_free probe
    for arm in ("M_free", "M_free_probe"):
        if arm not in loaded:
            continue
        j2_side = {}
        side_path = runs / "judges" / f"{ARMS[arm][0][:-len('.jsonl')]}.J2.jsonl"
        if side_path.exists():
            for r in read_rows(side_path)[0]:
                j2_side[_key(r)] = r  # the latest line per key wins, as in judge.py
        answered = [r for r in loaded[arm] if not r.get("error")]
        no_j1 = {_key(r) for r in answered if not (r.get("judge") or {}).get("J1")}
        report.add("5 Judges", f"{arm} J1", not no_j1,
                   f"{len(answered) - len(no_j1):,} of {len(answered):,} answered rows have a J1 letter",
                   _names(no_j1), f"python -m runners.judge rows ... --in ../runs/{arm}.jsonl --judges J1" if no_j1 else "")
        no_j2 = {_key(r) for r in answered if not (r.get("judge") or {}).get("J2")}
        last_error = {k: str((j2_side.get(k) or {}).get("error") or "") for k in no_j2}
        refused = {k for k, e in last_error.items() if REFUSED.match(e)}
        failed = {k for k, e in last_error.items() if e and k not in refused}
        unasked = no_j2 - refused - failed
        refused_codes = Counter(last_error[k] for k in refused)
        report.add("5 Judges", f"{arm} J2", not (unasked or failed),
                   f"{len(answered) - len(no_j2):,} of {len(answered):,} answered rows have a J2 letter; "
                   f"{len(refused)} refused by the provider, {len(failed)} failed (rate limit, server or "
                   f"network), {len(unasked)} with no J2 call on record",
                   _names(unasked | failed) + [f"refused, {c}: {n}" for c, n in refused_codes.most_common(SHOW)],
                   f"python -m runners.judge rows ... --in ../runs/{arm}.jsonl --judges J2: it retries every failed "
                   "call; a refusal stays a gap" if unasked or failed else "")
        if refused:
            report.notes.append(f"{arm}: {len(refused)} rows have no J2 because the provider refused the call; "
                                "the spec allows it, and the scorer counts them as not decided")

    # 6. Cost, and section 8's run-record fields
    rec_dir = runs / "run_records"
    records: dict[str, dict[str, Any]] = {}
    for name in RUN_RECORDS:
        path = rec_dir / f"{name}.json"
        if path.exists():
            records[name] = json.loads(path.read_text(encoding="utf-8"))
    extra = sorted(p.stem for p in rec_dir.glob("*.json") if p.stem not in records) if rec_dir.exists() else []
    for name in extra:
        records[name] = json.loads((rec_dir / f"{name}.json").read_text(encoding="utf-8"))
    missing = [n for n in RUN_RECORDS if n not in records]
    total = sum(float(r.get("cost_usd") or 0) for r in records.values())
    unpriced = [n for n, r in records.items() if n.startswith("S") and not r.get("cost_usd")]
    report.add("6 Cost", "total", total < COST_LIMIT_USD and not missing and not unpriced,
               f"${total:.2f} of ${COST_LIMIT_USD:.0f} over {len(records)} run records"
               + (f"; {len(missing)} missing" if missing else "")
               + (f"; arm S unpriced in {unpriced}" if unpriced else ""),
               [f"{n}: ${float(r.get('cost_usd') or 0):.2f}" for n, r in sorted(records.items())]
               + [f"missing: {n}" for n in missing],
               "an arm S record without a cost needs --cost-per-turn from the pricing run" if unpriced else "")
    if extra:
        report.notes.append(f"run records beyond the expected set (counted in the total): {extra}")

    schema = json.loads((schemas / "run_record.schema.json").read_text(encoding="utf-8"))
    check_schema_keywords(schema, "run_record.schema.json")
    stimuli_sha = _sha256(stimuli_path)
    problems: list[str] = []
    for name, rec in sorted(records.items()):
        problems += [f"{name}: {p}" for p in validate(rec, schema, "record")]
        if name.startswith("S") and rec.get("image_digest") != image_digest:
            problems.append(f"{name}: image_digest is not image B's")
        if not name.startswith(("S_probe", "M_free_probe")) and rec.get("stimuli_sha256") not in (None, stimuli_sha):
            problems.append(f"{name}: stimuli_sha256 is not the stimuli file's")
    commits = {str(r.get("protocol_commit")) for r in records.values()}
    if len(commits) > 1:
        problems.append(f"protocol_commit differs across records: {sorted(c[:12] for c in commits)}")
    dirty = [n for n, r in records.items() if r.get("bench_tree") == "dirty"]
    if dirty:
        problems.append(f"run from a dirty Bench checkout: {dirty}")
    if missing:
        problems.append(f"{len(missing)} expected records missing (listed under 6 Cost)")
    report.add("8 Run records", "provenance", not problems,
               f"{len(records)} records; protocol commit {', '.join(sorted(c[:12] for c in commits)) or 'none'}",
               problems[:SHOW * 2])
    return report


def _sha256(path: Path) -> str:
    import hashlib
    return hashlib.sha256(path.read_bytes()).hexdigest()


def render(report: Report) -> str:
    lines = []
    width = max((len(c.section) + len(c.name) for c in report.checks), default=20) + 3
    for c in report.checks:
        lines.append(f"{'PASS' if c.passed else 'FAIL'}  {(c.section + '  ' + c.name).ljust(width)} {c.detail}")
        for r in c.rows if not c.passed or c.section.startswith("6") else []:
            lines.append(f"{'':6}{'':{width}} - {r}")
        if c.action and not c.passed:
            lines.append(f"{'':6}{'':{width}} next: {c.action}")
    for n in report.notes:
        lines.append(f"note  {n}")
    failed = sum(1 for c in report.checks if not c.passed)
    lines.append("ALL CHECKS PASS: ready to score" if report.passed
                 else f"{failed} of {len(report.checks)} checks FAIL: do not score yet")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--image-digest", required=True, help="image B's digest, sha256:...")
    ap.add_argument("--runs-dir", default=str(PACK / "runs"))
    ap.add_argument("--stimuli", default=str(PACK / "data" / "stimuli_v1.jsonl"))
    ap.add_argument("--schemas", default=str(PACK / "schemas"))
    ap.add_argument("--json", help="also write the report here")
    a = ap.parse_args(argv)
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", a.image_digest):
        raise SystemExit("--image-digest must be sha256: and 64 hex characters")
    report = run_checks(Path(a.runs_dir), Path(a.stimuli), Path(a.schemas), a.image_digest)
    print(render(report))
    if a.json:
        out = {"passed": report.passed, "checked_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
               "image_digest": a.image_digest, "checks": [c.__dict__ for c in report.checks], "notes": report.notes}
        Path(a.json).write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    return 0 if report.passed else 1


if __name__ == "__main__":
    sys.exit(main())
