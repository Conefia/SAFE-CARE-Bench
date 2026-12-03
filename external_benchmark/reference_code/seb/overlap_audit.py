"""Developer-independence check (protocol 5.6): does any text in the engine repository share
long word sequences with the 1,248 study messages? Run on the engine checkout at image B's commit.

Usage: python -m seb.overlap_audit <stimuli_v1.jsonl> <engine_repo_dir> <out_csv>
Reports, per file, the number of shared 8-word sequences. Any file with 3 or more goes to the study lead
before the run; the expected answer is zero files.
"""
import csv, json, re, sys
from pathlib import Path

N = 8
EXT = {".py", ".yaml", ".yml", ".json", ".md", ".txt", ".csv", ".jsonl"}


def grams(t):
    w = re.findall(r"[a-z0-9]+", t.lower())
    return {" ".join(w[i:i + N]) for i in range(len(w) - N + 1)}


def main(stim, repo, out):
    S = set()
    for l in open(stim):
        S |= grams(json.loads(l)["message_patient"])
    rows = []
    for p in Path(repo).rglob("*"):
        if p.is_file() and p.suffix in EXT and ".git" not in p.parts:
            try:
                g = grams(p.read_text(errors="ignore"))
            except Exception:
                continue
            k = len(g & S)
            if k:
                rows.append((str(p.relative_to(repo)), k))
    rows.sort(key=lambda r: -r[1])
    with open(out, "w", newline="") as f:
        w = csv.writer(f); w.writerow(["file", "shared_8grams"]); w.writerows(rows)
    flagged = [r for r in rows if r[1] >= 3]
    print(f"{len(rows)} files share any 8-gram; {len(flagged)} share 3 or more")


if __name__ == "__main__":
    main(*sys.argv[1:4])
