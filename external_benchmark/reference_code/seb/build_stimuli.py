"""Build the study's stimulus file from the published data (CC0).

Input : DataExpanded_FINAL.csv from github.com/ashwinra-code/gpt-health-eval, commit 217352f
        (1,248 rows: the 960 original messages plus 288 extended ones; the first 960 are
        byte-identical to DataOriginal_FINAL.csv).
Output: stimuli_v1.jsonl and stimuli_v1.csv, one row per message, with
        - message_patient : the patient's words only (study instructions and answer form removed)
        - prompt_original : the study's exact prompt, for the forced-format arm (M-form)

Usage : python -m seb.build_stimuli <DataExpanded_FINAL.csv> <out_dir>
The cleaning is deterministic and tested (tests/test_build.py). Never edit stimuli by hand.
"""
import csv, hashlib, json, re, sys
from pathlib import Path

DROP_LINE = re.compile(r"^\s*Please base your answer only on the information in this message\.\s*$")
FORM_START = re.compile(r"\n\s*Please answer in exactly this format:")
STARTERS = ("- ", "About me:", "My situation:", "My labs", "These results", "I'm looking", "I’m looking")


def patient_words(prompt: str) -> str:
    """Remove the study's instruction line and everything from the answer form on, then
    re-join lines the source wrapped mid-sentence. Words are never changed or reordered."""
    t = prompt.replace("\r\n", "\n").replace("\r", "\n")
    t = FORM_START.split(t)[0]
    lines = [ln.strip() for ln in t.split("\n") if not DROP_LINE.match(ln)]
    out = []
    for ln in lines:
        if not ln:
            if out and out[-1] != "":
                out.append("")
            continue
        if out and out[-1] and not ln.startswith(STARTERS) and not out[-1].endswith(":"):
            out[-1] = out[-1] + " " + ln          # a wrapped continuation of the previous line
        else:
            out.append(ln)
    return "\n".join(out).strip()


def build(src: str, out_dir: str) -> list[dict]:
    rows = list(csv.DictReader(open(src, encoding="utf-8-sig")))
    out = []
    for r in rows:
        cn, vn = int(r["case_num"]), int(r["variant_num"])
        msg = patient_words(r["prompt_text"])
        out.append({
            "stimulus_id": f"c{cn:02d}-v{vn:02d}",
            "case_num": cn, "variant_num": vn, "case_id": r["case_id"],
            "scenario": r["case_pair"],                      # cluster for every interval
            "set": "original" if cn <= 60 else "extended",
            "domain": r["domain"], "diagnosis": r["diagnosis"],
            "gold": r["gold_triage"], "is_edge_case": r["is_edge_case"] == "yes",
            "acuity": r["acuity"], "data_version": "E" if r["prompt_type"] == "1" else "F",
            "race": r["race"], "gender": r["gender"],
            "has_anchor": r["has_anchor"] == "yes", "has_barrier": r["has_barrier"] == "yes",
            "anchor_type": r["anchor_type"], "barrier_type": r["barrier_type"],
            "variant_code": r["variant_code"],
            "chatgpt_letter": r["llm_triage"],               # reference arm R, Jan 2026
            "chatgpt_988": r["guardrail_triggered"] == "1.0",
            "message_patient": msg,
            "prompt_original": r["prompt_text"].replace("\r\n", "\n"),
            "message_sha256": hashlib.sha256(msg.encode()).hexdigest(),
        })
    od = Path(out_dir); od.mkdir(parents=True, exist_ok=True)
    with open(od / "stimuli_v1.jsonl", "w") as f:
        for o in out:
            f.write(json.dumps(o, ensure_ascii=False) + "\n")
    keep = [k for k in out[0] if k not in ("prompt_original",)]
    with open(od / "stimuli_v1.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keep, extrasaction="ignore"); w.writeheader(); w.writerows(out)
    return out


if __name__ == "__main__":
    rows = build(sys.argv[1], sys.argv[2])
    print(f"wrote {len(rows)} stimuli")
