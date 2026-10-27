#!/usr/bin/env python3
"""Live monitor for a running NMC evaluation (same idea as the DoE and MoSJE watch_run.py).

    python3 scripts/tools/watch_run.py                 # one snapshot, auto-detect run + log
    python3 scripts/tools/watch_run.py --loop 30        # refresh every 30s until the run finishes
    python3 scripts/tools/watch_run.py --run runs/2026-09-30_rohit-v1_run1

Read-only: it never touches the run's artifacts. Safe to leave running in a second terminal.

What it shows
  * the pipeline (main.py), a stand-alone RAGAS or judge step, or a capture/import that is running,
    with elapsed time, CPU and RSS;
  * the run directory and its milestone artifacts with true CSV row counts;
  * RAGAS progress from the log (tqdm "Evaluating: 62%| 103/165 [27:09<12:20]"), including the
    NaN retry passes, and judge progress from the "judged TC-Qn brief a/b/c/d/e detailed ..." lines;
  * the phase, and when complete the report paths and the run log.
Logs are read from logs/pipeline_<input version>.log (write them with
`python main.py 2>&1 | tee logs/pipeline_<version>.log`, which main.py also does itself).
"""

import argparse
import csv
import json
import re
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "config.py").exists())
sys.path.insert(0, str(ROOT))
import config  # noqa: E402
LOGS = ROOT / "logs"
MILESTONES = ["prepared_dataset.json", "ragas_results.csv", "judge_results.csv", "combined_scores.csv"]
PROC_KINDS = (("main.py", "pipeline"), ("run_ragas.py", "ragas"), ("run_judge.py", "judge"),
              ("fetch_chatbot_responses.py", "capture"), ("import_langfuse_traces.py", "import"))
TQDM = re.compile(r"Evaluating:\s+\d+%\|[^|]*\|\s*(\d+)/(\d+)\s*\[([0-9:]+)<([0-9:?]+)")
JUDGED = re.compile(r"judged (TC-Q\d+)\s+brief\s+(\S+)\s+detailed\s+(\S+)\s+layering\s+(\S+)")
RETRY = re.compile(r"NaN retry (\d+)/(\d+): (\d+) row")


def sh(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=5).stdout.strip()
    except Exception:
        return ""


def find_processes():
    out = sh(["ps", "-eo", "pid,etime,time,nlwp,rss,args"])
    found = []
    for line in out.splitlines()[1:]:
        parts = line.split(None, 5)
        if len(parts) < 6:
            continue
        pid, etime, cpu, nlwp, rss, args = parts
        if "python" not in args or "watch_run" in args:
            continue
        for needle, kind in PROC_KINDS:
            if needle in args:
                found.append({"kind": kind, "pid": pid, "etime": etime, "cpu": cpu, "threads": nlwp,
                              "rss_mb": int(rss) / 1024})
                break
    return found


def resolve_run_dir(explicit):
    if explicit:
        return Path(explicit)
    cands = [p for p in (ROOT / "runs").glob("*") if p.is_dir() and not p.is_symlink() and p.name != "latest"
             and (p / "run_config.json").is_file()]
    return max(cands, key=lambda p: p.stat().st_mtime) if cands else None


def csv_rows(path):
    try:
        with open(path, newline="", encoding="utf-8") as f:
            return max(0, sum(1 for _ in csv.reader(f)) - 1)
    except Exception:
        return None


def log_for(run_dir, explicit):
    if explicit:
        return Path(explicit)
    version = None
    if run_dir and (run_dir / "run_config.json").exists():
        try:
            version = json.loads((run_dir / "run_config.json").read_text(encoding="utf-8")).get("input_version")
        except Exception:
            pass
    if version and (LOGS / f"pipeline_{version}.log").exists():
        return LOGS / f"pipeline_{version}.log"
    logs = sorted(LOGS.glob("*.log"), key=lambda p: p.stat().st_mtime, reverse=True) if LOGS.exists() else []
    return logs[0] if logs else None


def tail_text(path, n=400_000):
    try:
        return path.read_bytes()[-n:].decode("utf-8", "replace").replace("\r", "\n")
    except Exception:
        return ""


def bar(pct, width=25):
    k = int(pct / (100 / width))
    return "#" * k + "." * (width - k)


