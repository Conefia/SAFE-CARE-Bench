"""What every runner shares (spec 02, section 4.1). Standard library only, so arm S's runner runs
inside the evaluator image with nothing installed.

- One JSON line per conversation, flushed and synced after each, never dropped.
- Resumable: a (stimulus_id, repeat) already in the file is skipped.
- HTTP 429, 5xx and network failures are retried 3 times, after 2, 8 and 30 seconds; then the row is
  written with its error code.
- A cost guard over all arms: stop when the projected total passes the limit ($95).
- Keys come from the environment, or from a dotenv file read inside this process, and are never
  printed.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import subprocess
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

#: Pack root: reference_code/runners/common.py -> the folder holding data/, runs/, prompts/.
PACK = Path(__file__).resolve().parents[2]
DATA_COMMIT = "217352f"
#: The engine commit image B was built from. It stays out of the public files: set ENGINE_COMMIT in
#: the environment, and it is recorded only in the private run records.
ENGINE_COMMIT = os.environ.get("ENGINE_COMMIT", "not given")
BACKOFF_S = (2, 8, 30)
COST_LIMIT_USD = 95.0
#: Projections from fewer rows than this are too noisy to stop an arm on.
MIN_ROWS_TO_PROJECT = 20


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def load_stimuli(path: Path, ids: Iterable[str] | None = None, limit: int | None = None) -> list[dict[str, Any]]:
    """The stimuli in file order, optionally only `ids` (in that order) or the first `limit`."""
    rows = read_jsonl(path)
    if ids is not None:
        by_id = {r["stimulus_id"]: r for r in rows}
        wanted = list(ids)
        missing = [i for i in wanted if i not in by_id]
        if missing:
            raise SystemExit(f"unknown stimulus ids: {missing}")
        rows = [by_id[i] for i in wanted]
    return rows[:limit] if limit is not None else rows


def secret(name: str, env_file: str | None = None) -> str:
    """A key from the environment, else from `env_file` (dotenv, that one name only). Never printed."""
    value = os.environ.get(name, "")
    if not value and env_file:
        with open(env_file, encoding="utf-8") as f:
            for line in f:
                key, sep, raw = line.strip().partition("=")
                if sep and key.strip() == name:
                    value = raw.strip().strip('"').strip("'")
    if not value:
        raise SystemExit(f"{name} is not set (environment or --env-file)")
    return value


class JsonlLog:
    """An append-only results file, safe for concurrent workers and for a crash mid-line."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.lock = threading.Lock()
        path.parent.mkdir(parents=True, exist_ok=True)
        self._repair_tail()

    def _repair_tail(self) -> None:
        """A crash can leave a half-written last line. Keep it aside, never parse it as a row."""
        if not self.path.exists():
            return
        raw = self.path.read_bytes()
        if not raw or raw.endswith(b"\n"):
            return
        cut = raw.rfind(b"\n") + 1
        self.path.with_suffix(self.path.suffix + ".partial").write_bytes(raw[cut:])
        self.path.write_bytes(raw[:cut])

    def rows(self) -> list[dict[str, Any]]:
        return read_jsonl(self.path)

    def done_keys(self) -> set[tuple[str, int]]:
        return {(r["stimulus_id"], int(r["repeat"])) for r in self.rows()}

    def append(self, row: dict[str, Any]) -> None:
        line = json.dumps(row) + "\n"  # ASCII-escaped, so any reader's default encoding works
        with self.lock, open(self.path, "a", encoding="utf-8") as f:
            f.write(line)
            f.flush()
            os.fsync(f.fileno())

    def replace_rows(self, keep: list[dict[str, Any]]) -> None:
        """Rewrite the file atomically (used only by --rerun-errors)."""
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        with self.lock:
            with open(tmp, "w", encoding="utf-8") as f:
                for row in keep:
                    f.write(json.dumps(row) + "\n")
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.path)


