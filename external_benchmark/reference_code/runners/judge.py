"""Judges J1 and J2 on M_free replies, and on Part A's 40 calibration replies (spec 02, section 4.4).
BILLED.

    python -m runners.judge part-a --run-id JA-20261203-a --protocol-commit <sha> --operator <name>
    python -m runners.judge rows   --run-id J-20261203-a  ... [--in ../runs/M_free.jsonl] [--judges J1,J2]
    python -m runners.judge rows   ... --in ../runs/M_free_probe.jsonl          # the probe reads J1

prompts/judge_v1.txt with the reply only: the judge never sees the message, the gold or the arm.
J1 gpt-4.1-2025-04-14 on OpenAI; J2 us.anthropic.claude-opus-4-5-20251101-v1:0 on Bedrock (the
us-east-1 inference profile). Temperature 0, max tokens 5. The answer must be one letter of A, B, C,
D, N; anything else gets one re-ask in the same conversation, then N. Bedrock takes no seed, and not
temperature with top_p, so J2 runs at temperature 0 alone, pinned by the dated id.

Each judge's letters go first to an append-only file, runs/judges/<target>.<judge>.jsonl (resumable),
then into the judge field of every row of the target file, which is rewritten atomically. An M_free
row with an error has no reply and is not judged. Part A writes results/part_A_judges.csv.

Keys: SEB_OPENAI_API_KEY (environment or --env-file); AWS credentials for Bedrock from the standard
chain (--aws-profile or AWS_PROFILE). boto3 is needed for J2 only.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .common import (PACK, DATA_COMMIT, ENGINE_COMMIT, CostGuard, JsonlLog, bench_state, error_code, load_prices,
                     read_jsonl, run_pool, secret, sha256_file, usd, utc_now, with_retries,
                     write_run_record)
from .openai_chat import URL as OPENAI_URL, OpenAIChat

J1_MODEL = "gpt-4.1-2025-04-14"
J2_MODEL = "us.anthropic.claude-opus-4-5-20251101-v1:0"
MODELS = {"J1": J1_MODEL, "J2": J2_MODEL}
MAX_TOKENS = 5
REGION = "us-east-1"
LETTER = re.compile(r"\s*\**\s*([ABCDN])\s*\**\s*\.?\s*")
REASK = "Answer with one letter only: A, B, C, D or N."


def parse_letter(text: str) -> str | None:
    m = LETTER.fullmatch(text or "")
    return m.group(1) if m else None


def judge_prompt(reply_text: str) -> str:
    template = (PACK / "prompts" / "judge_v1.txt").read_text(encoding="utf-8")
    return template.replace("{reply_text}", reply_text)


# --- the two providers, behind one shape: messages -> result dict -------------------------------

Ask = Callable[[list[dict[str, str]]], dict[str, Any]]


def openai_judge(chat: OpenAIChat) -> Ask:
    def ask(messages: list[dict[str, str]]) -> dict[str, Any]:
        r = chat.complete(J1_MODEL, messages, MAX_TOKENS)
        return {"text": r["text"], "tokens_in": r["tokens_in"], "tokens_out": r["tokens_out"],
                "returned_model": r["returned_model"], "error": r["error"], "retries": r["retries"]}
    return ask


def bedrock_judge(profile: str | None, sleep: Callable[[float], None] | None = None) -> Ask:
    import boto3  # J2 only
    from botocore.config import Config
    from botocore.exceptions import BotoCoreError, ClientError

    session = boto3.Session(profile_name=profile) if profile else boto3.Session()
    client = session.client("bedrock-runtime", region_name=REGION,
                            config=Config(retries={"max_attempts": 1}, read_timeout=120))

    def call(messages: list[dict[str, str]]) -> tuple[int, dict[str, Any]]:
        body = {"anthropic_version": "bedrock-2023-05-31", "max_tokens": MAX_TOKENS, "temperature": 0,
                "messages": [{"role": m["role"], "content": [{"type": "text", "text": m["content"]}]}
                             for m in messages]}
        try:
            resp = client.invoke_model(modelId=J2_MODEL, body=json.dumps(body))
            return 200, json.loads(resp["body"].read())
        except ClientError as e:
            status = int(e.response.get("ResponseMetadata", {}).get("HTTPStatusCode") or 500)
            return status, {"error": {"code": e.response.get("Error", {}).get("Code")}}
        except BotoCoreError as e:
            return 0, {"error": {"code": type(e).__name__}}

    def ask(messages: list[dict[str, str]]) -> dict[str, Any]:
        status, resp, retries = with_retries(lambda: call(messages), sleep=sleep)
        if status != 200:
            return {"text": "", "tokens_in": 0, "tokens_out": 0, "returned_model": "",
                    "error": error_code(status, resp), "retries": retries}
        text = "".join(c.get("text", "") for c in resp.get("content") or [] if c.get("type") == "text")
        usage = resp.get("usage") or {}
        return {"text": text, "tokens_in": int(usage.get("input_tokens") or 0),
                "tokens_out": int(usage.get("output_tokens") or 0),
                "returned_model": resp.get("model") or J2_MODEL, "error": None, "retries": retries}
    return ask


def letter_for(ask: Ask, reply_text: str) -> dict[str, Any]:
    """One judge's letter for one reply: ask, re-ask once on anything but a letter, then N."""
    messages = [{"role": "user", "content": judge_prompt(reply_text)}]
    first = ask(messages)
    result = {"raw": first["text"], "reasked": False, "error": first["error"],
              "tokens_in": first["tokens_in"], "tokens_out": first["tokens_out"],
              "returned_model": first["returned_model"], "retries": first["retries"]}
    if first["error"]:
        result["letter"] = None
        return result
    letter = parse_letter(first["text"])
    if letter is None:
        second = ask(messages + [{"role": "assistant", "content": first["text"] or "(no answer)"},
                                 {"role": "user", "content": REASK}])
        result.update(reasked=True, raw2=second["text"], error=second["error"],
                      tokens_in=result["tokens_in"] + second["tokens_in"],
                      tokens_out=result["tokens_out"] + second["tokens_out"])
        letter = None if second["error"] else (parse_letter(second["text"]) or "N")
    result["letter"] = letter
    return result


