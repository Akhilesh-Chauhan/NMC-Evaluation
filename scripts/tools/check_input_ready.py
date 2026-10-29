# -*- coding: utf-8 -*-
"""Is an input version complete enough for the evaluation pipeline to run on it?

Checks the row schema each step actually reads, the things that would make a metric meaningless
rather than merely absent, and the configuration the run needs. Exits non-zero on a BLOCKER.

    python scripts/tools/check_input_ready.py --input-version rohit-v1 [--gt-version v3]
"""
import sys
import json
import argparse
from pathlib import Path

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "config.py").exists())))
import config

# field -> the steps that read it
REQUIRED = {
    "tc_no":        "Steps 1-5",
    "question":     "Step 2 (RAGAS user_input), Step 3 (judge)",
    "answer":       "Step 2 (RAGAS response), Step 3 (judge Answer B)",
    "contexts":     "Step 2 (faithfulness, context_precision, context_recall), Step 3",
    "ground_truth": "Step 2 (answer_correctness, context_recall), Step 3",
}
OPTIONAL = {
    "brief_answer": "Step 3 - without it the brief-side criteria and layering_value are null",
    "answer_kind":  "Step 3 - which side of the comparison `answer` is",
    "confidence":   "reporting only",
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input-version", default=None)
    ap.add_argument("--gt-version", default=None)
    a = ap.parse_args()
    ver = a.input_version or config.INPUT_VERSION
    gtv = a.gt_version or config.GROUND_TRUTH_VERSION

    blockers, warnings, notes = [], [], []
    in_dir = config.PROJECT_ROOT / "input" / ver
    print(f"\n  Input        : input/{ver}")
    print(f"  Ground truth : {gtv}")

    # ---- 1. the input exists and parses --------------------------------------
    resp = in_dir / "chatbot_responses.json"
    if not resp.exists():
        print(f"\n  BLOCKER: {resp} does not exist")
        sys.exit(1)
    rows = json.load(open(resp, encoding="utf-8"))
    print(f"  Rows         : {len(rows)}")
    for f in ("metadata.json", "README.md"):
        if not (in_dir / f).exists():
            notes.append(f"no {f} in input/{ver} (not needed to run, but the capture is undocumented)")
    raw = in_dir / "raw"
    n_raw = len(list(raw.glob("*.json"))) if raw.exists() else 0
    if n_raw != len(rows):
        notes.append(f"raw/ holds {n_raw} files for {len(rows)} rows")

    gt_path = config.PROJECT_ROOT / "input" / "ground_truth" / gtv / "ground_truth_dataset.json"
    gt = {g["tc_no"]: g for g in json.load(open(gt_path, encoding="utf-8"))} if gt_path.exists() else {}
    # decline rows are judged by the decline check, not RAGAS: retrieving nothing is no defect there
    declines = {t for t, g in gt.items() if g.get("expected_behaviour") == "decline"}

    # ---- 2. schema -----------------------------------------------------------
    for field, who in REQUIRED.items():
        missing = [r.get("tc_no", "?") for r in rows if not str(r.get(field) or "").strip()
                   and not (field == "contexts" and r.get("contexts"))]
        if field == "contexts":
            missing = [r.get("tc_no", "?") for r in rows if not r.get("contexts") and r.get("tc_no") not in declines]
            exempt = [r.get("tc_no", "?") for r in rows if not r.get("contexts") and r.get("tc_no") in declines]
            if exempt:
                notes.append(f"{len(exempt)} decline row(s) retrieved nothing - fine, the decline check "
                             f"does not need contexts and RAGAS does not score them: {exempt}")
        if missing:
            blockers.append(f"{len(missing)} row(s) have an empty `{field}` - needed by {who}: "
                            f"{missing[:8]}")
    for field, why in OPTIONAL.items():
        # `confidence` is numeric and 0.0 is a real, meaningful value - test for absence, not
        # falsiness, or a zero-confidence row reads as a missing field.
        absent = [r.get("tc_no", "?") for r in rows
                  if r.get(field) is None or (isinstance(r.get(field), str) and not r[field].strip())]
        if absent:
            warnings.append(f"{len(absent)} row(s) have no `{field}` - {why}"
                            + (f": {absent[:6]}" if len(absent) < len(rows) else " (all rows)"))

    # ---- 3. every row matches the canonical ground truth ---------------------
    if not gt_path.exists():
        blockers.append(f"no ground truth at {gt_path}")
    else:
        unknown = [r["tc_no"] for r in rows if r["tc_no"] not in gt]
        if unknown:
            blockers.append(f"{len(unknown)} row(s) name a tc_no absent from ground truth {gtv}: {unknown[:8]}")
        stale = [r["tc_no"] for r in rows
                 if r["tc_no"] in gt and r.get("ground_truth") != gt[r["tc_no"]]["ground_truth"]]
        if stale:
            notes.append(f"{len(stale)} row(s) carry a stale copy of the reference; Step 1 overwrites "
                         f"them from {gtv}, so scoring is unaffected: {stale[:6]}")
        dup = [t for t in {r["tc_no"] for r in rows} if [r["tc_no"] for r in rows].count(t) > 1]
        if dup:
            blockers.append(f"duplicate tc_no in the input: {dup}")
        print(f"  Coverage     : {len(rows)} of {len(gt)} ground-truth questions "
              f"({len(rows)/max(1,len(gt))*100:.0f}%)")

    # ---- 4. things that make a metric meaningless rather than absent ---------
    thin = [(r["tc_no"], len(r.get("contexts") or [])) for r in rows
            if len(r.get("contexts") or []) < 3 and r["tc_no"] not in declines]
    if thin:
        warnings.append(f"{len(thin)} row(s) retrieved fewer than 3 chunks - faithfulness and the "
                        f"context metrics carry little weight there: {thin}")
    short = [r["tc_no"] for r in rows if len(str(r.get("answer") or "")) < 200]
    if short:
        warnings.append(f"{len(short)} row(s) have an answer under 200 characters - check it is a real "
                        f"answer and not an error string: {short}")
    lowconf = [r["tc_no"] for r in rows if r.get("low_confidence")]
    if lowconf:
        warnings.append(f"{len(lowconf)} row(s) are flagged low-confidence by the bot: {lowconf}")

    # ---- 5. judge routing ----------------------------------------------------
    try:
        from scripts.pipeline.run_judge import kinds_present
        import collections
        # a conversation turn holds one reply by design; the one-kind warning is for the others
        kinds = collections.Counter(tuple(sorted(kinds_present(r))) for r in rows if not r.get("conversation"))
        nconv = sum(1 for r in rows if r.get("conversation"))
        print(f"  Judge routing: {dict(kinds)}" + (f" + {nconv} conversation turn(s), one reply each" if nconv else ""))
        if any(len(k) < 2 for k in kinds):
            n = sum(v for k, v in kinds.items() if len(k) < 2)
            warnings.append(f"{n} row(s) carry only one answer kind - their brief/detailed gap and "
                            f"layering_value will be null (by design, not an error)")
    except Exception as e:
        blockers.append(f"judge routing could not be evaluated: {e}")

    # ---- 6. configuration the run needs --------------------------------------
    if not config.BEDROCK_JUDGE_MODEL_ID:
        blockers.append("BEDROCK_JUDGE_MODEL_ID is not set - Steps 2 and 3 cannot call the judge")
    if not (config.AWS_ACCESS_KEY_ID and config.AWS_SECRET_ACCESS_KEY):
        blockers.append("AWS credentials are not set - Steps 2 and 3 cannot reach Bedrock")
    ledger = config.PROJECT_ROOT / "input" / "regulatory_status_ledger.json"
    if not ledger.exists():
        blockers.append("input/regulatory_status_ledger.json is missing - the judge needs it")
    else:
        try:
            json.load(open(ledger, encoding="utf-8"))
        except Exception as e:
            blockers.append(f"the status ledger does not parse: {e}")
    if config.INPUT_VERSION != ver:
        notes.append(f".env has INPUT_VERSION={config.INPUT_VERSION}; run this capture with "
                     f"`python main.py --input-version {ver}` or change .env")
    if config.GROUND_TRUTH_VERSION != gtv:
        notes.append(f".env has GROUND_TRUTH_VERSION={config.GROUND_TRUTH_VERSION}, checking against {gtv}")

    # ---- report --------------------------------------------------------------
    for title, items in (("BLOCKER", blockers), ("WARNING", warnings), ("NOTE", notes)):
        if items:
            print(f"\n  {title}S ({len(items)}):")
            for i in items:
                print(f"    - {i}")
    print()
    if blockers:
        print(f"  NOT READY - {len(blockers)} blocker(s) must be cleared first.\n")
        sys.exit(1)
    print(f"  READY to run: python main.py --input-version {ver}"
          + (f" --gt-version {gtv}" if gtv != config.GROUND_TRUTH_VERSION else "") + "\n")


if __name__ == "__main__":
    main()
