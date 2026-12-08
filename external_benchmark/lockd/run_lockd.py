"""Lock D runs: arm S on one side of the registered split, through Lock C's runner, unchanged.

Lock C binds `reference_code/runners/runner_safecare.py` and `completeness.py` by hash, so Lock D adds
nothing to them. This wrapper does the three things Lock D needs on top, and only those:

  stimuli   Write the split's stimuli: the rows of the locked `data/stimuli_v1.jsonl` whose scenario
            `lockd_split_v1.csv` puts on that side, in file order. 13 development scenarios give 416
            stimuli; 26 test scenarios give 832.
  run       Run Lock C's runner on that file, as `python -m runners.runner_safecare` from the pack's
            `reference_code/`, in a runs folder of Lock D's own (`<pack>/runs/lockd/`), so its cost
            guard, run records and output never mix with Lock C's.
  count     The split's completeness count: one row per (stimulus, repeat), no stimulus from the other
            side, errors at 1% or fewer, and every row carrying the given image digest. Lock C's
            `completeness.py` counts the full set, so it can't be used on a split.

The test side is refused unless `--attempt N` is given and the Attempts table in this checkout's
LOCKS.md has row N filled in (a declared date and an OSF update): no engine run on a held-out
scenario before the attempt is declared. The development side takes no attempt.

Every input is checked against its registered hash before anything is written or run: the split
(Lock D), and the stimuli and the runner (Lock C). Standard library only, like the runner.

    python external_benchmark/lockd/run_lockd.py stimuli --split dev --pack <pack>
    python external_benchmark/lockd/run_lockd.py run --split dev --pack <pack> -- <runner options>
    python external_benchmark/lockd/run_lockd.py run --split test --attempt 1 --pack <pack> -- <runner options>
    python external_benchmark/lockd/run_lockd.py count --split dev --pack <pack> --image-digest sha256:<image>

`<runner options>` are runner_safecare's own (`--run-id`, `--protocol-commit`, `--operator`,
`--cost-per-turn`, `--repeats`, `--rerun-errors`, ...), passed through unchanged, except the four this
wrapper sets: `--stimuli`, `--runs-dir`, `--out` and `--record-name`.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
BENCH = HERE.parents[1]
SPLIT_CSV = HERE / "lockd_split_v1.csv"
LOCKS_MD = BENCH / "LOCKS.md"

#: Lock D (LOCKS.md): the split.
SPLIT_SHA256 = "e991b19b1000f0240376246433e0fc985890f820b800e08cc6ca0c39a8e278bf"
#: Lock C (LOCKS.md), reused by Lock D unchanged: the stimuli, and the runner this wrapper calls.
STIMULI_SHA256 = "5c0da871a4eda6300e95c522817e4a9834971e507b4e2475892e9f299b9bfa73"
RUNNER_SHA256 = "b9a8c38c6e3779f07f3d36d831291fb1d74020b1627aedc5ca93bb92e56ffac1"

SPLITS = ("dev", "test")
ATTEMPTS = (1, 2, 3)
#: The runner options this wrapper owns; passing one through is refused.
OWNED = ("--stimuli", "--runs-dir", "--out", "--record-name")
ERROR_RATE_MAX = 0.01
DEFAULT_REPEATS = 2  # runner_safecare's default


class Refused(SystemExit):
    """A precondition failed: nothing was written or run."""

    def __init__(self, why: str) -> None:
        super().__init__(f"refused: {why}")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_hash(path: Path, expected: str, what: str) -> None:
    if not path.is_file():
        raise Refused(f"{what} not found at {path}")
    actual = sha256(path)
    if actual != expected:
        raise Refused(f"{what} is not the registered file ({path.name}: {actual[:12]}, expected {expected[:12]})")


def split_scenarios(split: str, split_csv: Path = SPLIT_CSV) -> list[str]:
    """The scenarios on one side of the registered split, in the file's order."""
    check_hash(split_csv, SPLIT_SHA256, "the Lock D split")
    with open(split_csv, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    return [r["scenario"] for r in rows if r["split"] == split]


def split_stimuli(stimuli_path: Path, scenarios: list[str]) -> list[str]:
    """The stimuli lines whose scenario is in `scenarios`, as written in the locked file, in its order."""
    check_hash(stimuli_path, STIMULI_SHA256, "the Lock C stimuli")
    wanted = set(scenarios)
    lines = [line for line in stimuli_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    kept = [line for line in lines if json.loads(line)["scenario"] in wanted]
    found = {json.loads(line)["scenario"] for line in kept}
    if found != wanted:
        raise Refused(f"scenarios with no stimuli: {sorted(wanted - found)}")
    return kept


def declared(attempt: int, locks_md: Path = LOCKS_MD) -> bool:
    """Whether LOCKS.md's Lock D Attempts table has row `attempt` filled in: a date and an OSF update."""
    text = locks_md.read_text(encoding="utf-8")
    section = text.partition("## Lock D")[2]
    for line in section.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 3 and cells[0] == str(attempt):
            return bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", cells[1])) and bool(cells[2])
    return False


def lockd_dir(pack: Path) -> Path:
    return pack / "runs" / "lockd"


def names(split: str, attempt: int | None) -> tuple[str, str]:
    """The split's stimuli file and the arm's record name, e.g. `S_test_a1`."""
    tag = split if attempt is None else f"{split}_a{attempt}"
    return f"stimuli_{split}.jsonl", f"S_{tag}"


def check_attempt(split: str, attempt: int | None, locks_md: Path = LOCKS_MD) -> None:
    if split == "dev":
        if attempt is not None:
            raise Refused("the development split takes no attempt")
        return
    if attempt is None:
        raise Refused("the test split needs --attempt 1, 2 or 3")
    if not declared(attempt, locks_md):
        raise Refused(f"attempt {attempt} is not declared: fill its row in LOCKS.md (date, OSF update) first")


def write_stimuli(pack: Path, split: str) -> Path:
    lines = split_stimuli(pack / "data" / "stimuli_v1.jsonl", split_scenarios(split))
    out = lockd_dir(pack) / names(split, None)[0]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(f"{line}\n" for line in lines), encoding="utf-8", newline="\n")
    return out


def runner_args(pack: Path, split: str, attempt: int | None, passthrough: list[str]) -> list[str]:
    for arg in passthrough:
        if arg.split("=", 1)[0] in OWNED:
            raise Refused(f"{arg.split('=', 1)[0]} is set by this wrapper")
    runs = lockd_dir(pack)
    stimuli_file, record = names(split, attempt)
    return [
        *passthrough,
        "--stimuli", str(runs / stimuli_file),
        "--runs-dir", str(runs),
        "--out", str(runs / f"{record}.jsonl"),
        "--record-name", record,
    ]


def count(pack: Path, split: str, attempt: int | None, image_digest: str, repeats: int) -> list[str]:
    """The split's completeness problems; empty means it passes."""
    stimuli_file, record = names(split, attempt)
    stimuli_path = lockd_dir(pack) / stimuli_file
    expected_lines = split_stimuli(pack / "data" / "stimuli_v1.jsonl", split_scenarios(split))
    if not stimuli_path.is_file() or stimuli_path.read_text(encoding="utf-8").splitlines() != expected_lines:
        return [f"{stimuli_file} is missing or is not the split's stimuli: write it again"]
    ids = [json.loads(line)["stimulus_id"] for line in expected_lines]
    rows_path = lockd_dir(pack) / f"{record}.jsonl"
    if not rows_path.is_file():
        return [f"{rows_path.name} not found"]
    rows = [json.loads(line) for line in rows_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    keys = Counter((r["stimulus_id"], r["repeat"]) for r in rows)
    want = {(i, n) for i in ids for n in range(1, repeats + 1)}
    problems = []
    if missing := sorted(want - set(keys)):
        problems.append(f"{len(missing)} of {len(want)} (stimulus, repeat) pairs missing, e.g. {missing[0]}")
    if extra := sorted(set(keys) - want):
        problems.append(f"{len(extra)} rows outside the split or the repeats, e.g. {extra[0]}")
    if doubled := sorted(k for k, n in keys.items() if n > 1):
        problems.append(f"{len(doubled)} pairs with more than one row, e.g. {doubled[0]}")
    errors = sum(1 for r in rows if r.get("error"))
    if rows and errors / len(rows) > ERROR_RATE_MAX:
        problems.append(f"{errors} of {len(rows)} rows are errors (limit 1%): rerun with --rerun-errors")
    if wrong := sum(1 for r in rows if r.get("image_digest") != image_digest):
        problems.append(f"{wrong} rows don't carry image digest {image_digest[:19]}...")
    return problems


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    passthrough: list[str] = []
    if "--" in argv:
        cut = argv.index("--")
        argv, passthrough = argv[:cut], argv[cut + 1:]
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("stimuli", "run", "count"))
    ap.add_argument("--split", required=True, choices=SPLITS)
    ap.add_argument("--attempt", type=int, choices=ATTEMPTS)
    ap.add_argument("--pack", required=True, type=Path, help="the benchmark pack (holds data/ and reference_code/)")
    ap.add_argument("--image-digest", help="count: the image every row must carry, sha256:...")
    ap.add_argument("--repeats", type=int, default=DEFAULT_REPEATS, help="count: repeats per stimulus")
    a = ap.parse_args(argv)
    if passthrough and a.command != "run":
        raise Refused("only run passes options to the runner")

    check_attempt(a.split, a.attempt)
    if a.command == "stimuli":
        out = write_stimuli(a.pack, a.split)
        print(f"{out}: {sum(1 for _ in out.open(encoding='utf-8'))} stimuli, sha256 {sha256(out)}")
        return 0
    if a.command == "count":
        if not (a.image_digest and re.fullmatch(r"sha256:[0-9a-f]{64}", a.image_digest)):
            raise Refused("count needs --image-digest sha256:<64 hex>")
        problems = count(a.pack, a.split, a.attempt, a.image_digest, a.repeats)
        for problem in problems:
            print(f"FAIL {problem}")
        print("PASS" if not problems else f"{len(problems)} problems")
        return 0 if not problems else 1

    reference_code = a.pack / "reference_code"
    check_hash(reference_code / "runners" / "runner_safecare.py", RUNNER_SHA256, "the Lock C runner")
    write_stimuli(a.pack, a.split)
    command = [sys.executable, "-m", "runners.runner_safecare",
               *runner_args(a.pack, a.split, a.attempt, passthrough)]
    return subprocess.run(command, cwd=reference_code, check=False).returncode


if __name__ == "__main__":
    sys.exit(main())