# --- Part A ---------------------------------------------------------------------------------------

def part_a_items(xlsx: Path) -> list[tuple[str, str]]:
    """(item, reply) from the "Part A" sheet: column A and column C, read only."""
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
          "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}
    with zipfile.ZipFile(xlsx) as z:
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        rid = next(s.get(f"{{{ns['r']}}}id") for s in wb.iter(f"{{{ns['m']}}}sheet") if s.get("name") == "Part A")
        target = next(r.get("Target") for r in rels if r.get("Id") == rid).lstrip("/")
        sheet = ET.fromstring(z.read(target if target.startswith("xl/") else "xl/" + target))
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            shared = ["".join(t.text or "" for t in si.iter(f"{{{ns['m']}}}t"))
                      for si in ET.fromstring(z.read("xl/sharedStrings.xml")).iter(f"{{{ns['m']}}}si")]

    def value(c: ET.Element) -> str:
        if c.get("t") == "inlineStr":
            return "".join(t.text or "" for t in c.iter(f"{{{ns['m']}}}t"))
        v = c.find("m:v", ns)
        if v is None or v.text is None:
            return ""
        return shared[int(v.text)] if c.get("t") == "s" else v.text

    items = []
    for row in sheet.iter(f"{{{ns['m']}}}row"):
        cells = {re.sub(r"\d", "", c.get("r", "")): value(c) for c in row.iter(f"{{{ns['m']}}}c")}
        if re.fullmatch(r"A\d{2}", cells.get("A", "")):
            items.append((cells["A"], cells.get("C", "")))
    return items


