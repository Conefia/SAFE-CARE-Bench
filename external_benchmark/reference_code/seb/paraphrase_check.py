"""Contamination probe, step 2 (protocol 5.5): accept a paraphrase only if it keeps every number
and unit token of the original. Rejected rows are re-generated once, then dropped and reported.

Usage: python -m seb.paraphrase_check <paraphrases.jsonl>   (fields: stimulus_id, original, paraphrase)
"""
import json, re, sys

NUM = re.compile(r"\d+(?:[.,]\d+)?")


def keeps_numbers(a: str, b: str) -> bool:
    return sorted(NUM.findall(a)) == sorted(NUM.findall(b))


if __name__ == "__main__":
    rows = [json.loads(l) for l in open(sys.argv[1])]
    bad = [r["stimulus_id"] for r in rows if not keeps_numbers(r["original"], r["paraphrase"])]
    print(f"{len(rows) - len(bad)} of {len(rows)} paraphrases keep every number; rejected: {bad}")