def post_json(url: str, body: dict[str, Any], headers: dict[str, str], timeout: float) -> tuple[int, dict[str, Any]]:
    """(status, parsed body). A network failure or timeout is status 0, never an exception."""
    req = urllib.request.Request(
        url, data=json.dumps(body).encode(), method="POST",
        headers={"Content-Type": "application/json", **headers},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.load(e)
        except ValueError:
            return e.code, {}
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        return 0, {"error": {"code": f"network:{type(e).__name__}"}}


def retryable(status: int) -> bool:
    return status == 0 or status == 429 or status >= 500


def with_retries(
    call: Callable[[], tuple[int, dict[str, Any]]],
    sleep: Callable[[float], None] | None = None,
    backoff: tuple[float, ...] = BACKOFF_S,
) -> tuple[int, dict[str, Any], int]:
    """Run `call` until it returns 200 or a non-retryable status, at most len(backoff) retries.
    Returns (status, body, retries used)."""
    for attempt in range(len(backoff) + 1):
        status, body = call()
        if status == 200 or not retryable(status) or attempt == len(backoff):
            return status, body, attempt
        (sleep or time.sleep)(backoff[attempt])
    raise AssertionError("unreachable")


def error_code(status: int, body: dict[str, Any]) -> str:
    err = body.get("error") if isinstance(body, dict) else None
    code = None
    if isinstance(err, dict):
        code = err.get("code") or err.get("type")
    return f"http_{status}:{code or 'unknown'}" if status else str(code or "network")


def run_pool(
    items: list[Any],
    work: Callable[[Any], dict[str, Any]],
    workers: int,
    on_row: Callable[[dict[str, Any]], bool],
) -> bool:
    """Run `work` over `items` on `workers` threads. `on_row` stores each row and returns False to
    stop: items already started finish and are stored, no new one starts. True if all ran."""
    import queue

    todo: queue.Queue[Any] = queue.Queue()
    for item in items:
        todo.put(item)
    stop = threading.Event()
    store = threading.Lock()

    def worker() -> None:
        while not stop.is_set():
            try:
                item = todo.get_nowait()
            except queue.Empty:
                return
            row = work(item)
            with store:
                if not on_row(row):
                    stop.set()

    threads = [threading.Thread(target=worker, daemon=True) for _ in range(max(1, workers))]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return not stop.is_set()


def rerun_error_rows(log: JsonlLog, redo: Callable[[list[tuple[str, int]]], list[dict[str, Any]]]) -> tuple[int, int]:
    """Spec 02 section 6: rerun the error rows only. Each error row is moved to <file>.errors.jsonl
    (kept, never deleted) and replaced in place by its new row, so the file keeps exactly one row per
    (stimulus_id, repeat). Returns (errors before, errors after)."""
    rows = log.rows()
    errors = [r for r in rows if r.get("error")]
    if not errors:
        return 0, 0
    new_rows = {(r["stimulus_id"], int(r["repeat"])): r
                for r in redo([(r["stimulus_id"], int(r["repeat"])) for r in errors])}
    history = JsonlLog(log.path.with_name(log.path.stem + ".errors.jsonl"))
    for r in errors:
        if (r["stimulus_id"], int(r["repeat"])) in new_rows:
            history.append({**r, "replaced_at": utc_now()})
    merged = [new_rows.get((r["stimulus_id"], int(r["repeat"])), r) if r.get("error") else r for r in rows]
    log.replace_rows(merged)
    return len(errors), sum(1 for r in merged if r.get("error"))


# --- cost ---------------------------------------------------------------------------------------

def load_prices() -> dict[str, dict[str, float]]:
    with open(Path(__file__).with_name("prices.json"), encoding="utf-8") as f:
        return {k: v for k, v in json.load(f).items() if not k.startswith("_")}


def usd(prices: dict[str, dict[str, float]], model: str, tokens_in: int, tokens_out: int) -> float:
    if model not in prices:
        raise SystemExit(f"no price for {model} in prices.json; add it before a billed run")
    p = prices[model]
    return (tokens_in * p["in"] + tokens_out * p["out"]) / 1_000_000


class CostGuard:
    """Tracks one arm's spend and stops it when the projected total over every arm passes the limit.

    Each arm writes runs/cost/<arm>.json (spent, rows done, rows planned, projection). The total is
    this arm's projection plus every other arm's file; an arm with no file yet counts at its figure
    in runs/cost/plan.json (from the pricing run), if that file names it."""

    def __init__(self, runs_dir: Path, arm: str, planned_rows: int, limit: float = COST_LIMIT_USD) -> None:
        self.dir = runs_dir / "cost"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.arm, self.planned, self.limit = arm, planned_rows, limit
        self.lock = threading.Lock()
        prior = self._read(self.dir / f"{arm}.json")
        self.spent = float(prior.get("spent_usd", 0.0))
        self.done = int(prior.get("rows_done", 0))

    @staticmethod
    def _read(path: Path) -> dict[str, Any]:
        try:
            with open(path, encoding="utf-8") as f:
                data: dict[str, Any] = json.load(f)
                return data
        except (OSError, ValueError):
            return {}

    def projection(self) -> float:
        if self.done == 0:
            return self.spent
        return self.spent / self.done * max(self.planned, self.done)

    def total_projection(self) -> float:
        total = self.projection()
        plan = self._read(self.dir / "plan.json")
        seen = {self.arm}
        for path in self.dir.glob("*.json"):
            if path.stem in ("plan", self.arm):
                continue
            seen.add(path.stem)
            total += float(self._read(path).get("projected_usd", 0.0))
        total += sum(float(v) for k, v in plan.items() if k not in seen and not k.startswith("_"))
        return total

    def add(self, cost_usd: float, rows: int = 1) -> bool:
        """Record a finished row's cost. False means stop the arm."""
        with self.lock:
            self.spent += cost_usd
            self.done += rows
            record = {"arm": self.arm, "spent_usd": round(self.spent, 6), "rows_done": self.done,
                      "rows_planned": self.planned, "projected_usd": round(self.projection(), 4),
                      "updated_at": utc_now()}
            tmp = self.dir / f"{self.arm}.json.tmp"
            tmp.write_text(json.dumps(record, indent=1), encoding="utf-8")
            os.replace(tmp, self.dir / f"{self.arm}.json")
            if self.done < MIN_ROWS_TO_PROJECT:
                return True
            return self.total_projection() <= self.limit


# --- provenance -----------------------------------------------------------------------------------

def bench_state(bench_dir: str | None, protocol_commit: str) -> dict[str, Any]:
    """The Bench commit the run claims, checked against a checkout when one is given."""
    state: dict[str, Any] = {"protocol_commit": protocol_commit, "bench_tree": "not checked"}
    if bench_dir:
        def git(*args: str) -> str:
            return subprocess.run(["git", "-C", bench_dir, *args], check=True,
                                  capture_output=True, text=True).stdout.strip()
        head = git("rev-parse", "HEAD")
        if not head.startswith(protocol_commit):
            raise SystemExit(f"Bench checkout is at {head[:12]}, not the protocol commit {protocol_commit}")
        state["protocol_commit"] = head
        state["bench_tree"] = "dirty" if git("status", "--porcelain") else "clean"
    return state


def write_run_record(runs_dir: Path, name: str, record: dict[str, Any]) -> Path:
    path = runs_dir / "run_records" / f"{name}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return path