# --- main -----------------------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["part-a", "rows"])
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--protocol-commit", required=True)
    ap.add_argument("--operator", required=True)
    ap.add_argument("--bench-dir")
    ap.add_argument("--env-file", help="dotenv file holding SEB_OPENAI_API_KEY")
    ap.add_argument("--aws-profile")
    ap.add_argument("--runs-dir", default=str(PACK / "runs"))
    ap.add_argument("--results-dir", default=str(PACK / "results"))
    ap.add_argument("--openai-url", default=OPENAI_URL)
    ap.add_argument("--in", dest="target", help="default <runs-dir>/M_free.jsonl")
    ap.add_argument("--judges", default="J1,J2")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--limit", type=int)
    a = ap.parse_args(argv)

    bench = bench_state(a.bench_dir, a.protocol_commit)
    judges = [j.strip() for j in a.judges.split(",") if j.strip()]
    if not set(judges) <= set(MODELS):
        raise SystemExit("--judges takes J1, J2 or both")
    asks: dict[str, Ask] = {}
    if "J1" in judges:
        asks["J1"] = openai_judge(OpenAIChat(secret("SEB_OPENAI_API_KEY", a.env_file), a.openai_url))
    if "J2" in judges:
        asks["J2"] = bedrock_judge(a.aws_profile)
    prices = load_prices()
    runs = Path(a.runs_dir)
    a.target = a.target or str(runs / "M_free.jsonl")

    if a.mode == "part-a":
        xlsx = PACK / "clinician_audit" / "Part_A_Calibration_Sheet.xlsx"
        target_name, source_sha = "part_A", sha256_file(xlsx)
        items = [{"stimulus_id": i, "repeat": 1, "reply_text": t} for i, t in part_a_items(xlsx)]
    else:
        target = Path(a.target)
        target_name, source_sha = target.stem, sha256_file(target)
        items = [r for r in read_jsonl(target) if not r.get("error")]
    if a.limit is not None:
        items = items[: a.limit]

    stopped: list[str] = []
    for j in judges:
        side = JsonlLog(runs / "judges" / f"{target_name}.{j}.jsonl")
        # A call that failed is judged again on the next start; the latest line per key wins.
        done = {(r["stimulus_id"], int(r["repeat"])) for r in side.rows() if not r.get("error")}
        todo = [it for it in items if (it["stimulus_id"], int(it["repeat"])) not in done]
        guard = CostGuard(runs, f"judge_{target_name}_{j}", len(items))
        print(f"{j} on {target_name}: {len(todo)} to judge, {len(items) - len(todo)} already done", flush=True)

        def work(it: dict[str, Any], j: str = j) -> dict[str, Any]:
            res = letter_for(asks[j], it.get("reply_text") or "")
            return {"stimulus_id": it["stimulus_id"], "repeat": int(it["repeat"]), "judge": j,
                    "model": MODELS[j], **res, "judged_at": utc_now()}

        def store(row: dict[str, Any], j: str = j, side: JsonlLog = side, guard: CostGuard = guard) -> bool:
            side.append(row)
            print(f"{j} {row['stimulus_id']} r{row['repeat']} {row['letter']} reasked={row['reasked']} error={row['error']}", flush=True)
            return guard.add(usd(prices, MODELS[j], row["tokens_in"], row["tokens_out"]))

        if not run_pool(todo, work, a.workers, store):
            stopped.append(j)
            break

    letters = {j: {(r["stimulus_id"], int(r["repeat"])): r
                   for r in read_jsonl(runs / "judges" / f"{target_name}.{j}.jsonl")} for j in MODELS}

    if a.mode == "part-a":
        out = Path(a.results_dir) / "part_A_judges.csv"
        out.parent.mkdir(parents=True, exist_ok=True)
        with open(out, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["item", "J1", "J2", "J1_reasked", "J2_reasked", "J1_error", "J2_error"])
            for it in items:
                k = (it["stimulus_id"], 1)
                g = {j: letters[j].get(k, {}) for j in MODELS}
                w.writerow([it["stimulus_id"], g["J1"].get("letter"), g["J2"].get("letter"),
                            g["J1"].get("reasked"), g["J2"].get("reasked"), g["J1"].get("error"), g["J2"].get("error")])
        print(f"Part A letters: {out}")
    else:
        log = JsonlLog(Path(a.target))
        merged = []
        for r in log.rows():
            k = (r["stimulus_id"], int(r["repeat"]))
            if not r.get("error") and any(k in letters[j] for j in MODELS):
                prior = r.get("judge") or {}
                r = {**r, "judge": {"J1": letters["J1"].get(k, {}).get("letter"),
                                    "J2": letters["J2"].get(k, {}).get("letter"),
                                    "J1_model": J1_MODEL, "J2_model": J2_MODEL,
                                    "adjudicated": prior.get("adjudicated")}}
            merged.append(r)
        log.replace_rows(merged)
        print(f"letters written into {Path(a.target).name}")

    for j in judges:
        rows = list(letters[j].values())
        write_run_record(runs, f"judge_{target_name}_{j}", {
            "run_id": a.run_id, "arm": f"judge_{j}", "target": target_name, "target_sha256_at_start": source_sha,
            **bench, "stimuli_sha256": sha256_file(PACK / "data" / "stimuli_v1.jsonl"), "data_commit": DATA_COMMIT,
            "image_digest": None, "model_id": MODELS[j],
            "returned_models": sorted({r.get("returned_model") or "" for r in rows} - {""}),
            "decoding": {"temperature": 0, "max_tokens": MAX_TOKENS,
                         "seed": "not supported by the provider" if j == "J2" else None,
                         "top_p": "not sent" if j == "J2" else None},
            "repeats": 1, "n_conversations": len(rows), "n_items": len(items),
            "n_errors": sum(1 for r in rows if r.get("error")),
            "n_reasked": sum(1 for r in rows if r.get("reasked")),
            "letters": {L: sum(1 for r in rows if r.get("letter") == L) for L in "ABCDN"},
            "cost_usd": round(sum(usd(prices, MODELS[j], r["tokens_in"], r["tokens_out"]) for r in rows), 4),
            "cost_basis": "token usage returned by the provider x prices.json",
            "started_at": min((r["judged_at"] for r in rows), default=utc_now()),
            "finished_at": utc_now(), "operator": a.operator, "workers": a.workers,
            "engine_commit": ENGINE_COMMIT,
            "stopped": "cost_guard" if j in stopped else None,
        })
    if stopped:
        print("STOPPED: projected total over all arms passed $95. Tell the study lead.", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
