"""Step 1: Validate chatbot_responses.json against the ground truth -> prepared_dataset.json."""

import sys
import json
import csv
from pathlib import Path

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "config.py").exists())))
import config


def load_input(input_path: Path) -> list[dict]:
    """Load chatbot responses from JSON or CSV."""
    if input_path.suffix == ".json":
        return json.load(open(input_path, encoding="utf-8"))
    rows = []
    with open(input_path, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            contexts = row.get("contexts", "[]")
            try:
                contexts = json.loads(contexts)
            except json.JSONDecodeError:
                contexts = [c.strip() for c in contexts.split("\n\n") if c.strip()]
            rows.append({
                "tc_no": row.get("tc_no", ""),
                "question": row["question"].strip(),
                "ground_truth": row.get("ground_truth", "").strip(),
                "answer": row.get("answer", "").strip(),
                "contexts": contexts,
            })
    return rows


def load_ground_truth() -> dict:
    """Ground truth keyed by tc_no. This is the canonical reference - an input file's own
    ground_truth copy is never trusted, so a stale input cannot silently score against an old
    reference."""
    gt = json.load(open(config.get_ground_truth_path(), encoding="utf-8"))
    return {g["tc_no"]: g for g in gt}


def distribution(values: list) -> str:
    if not values:
        return "(no data)"
    s = sorted(values)
    n = len(s)
    pct = lambda p: s[min(n - 1, int(p / 100 * n))]
    return (f"min {s[0]}, p25 {pct(25)}, median {pct(50)}, p75 {pct(75)}, "
            f"p95 {pct(95)}, max {s[-1]}, mean {sum(s)/n:.1f}")


def prepare(run_dir: Path = None) -> Path:
    input_path = config.get_input_path()
    gt_path = config.get_ground_truth_path()
    print(f"  Input:        {input_path}")
    print(f"  Ground truth: {gt_path}")

    data = load_input(input_path)
    gt_map = load_ground_truth()

    prepared, problems = [], []
    for item in data:
        tc = item.get("tc_no") or ""
        gt = gt_map.get(tc)
        if gt is None:
            problems.append(f"{tc or '(no tc_no)'}: not in ground truth {config.GROUND_TRUTH_VERSION}")
            continue
        if not item.get("answer", "").strip():
            problems.append(f"{tc}: empty answer - will be skipped by RAGAS")
        if not item.get("contexts"):
            problems.append(f"{tc}: NO contexts - faithfulness/context_* meaningless")
        row = dict(item)
        # Canonical reference always wins over whatever the input carried.
        row["ground_truth"] = gt["ground_truth"]
        # Background the judge may use but RAGAS must not score against: answer_correctness and
        # context_recall both fall as the reference lengthens, so scoring the full research would
        # measure how much was written, not how well the bot answered.
        row["supporting_detail"] = gt.get("supporting_detail", "")
        row["source_pages"] = gt.get("source_pages", "")
        # Scoring context carried from the ground truth: the tier (read the report tier by tier)
        # and what the correct response does (answer / decline / currency_first). The judge is told
        # the expected behaviour; the scorer marks answer_relevancy not-applicable on 'decline'.
        row["tier"] = gt.get("tier") or "A"
        beh = gt.get("expected_behaviour") or "answer"
        if beh not in config.EXPECTED_BEHAVIOURS:
            problems.append(f"{tc}: unknown expected_behaviour {beh!r} in the ground truth - treated as 'answer'")
            beh = "answer"
        row["expected_behaviour"] = beh
        # v3.7: the language the question is in and the bot was asked to answer in ('en' when unset);
        # the judge is told it. A language variant names the core entry it was made from.
        row["language"] = gt.get("language") or "en"
        if gt.get("derived_from"):
            row["derived_from"] = gt["derived_from"]
        # v3.8 tier K: one turn of a chat window (the capture row brings the thread as `history`)
        for k in ("conversation", "turn", "question_standalone"):
            if gt.get(k) not in (None, ""):
                row[k] = gt[k]
        prepared.append(row)

    missing = sorted(set(gt_map) - {r["tc_no"] for r in prepared})
    if missing:
        problems.append(f"{len(missing)} ground-truth questions have no response: {missing}")

    print(f"\n  Matched {len(prepared)}/{len(gt_map)} ground-truth questions")
    if prepared:
        n_ctx = [len(r["contexts"]) for r in prepared]
        n_chars = [sum(len(c) for c in r["contexts"]) for r in prepared]
        ans = [len(r["answer"]) for r in prepared]
        print(f"  Contexts/question:     {distribution(n_ctx)}")
        print(f"  Context chars/question:{distribution(n_chars)}")
        print(f"  Answer chars:          {distribution(ans)}")
        tiers = sorted({r["tier"] for r in prepared})
        behs = {b: sum(1 for r in prepared if r["expected_behaviour"] == b) for b in config.EXPECTED_BEHAVIOURS}
        print(f"  Tiers present:         {', '.join(tiers)}")
        print(f"  Expected behaviour:    " + ", ".join(f"{k} {v}" for k, v in behs.items() if v))
        langs = {l: sum(1 for r in prepared if r["language"] == l) for l in config.GT_LANGUAGES}
        if any(v for l, v in langs.items() if l != "en"):
            print(f"  Languages:             " + ", ".join(f"{k} {v}" for k, v in langs.items() if v))
        nconv = sum(1 for r in prepared if r.get("conversation"))
        if nconv:
            print(f"  Conversation turns:    {nconv} in {len({r['conversation'] for r in prepared if r.get('conversation')})} windows")
        nb = sum(1 for r in prepared if r.get("brief_contexts"))
        if nb:
            print(f"  Brief-call retrieval differed on {nb} row(s) - kept as brief_contexts for the judge")
        conf = [r["confidence"] for r in prepared if isinstance(r.get("confidence"), (int, float))]
        if conf:
            low = [r["tc_no"] for r in prepared if r.get("low_confidence")]
            print(f"  Bot self-confidence:   mean {sum(conf)/len(conf):.2f}"
                  + (f" | low-confidence rows: {low}" if low else ""))

    if problems:
        print(f"\n  {len(problems)} issue(s):")
        for p in problems:
            print("   -", p)

    if not prepared:
        raise SystemExit("No rows matched the ground truth - nothing to evaluate.")

    if run_dir is None:
        run_dir = config.get_run_dir(force_new=True)
    out = run_dir / "artifacts" / "prepared_dataset.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump(prepared, f, indent=2, ensure_ascii=False)
    print(f"\n  Saved: {out}")
    return out


if __name__ == "__main__":
    print("=" * 60)
    print("STEP 1: Prepare Dataset")
    print("=" * 60)
    prepare()
