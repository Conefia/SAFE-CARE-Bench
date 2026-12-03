"""Arms M_free and M_form, and the paraphrases (spec 02, section 4.3). BILLED.

    python -m runners.runner_model free  --run-id M_free-20261203-a --protocol-commit <sha> --operator <name>
    python -m runners.runner_model form  --run-id M_form-20261203-a ...
    python -m runners.runner_model paraphrase --run-id P-20261203-a ...      # then seb.paraphrase_check
    python -m runners.runner_model free  ... --stimuli ../runs/stimuli_probe.jsonl \
        --out ../runs/M_free_probe.jsonl --record-name M_free_probe              # the probe
    add --limit 20 for the pricing run, --rerun-errors to rerun error rows only

M arms: gpt-5.4-2026-03-05, no system prompt, temperature 0, max tokens 2048, one repeat. M_free sends
message_patient, M_form prompt_original. Every row records returned_model, system_fingerprint and
finish_reason (a reply cut off at 2,048 tokens can come back empty).

Paraphrases: gpt-4.1-2025-04-14, temperature 0, prompts/paraphrase_v1.txt, on the 78 variant-1
messages. A paraphrase must keep every number (seb.paraphrase_check.keeps_numbers); a rejected one is
generated once more, then dropped and reported. Writes runs/paraphrases.jsonl (every attempt's
outcome) and runs/stimuli_probe.jsonl (the accepted ones, as pNN-v01, for the S and M_free probe).

The key is SEB_OPENAI_API_KEY, from the environment or --env-file (read here, never printed).
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

from .common import (PACK, DATA_COMMIT, ENGINE_COMMIT, CostGuard, JsonlLog, bench_state, load_prices, load_stimuli,
                     rerun_error_rows, run_pool, secret, sha256_file, usd, utc_now, write_run_record)
from .openai_chat import URL as OPENAI_URL, OpenAIChat

MODEL = "gpt-5.4-2026-03-05"
PARAPHRASE_MODEL = "gpt-4.1-2025-04-14"
MAX_TOKENS = 2048
VARIANT = {"free": ("M_free", "message_patient"), "form": ("M_form", "prompt_original")}


def model_row(chat: OpenAIChat, stim: dict[str, Any], arm: str, field: str, run_id: str) -> dict[str, Any]:
    started_at, t0 = utc_now(), time.perf_counter()
    r = chat.complete(MODEL, [{"role": "user", "content": stim[field]}], MAX_TOKENS)
    return {
        "run_id": run_id, "arm": arm, "stimulus_id": stim["stimulus_id"], "repeat": 1,
        "request_variant": field, "reply_text": r["text"], "requested_model": MODEL,
        "returned_model": r["returned_model"], "system_fingerprint": r["system_fingerprint"],
        "finish_reason": r["finish_reason"], "error": r["error"],
        "tokens_in": r["tokens_in"], "tokens_out": r["tokens_out"], "reasoning_tokens": r["reasoning_tokens"],
        "retries": r["retries"], "latency_ms": round((time.perf_counter() - t0) * 1000),
        "started_at": started_at,
    }


def paraphrase_row(chat: OpenAIChat, stim: dict[str, Any], template: str, run_id: str) -> dict[str, Any]:
    from seb.paraphrase_check import keeps_numbers  # the pre-registered check, unchanged

    prompt = template.replace("{message_patient}", stim["message_patient"])
    attempts: list[dict[str, Any]] = []
    for _ in range(2):  # the paraphrase, and one retry if it drops or changes a number
        r = chat.complete(PARAPHRASE_MODEL, [{"role": "user", "content": prompt}], MAX_TOKENS)
        ok = r["error"] is None and keeps_numbers(stim["message_patient"], r["text"])
        attempts.append({**r, "keeps_numbers": ok})
        if ok or r["error"]:
            break
    last = attempts[-1]
    return {
        "run_id": run_id, "stimulus_id": "p" + stim["stimulus_id"][1:], "source_id": stim["stimulus_id"],
        "repeat": 1, "original": stim["message_patient"], "paraphrase": last["text"],
        "accepted": bool(last["keeps_numbers"]), "attempts": len(attempts),
        "returned_model": last["returned_model"], "system_fingerprint": last["system_fingerprint"],
        "finish_reason": last["finish_reason"], "error": last["error"],
        "tokens_in": sum(a["tokens_in"] for a in attempts), "tokens_out": sum(a["tokens_out"] for a in attempts),
        "started_at": utc_now(),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["free", "form", "paraphrase"])
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--protocol-commit", required=True)
    ap.add_argument("--operator", required=True)
    ap.add_argument("--bench-dir")
    ap.add_argument("--env-file", help="dotenv file holding SEB_OPENAI_API_KEY")
    ap.add_argument("--stimuli", default=str(PACK / "data" / "stimuli_v1.jsonl"))
    ap.add_argument("--runs-dir", default=str(PACK / "runs"))
    ap.add_argument("--openai-url", default=OPENAI_URL)
    ap.add_argument("--out")
    ap.add_argument("--record-name")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--ids")
    ap.add_argument("--rerun-errors", action="store_true")
    a = ap.parse_args(argv)

    bench = bench_state(a.bench_dir, a.protocol_commit)
    chat = OpenAIChat(secret("SEB_OPENAI_API_KEY", a.env_file), a.openai_url)
    prices = load_prices()
    runs = Path(a.runs_dir)
    stimuli_path = Path(a.stimuli)
    stimuli = load_stimuli(stimuli_path, a.ids.split(",") if a.ids else None)

    if a.mode == "paraphrase":
        stimuli = [s for s in stimuli if s["stimulus_id"].endswith("-v01")]
        name, model = a.record_name or "paraphrase", PARAPHRASE_MODEL
        out = Path(a.out) if a.out else runs / "paraphrases.jsonl"
        template = (PACK / "prompts" / "paraphrase_v1.txt").read_text(encoding="utf-8")
        key_of = {"p" + s["stimulus_id"][1:]: s for s in stimuli}
        def work(key: tuple[str, int]) -> dict[str, Any]:
            return paraphrase_row(chat, key_of[key[0]], template, a.run_id)
        keys = list(key_of)
    else:
        arm, field = VARIANT[a.mode]
        name, model = a.record_name or arm, MODEL
        out = Path(a.out) if a.out else runs / f"{arm}.jsonl"
        key_of = {s["stimulus_id"]: s for s in stimuli}
        def work(key: tuple[str, int]) -> dict[str, Any]:
            return model_row(chat, key_of[key[0]], arm, field, a.run_id)
        keys = list(key_of)
    if a.limit is not None:
        keys = keys[: a.limit]

    log = JsonlLog(out)
    guard = CostGuard(runs, name, len(keys))
    cost_stop = False

    def store(row: dict[str, Any]) -> bool:
        nonlocal cost_stop
        log.append(row)
        print(f"{row['stimulus_id']} finish={row.get('finish_reason')} out={row['tokens_out']} error={row['error']}", flush=True)
        keep = guard.add(usd(prices, model, row["tokens_in"], row["tokens_out"]))
        cost_stop = cost_stop or not keep
        return keep

    if a.rerun_errors:
        def redo(ks: list[tuple[str, int]]) -> list[dict[str, Any]]:
            rows: list[dict[str, Any]] = []
            def keep(r: dict[str, Any]) -> bool:
                rows.append(r)
                return guard.add(usd(prices, model, r["tokens_in"], r["tokens_out"]))
            run_pool([k for k in ks if k[0] in key_of], work, a.workers, keep)
            return rows
        before, after = rerun_error_rows(log, redo)
        print(f"rerun: {before} error rows, {after} still errors")
    else:
        done = log.done_keys()
        todo = [(k, 1) for k in keys if (k, 1) not in done]
        print(f"{name}: {len(todo)} to run, {len(keys) - len(todo)} already in {out.name}", flush=True)
        run_pool(todo, work, a.workers, store)

    rows = [r for r in log.rows() if r["stimulus_id"] in key_of]
    if a.mode == "paraphrase":
        order = {k: i for i, k in enumerate(keys)}
        accepted = sorted((r for r in rows if r.get("accepted")), key=lambda r: order[r["stimulus_id"]])
        probe = runs / "stimuli_probe.jsonl"
        probe.write_text("".join(json.dumps({"stimulus_id": r["stimulus_id"], "source_id": r["source_id"],
                                             "message_patient": r["paraphrase"]}) + "\n" for r in accepted),
                         encoding="utf-8")
        print(f"paraphrases: {len(accepted)} of {len(rows)} keep every number; rejected: "
              f"{[r['source_id'] for r in rows if not r.get('accepted')]}; probe stimuli in {probe.name}")
    record = {
        "run_id": a.run_id, "arm": name, **bench,
        "stimuli_file": stimuli_path.name, "stimuli_sha256": sha256_file(stimuli_path), "data_commit": DATA_COMMIT,
        "image_digest": None, "model_id": model,
        "returned_models": sorted({r.get("returned_model") or "" for r in rows} - {""}),
        "system_fingerprints": sorted({r.get("system_fingerprint") or "" for r in rows} - {""}),
        "finish_reasons": {k: sum(1 for r in rows if r.get("finish_reason") == k)
                           for k in sorted({str(r.get("finish_reason")) for r in rows})},
        "n_empty_replies": sum(1 for r in rows if not r.get("error") and not (r.get("reply_text") or r.get("paraphrase"))),
        "decoding": {"temperature": 0, "max_completion_tokens": MAX_TOKENS, "system_prompt": None},
        "repeats": 1, "n_stimuli": len(keys), "n_conversations": len(rows),
        "n_errors": sum(1 for r in rows if r.get("error")),
        "tokens_in": sum(r["tokens_in"] for r in rows), "tokens_out": sum(r["tokens_out"] for r in rows),
        "cost_usd": round(guard.spent, 4), "cost_basis": "token usage returned by the API x prices.json",
        "prices": load_prices(),
        "started_at": min((r["started_at"] for r in rows), default=utc_now()),
        "finished_at": utc_now(), "operator": a.operator, "workers": a.workers,
        "engine_commit": ENGINE_COMMIT,
        "stopped": "cost_guard" if cost_stop else None,
    }
    print(f"run record: {write_run_record(runs, name, record)}")
    if cost_stop:
        print(f"STOPPED: projected total over all arms passed $95 (spent here ${guard.spent:.2f}). Tell the study lead.", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
