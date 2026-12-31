"""NMC Chatbot Evaluation Pipeline - Main Orchestrator."""

import sys
import time
import argparse
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent))
import config


class _Tee:
    """Duplicate a stream into logs/pipeline_<input version>.log so scripts/tools/watch_run.py can follow the run."""

    def __init__(self, stream, path):
        self._s, self._f = stream, open(path, "a", encoding="utf-8")

    def write(self, data):
        self._s.write(data)
        self._f.write(data)
        self._f.flush()

    def flush(self):
        self._s.flush()
        self._f.flush()

    def __getattr__(self, name):
        return getattr(self._s, name)


def _start_log(input_version: str) -> Path:
    logs = config.PROJECT_ROOT / "logs"
    logs.mkdir(exist_ok=True)
    path = logs / f"pipeline_{input_version}.log"
    with open(path, "a", encoding="utf-8") as f:
        f.write(f"\n===== {datetime.now().isoformat(timespec='seconds')} =====\n")
    sys.stdout = _Tee(sys.stdout, path)
    sys.stderr = _Tee(sys.stderr, path)
    return path


def run_pipeline(frameworks=None, force=False, input_version=None, gt_version=None,
                 fetch_first=False, answer_kind=None):
    start = time.time()

    if input_version:
        config.INPUT_VERSION = input_version
        config.INPUT_DIR = config.PROJECT_ROOT / "input" / input_version
    if gt_version:
        config.GROUND_TRUTH_VERSION = gt_version
        config.GROUND_TRUTH_DIR = config.PROJECT_ROOT / "input" / "ground_truth" / gt_version
    if answer_kind:
        config.CHATBOT_ANSWER_KIND = answer_kind
    if frameworks is None:
        frameworks = config.EVAL_FRAMEWORKS
    log_path = _start_log(config.INPUT_VERSION)

    print("=" * 70)
    print("  NMC CHATBOT — RAGAS EVALUATION PIPELINE")
    print("=" * 70)
    print(f"  Input version:  {config.INPUT_VERSION}")
    print(f"  Ground truth:   {config.GROUND_TRUTH_VERSION}")
    print(f"  Chatbot:        {config.CHATBOT_VERSION}")
    print(f"  Judge model:    {config.BEDROCK_JUDGE_MODEL_ID}")
    print(f"  Frameworks:     {', '.join(frameworks)}")
    print(f"  RAGAS mode:     {config.RAGAS_MODE}")
    print(f"  RAGAS tiers:    " + (f"{', '.join(config.RAGAS_FULL_TIERS)}"
                                   + (f" + {len(config.RAGAS_FULL_TC)} named questions" if config.RAGAS_FULL_TC else "")
                                   + " on every metric, the rest on faithfulness only"
                                   if config.RAGAS_FULL_TIERS else "every tier on every metric"))
    print("=" * 70)

    run_dir = config.get_run_dir(force_new=True)
    print(f"\n  Run directory: {run_dir}")
    config.save_run_config(run_dir)

    log = [f"Pipeline started: {datetime.now().isoformat()}\n"]

    def banner(num, name):
        print(f"\n{'-' * 70}")
        print(f"  STEP {num}: {name}")
        print(f"{'-' * 70}")

    def step(num, name, fn, *args, fatal=False):
        banner(num, name)
        t0 = time.time()
        try:
            fn(*args)
            log.append(f"Step {num} ({name}): OK ({time.time()-t0:.1f}s)\n")
            return True
        except Exception as e:
            print(f"  FAILED: {e}")
            log.append(f"Step {num} ({name}): FAILED - {e}\n")
            import traceback
            traceback.print_exc()
            if fatal and not force:
                print("\n  Pipeline aborted. Use --force to continue despite errors.")
            return False

    # --- STEP 0 (optional): fetch live chatbot responses ---
    if fetch_first:
        from scripts.tools.fetch_chatbot_responses import fetch
        if not step(0, "Fetch Chatbot Responses", lambda: fetch(kind=config.CHATBOT_ANSWER_KIND),
                    fatal=True) and not force:
            return

    # --- STEP 1: prepare ---
    from scripts.pipeline.prepare_dataset import prepare
    if not step(1, "Prepare Dataset", prepare, run_dir, fatal=True) and not force:
        return

    # --- STEP 2: RAGAS ---
    if "ragas" in frameworks:
        from scripts.pipeline.run_ragas import run_ragas_evaluation
        step(2, "Run RAGAS Evaluation", run_ragas_evaluation, run_dir)
    else:
        print("\n  [Skipped] RAGAS — not in selected frameworks")

    # --- STEP 3: custom NMC judge ---
    if "judge" in frameworks:
        from scripts.pipeline.run_judge import run_judge_evaluation
        step(3, "Run Custom NMC Judge", run_judge_evaluation, run_dir)
    else:
        print("\n  [Skipped] Custom judge - not in selected frameworks")

    # --- STEP 4: score ---
    from scripts.pipeline.score_and_status import combine_scores
    step(4, "Score & Status (side by side)", combine_scores, run_dir)

    # --- STEP 5: report ---
    from scripts.pipeline.generate_report import generate_report
    step(5, "Generate Report", generate_report, run_dir)

    elapsed = time.time() - start
    config.update_latest_symlink(run_dir)

    print(f"\n{'=' * 70}")
    print("  PIPELINE COMPLETE")
    print(f"{'=' * 70}")
    print(f"  Total time:    {elapsed:.1f}s ({elapsed/60:.1f} min)")
    from scripts.common import token_usage as TU
    print("\n".join(TU.summary_lines(TU.load(run_dir))))
    print(f"  Run directory: {run_dir}")
    reports = run_dir / "reports"
    if reports.exists():
        print("  Reports:")
        for f in sorted(reports.iterdir()):
            print(f"    - {f.name}")
    print(f"\n  Latest symlink: runs/latest -> {run_dir.name}")
    print(f"  Log:            {log_path.relative_to(config.PROJECT_ROOT)}")

    log.append(f"\nPipeline completed: {datetime.now().isoformat()}\nTotal: {elapsed:.1f}s\n")
    (run_dir / "run_log.txt").write_text("".join(log), encoding="utf-8")