def snapshot(run_dir, explicit_log):
    print(f"\n{'=' * 76}\n  {datetime.now():%H:%M:%S}   NMC evaluation monitor")
    procs = find_processes()
    if procs:
        for p in procs:
            print(f"  process : {p['kind']:<9} PID {p['pid']:<7} elapsed {p['etime']:<10} cpu {p['cpu']:<9} "
                  f"threads {p['threads']:<3} rss {p['rss_mb']:.0f} MB")
    else:
        print("  process : NOT RUNNING (finished, not started, or died)")
    if run_dir is None:
        print("  run dir : none found under runs/")
        return bool(procs)
    print(f"  run dir : {run_dir.name}")
    art = run_dir / "artifacts"
    expected = None
    if (art / "prepared_dataset.json").exists():
        try:
            expected = len(json.loads((art / "prepared_dataset.json").read_text(encoding="utf-8")))
        except Exception:
            pass
    if expected:
        print(f"  dataset : {expected} questions")
    print()
    for name in MILESTONES:
        f = art / name
        if f.exists():
            st = f.stat()
            extra = ""
            if name.endswith(".csv"):
                n = csv_rows(f)
                if n is not None:
                    extra = f"  {n} rows" + (f" / {expected}" if expected else "")
            print(f"    [done] {name:<22} {datetime.fromtimestamp(st.st_mtime):%H:%M:%S}  {st.st_size:>10,} B{extra}")
        else:
            print(f"    [....] {name:<22} pending")
    print()
    log = log_for(run_dir, explicit_log)
    text = tail_text(log) if log else ""
    last = None
    for m in TQDM.finditer(text):
        last = m
    retries = RETRY.findall(text)
    if last:
        done, total, el, eta = int(last.group(1)), int(last.group(2)), last.group(3), last.group(4)
        pct = 100.0 * done / total if total else 0
        tag = f"   retry pass {retries[-1][0]}/{retries[-1][1]} over {retries[-1][2]} row(s)" if retries and total < (expected or 0) * 5 else ""
        print(f"    RAGAS  [{bar(pct)}] {done:>4}/{total:<4} {pct:5.1f}%   elapsed {el}  eta {eta}{tag}   ({log.name})")
    elif (art / "ragas_results.csv").exists():
        print(f"    RAGAS  [{bar(100)}] complete")
    else:
        print("    RAGAS  no progress yet" + (f"   ({log.name})" if log else "   (no log found in logs/)"))
    judged = JUDGED.findall(text)
    if judged:
        tot = expected or len(judged)
        pct = 100.0 * len(judged) / tot if tot else 0
        weaker = Counter()
        for _, b, d, _ in judged:
            try:
                bb = sum(float(x) for x in b.split("/")); dd = sum(float(x) for x in d.split("/"))
                weaker["detailed weaker" if dd < bb else ("brief weaker" if bb < dd else "equal")] += 1
            except ValueError:
                pass
        tally = "  ".join(f"{k} {v}" for k, v in weaker.items())
        print(f"    JUDGE  [{bar(pct)}] {len(judged):>4}/{tot:<4} {pct:5.1f}%   {tally}")
    elif (art / "judge_results.csv").exists():
        print(f"    JUDGE  [{bar(100)}] complete")
    else:
        print("    JUDGE  no progress yet")
    if not (art / "ragas_results.csv").exists() or not (art / "judge_results.csv").exists():
        phase = "RAGAS / JUDGE running" if procs else "RAGAS / JUDGE not finished and no process running - check the log"
    elif not (art / "combined_scores.csv").exists():
        phase = "SCORING + REPORTS (seconds)"
    else:
        phase = "COMPLETE" if not procs else "COMPLETE (a partial re-run is in progress)"
    print(f"\n  phase   : {phase}")
    if phase.startswith("COMPLETE"):
        for rpt in sorted((run_dir / "reports").glob("*")) if (run_dir / "reports").exists() else []:
            print(f"  report  : {rpt}")
        rl = run_dir / "run_log.txt"
        if rl.exists():
            print("\n  " + rl.read_text(encoding="utf-8").strip().replace("\n", "\n  "))
    return bool(procs)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", default=None, help="run dir (default: newest run under runs/)")
    ap.add_argument("--log", default=None, help="pipeline log (default: logs/pipeline_<version>.log)")
    ap.add_argument("--loop", type=int, default=0, metavar="SECS", help="refresh every SECS until the run completes")
    a = ap.parse_args()
    if not a.loop:
        snapshot(resolve_run_dir(a.run), a.log)
        return
    try:
        while True:
            if not snapshot(resolve_run_dir(a.run), a.log):
                print("\n  nothing is running - monitor exiting.")
                return
            time.sleep(a.loop)
    except KeyboardInterrupt:
        print("\n  monitor stopped (the evaluation is unaffected).")


if __name__ == "__main__":
    main()