def compare_runs(run_id_1, run_id_2):
    """Compare two runs on whichever composites both of them carry."""
    import pandas as pd
    p1 = config.RUNS_DIR / run_id_1 / "artifacts" / "combined_scores.csv"
    p2 = config.RUNS_DIR / run_id_2 / "artifacts" / "combined_scores.csv"
    for p, rid in ((p1, run_id_1), (p2, run_id_2)):
        if not p.exists():
            print(f"  ERROR: {rid} has no combined_scores.csv")
            return
    df1, df2 = pd.read_csv(p1), pd.read_csv(p2)

    print(f"\n  {'RUN COMPARISON':^58}")
    print(f"  {run_id_1}  vs  {run_id_2}")
    print("  " + "-" * 58)

    for score_col, status_col, label in (("ragas_score", "ragas_status", "RAGAS"),
                                         ("faithfulness", None, "RAGAS FAITHFULNESS"),
                                         ("brief_score", "brief_status", "JUDGE - BRIEF"),
                                         ("detailed_score", "detailed_status", "JUDGE - DETAILED"),
                                         ("decline_brief_score", "decline_brief_status", "DECLINE CHECK - BRIEF"),
                                         ("decline_detailed_score", "decline_detailed_status", "DECLINE CHECK - DETAILED")):
        if score_col not in df1.columns or score_col not in df2.columns:
            print(f"  {label}: not present in both runs, skipped")
            continue
        # Like for like: only the questions both runs score. A run may score RAGAS on fewer tiers
        # (config.RAGAS_FULL_TIERS), and "Not applicable" decline rows are not in the answer measures.
        keep = ["tc_no", score_col] + ([status_col] if status_col else [])
        merged = (df1.reindex(columns=keep).merge(df2.reindex(columns=keep), on="tc_no", suffixes=("_old", "_new"))
                  .dropna(subset=[f"{score_col}_old", f"{score_col}_new"]))
        if merged.empty:
            print(f"\n  {label}: no question scored by both runs, skipped")
            continue
        passed = lambda s: (merged[f"{status_col}_{s}"] == "Pass") if status_col \
            else (merged[f"{score_col}_{s}"] >= config.PASS_THRESHOLD)
        pr1, pr2 = passed("old").mean() * 100, passed("new").mean() * 100
        m1, m2 = merged[f"{score_col}_old"].mean(), merged[f"{score_col}_new"].mean()
        print(f"\n  {label}  ({len(merged)} questions scored by both runs)")
        print(f"    Pass rate:  {pr1:5.1f}% -> {pr2:5.1f}%   ({pr2-pr1:+.1f})")
        print(f"    Avg score:  {m1:5.3f} -> {m2:5.3f}   ({m2-m1:+.3f})")
        merged["delta"] = merged[f"{score_col}_new"] - merged[f"{score_col}_old"]
        print(f"    Improved: {(merged['delta'] > 0.05).sum()}   "
              f"Regressed: {(merged['delta'] < -0.05).sum()}")
        worst = merged.nsmallest(3, "delta")
        for _, r in worst.iterrows():
            if r["delta"] < -0.05:
                print(f"      {r['tc_no']:<8} {r[f'{score_col}_old']:.3f} -> "
                      f"{r[f'{score_col}_new']:.3f}  ({r['delta']:+.3f})")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="NMC Chatbot Evaluation Pipeline")
    ap.add_argument("--frameworks", type=str, default=None,
                    help="comma-separated: ragas, judge (default: both)")
    ap.add_argument("--force", action="store_true", help="continue despite step errors")
    ap.add_argument("--input-version", type=str, default=None)
    ap.add_argument("--gt-version", type=str, default=None)
    ap.add_argument("--fetch", action="store_true",
                    help="ask the live chatbot first (Step 0) before evaluating")
    ap.add_argument("--kind", choices=["brief", "detailed"], default=None,
                    help="which answer to score when using --fetch")
    ap.add_argument("--compare", nargs=2, metavar=("RUN1", "RUN2"))
    args = ap.parse_args()

    if args.compare:
        compare_runs(*args.compare)
    else:
        run_pipeline(
            frameworks=args.frameworks.split(",") if args.frameworks else None,
            force=args.force,
            input_version=args.input_version,
            gt_version=args.gt_version,
            fetch_first=args.fetch,
            answer_kind=args.kind,
        )
