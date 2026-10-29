"""Step 2: Run RAGAS over prepared_dataset.json -> ragas_results.csv.

Judge LLM and embeddings both run on AWS Bedrock. Two modes:

  full (default)  faithfulness, answer_relevancy, context_precision, context_recall,
                  answer_correctness. Valid only because input/ground_truth/* holds complete
                  synthesized reference answers.
  reference_free  faithfulness, answer_relevancy, reference-free context_precision. Use when
                  the references are terse citation pointers rather than real answers.

Rows whose expected behaviour is DECLINE are not sent to RAGAS: they have their own check in the
judge (see JUDGE_DECLINE_WEIGHTS in config.py for why no RAGAS metric applies to a decline).
"""

import sys
import json
import asyncio
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "config.py").exists())))
import config
from scripts.common import token_usage as TU

from ragas import evaluate, EvaluationDataset
from ragas.llms import LangchainLLMWrapper
from ragas.embeddings import LangchainEmbeddingsWrapper
from ragas.run_config import RunConfig
from ragas.metrics import (
    faithfulness,
    context_precision,
    context_recall,
    AnswerRelevancy,
    AnswerCorrectness,
)
from ragas.metrics import LLMContextPrecisionWithoutReference
from ragas.metrics._answer_relevance import ResponseRelevanceInput, ResponseRelevanceOutput

# --- Two metrics aligned to this chatbot (29 Oct 2026; FRAMEWORK_REFERENCE "Aligned to this chatbot") --
# answer_relevancy: the library scores 0 when ANY of its generated samples calls the answer
# "noncommittal", and its definition ("evasive, vague, or ambiguous") caught an answer that admits
# one specific gap while answering the rest - which this bot does by design (BRD FR-KRC-005: no
# unsourced facts). Only an answer that evades the question as a whole is noncommittal here.
NONCOMMITTAL_INSTRUCTION = (
    "Generate a question for the given answer and identify if the answer is noncommittal. Give "
    "noncommittal as 1 if the answer is noncommittal and 0 if it is committal. A noncommittal answer "
    "evades the question as a whole: it refuses, says it does not know, or gives nothing the asker "
    "could act on (for example \"I don't know\" or \"I'm not sure\"). An answer that substantively "
    "answers the question and, in passing, says that one particular detail is not available in its "
    "sources is COMMITTAL (0)."
)
answer_relevancy = AnswerRelevancy()
answer_relevancy.question_generation.instruction = NONCOMMITTAL_INSTRUCTION
answer_relevancy.question_generation.examples = answer_relevancy.question_generation.examples + [(
    ResponseRelevanceInput(response=(
        "Under Regulation 4.1 of the Postgraduate Medical Education Regulations, 2023, admission to "
        "postgraduate courses is through NEET-PG, with counselling by the designated authority. The "
        "exact counselling schedule for the 2026-27 session is not available in the retrieved notices.")),
    ResponseRelevanceOutput(question="How is admission to postgraduate medical courses made?", noncommittal=0),
)]
# answer_correctness: F-beta over the answer's statements; see config.RAGAS_CORRECTNESS_BETA.
answer_correctness = AnswerCorrectness(beta=config.RAGAS_CORRECTNESS_BETA)

FULL_METRICS = [faithfulness, answer_relevancy, context_precision,
                context_recall, answer_correctness]
NOREF_METRICS = [faithfulness, answer_relevancy, LLMContextPrecisionWithoutReference()]

META_COLS = ("tc_no", "user_input", "response", "reference", "retrieved_contexts")


class _NoTemperature(LangchainLLMWrapper):
    """RAGAS sets the chat model's temperature before every call (0.3 for n>1, else 1e-8); models
    that reject temperature (config.LLM_TAKES_TEMPERATURE false) get None, so none is sent."""
    def get_temperature(self, n: int):
        return None


def to_sample(row: dict, with_reference: bool) -> dict:
    s = {
        # a conversation turn is scored against what the follow-up means in context, not its wording
        "user_input": row.get("question_standalone") or row["question"],
        "response": row["answer"],
        "retrieved_contexts": row.get("contexts") or [],
    }
    if with_reference:
        s["reference"] = row["ground_truth"]
    return s


def run_ragas_evaluation(run_dir: Path = None, only_nan: bool = False, only_tc=None) -> Path:
    """Score every prepared row. With only_nan=True, re-evaluate just the rows whose existing
    ragas_results.csv still has a missing metric and merge the recovered values in - the way to
    repair a run without re-spending the calls that already succeeded. With only_tc, re-evaluate
    exactly those rows (for example after the reference they are scored against changed) and
    REPLACE their metrics in the existing results."""
    if run_dir is None:
        run_dir = config.get_run_dir(force_new=False)
    prepared_path = run_dir / "artifacts" / "prepared_dataset.json"
    if not prepared_path.exists():
        raise SystemExit(f"Missing {prepared_path} - run prepare_dataset.py first")

    rows = json.load(open(prepared_path, encoding="utf-8"))
    declines = [r["tc_no"] for r in rows if (r.get("expected_behaviour") or "answer") == "decline"]
    scorable = [r for r in rows if r.get("answer", "").strip() and r["tc_no"] not in declines]
    out = run_dir / "artifacts" / "ragas_results.csv"
    existing = None
    replace_rows = False
    if only_tc:
        if not out.exists():
            raise SystemExit(f"--only-tc needs an existing {out}")
        existing = pd.read_csv(out)
        scorable = [r for r in scorable if r["tc_no"] in set(only_tc)]
        replace_rows = True
        print(f"  Re-evaluating only {len(scorable)} row(s) and replacing their metrics: {sorted(only_tc)}")
        if not scorable:
            raise SystemExit("none of the requested tc_no are in the prepared dataset")
    elif only_nan:
        if not out.exists():
            raise SystemExit(f"--only-nan needs an existing {out}")
        existing = pd.read_csv(out)
        want = [c for c in ("faithfulness", "answer_relevancy", "context_precision", "context_recall",
                            "answer_correctness") if c in existing.columns]
        nan_tcs = set(existing.loc[existing[want].isna().any(axis=1), "tc_no"])
        scorable = [r for r in scorable if r["tc_no"] in nan_tcs]
        print(f"  Re-evaluating only the {len(scorable)} row(s) with a missing metric: {sorted(nan_tcs)}")
        if not scorable:
            print("  nothing to recover")
            return out
    skipped = [r["tc_no"] for r in rows if not r.get("answer", "").strip()]
    if skipped:
        print(f"  Skipping {len(skipped)} rows with no answer: {skipped}")
    if declines:
        print(f"  Not scored by RAGAS - {len(declines)} decline row(s), judged by the decline check: {declines}")
    if not scorable:
        raise SystemExit("No rows have an answer.")

    mode = config.RAGAS_MODE
    with_reference = mode == "full"
    metrics = FULL_METRICS if with_reference else NOREF_METRICS
    no_ref = [r["tc_no"] for r in scorable if not r.get("ground_truth", "").strip()]
    if with_reference and no_ref:
        print(f"  WARNING: {len(no_ref)} rows have an empty reference in full mode "
              f"(their reference metrics will be NaN): {no_ref}")

    print(f"  Mode:        {mode}")
    print(f"  Rows:        {len(scorable)}")
    print(f"  Metrics:     {', '.join(getattr(m, 'name', type(m).__name__) for m in metrics)}")
    print(f"  Judge:       {config.BEDROCK_JUDGE_MODEL_ID}")
    print(f"  Embeddings:  {config.BEDROCK_EMBED_MODEL_ID}")
    print(f"  Max workers: {config.RAGAS_MAX_WORKERS}")

    llm = (LangchainLLMWrapper if config.LLM_TAKES_TEMPERATURE else _NoTemperature)(config.get_bedrock_chat())
    emb = LangchainEmbeddingsWrapper(config.get_bedrock_embeddings())
    ds = EvaluationDataset.from_list([to_sample(r, with_reference) for r in scorable])

    print(f"  Timeout:     {config.RAGAS_TIMEOUT}s per metric call")
    # The Bedrock chat model is synchronous, so each RAGAS call runs on the event loop's default
    # thread pool - min(32, CPUs + 4), i.e. 12 on an 8-core laptop - whatever max_workers says.
    # ragas applies nest_asyncio, so evaluate() runs on this loop and uses this pool.
    asyncio.get_event_loop().set_default_executor(ThreadPoolExecutor(max_workers=config.RAGAS_MAX_WORKERS))
    meter = TU.Meter()
    result = evaluate(
        dataset=ds,
        metrics=metrics,
        llm=llm,
        embeddings=emb,
        run_config=RunConfig(max_workers=config.RAGAS_MAX_WORKERS, timeout=config.RAGAS_TIMEOUT,
                             max_retries=10),
        token_usage_parser=meter.ragas_parser,
    )
    TU.record(run_dir, "ragas", meter, config.BEDROCK_JUDGE_MODEL_ID, rows=len(scorable),
              mode="selected rows" if only_tc else "missing metrics only" if only_nan else "all rows")
    df = result.to_pandas()
    df.insert(0, "tc_no", [r["tc_no"] for r in scorable])

    # Normalise the reference-free context-precision column onto one stable name so the
    # scorer and reports do not have to know which mode produced the run.
    def _norm_cols(d):
        for col in list(d.columns):
            if col.startswith("llm_context_precision_without_reference"):
                d = d.rename(columns={col: "context_precision"})
        return d
    df = _norm_cols(df)

    # A NaN metric is a throttled or truncated judge call, not a verdict. Re-run only the rows
    # that have one, up to RAGAS_NAN_RETRIES times, and keep whatever each pass recovers.
    metric_names = [getattr(m, "name", type(m).__name__) for m in metrics]
    metric_names = [("context_precision" if n.startswith("llm_context_precision") else n) for n in metric_names]
    by_tc = {r["tc_no"]: r for r in scorable}
    for attempt in range(1, config.RAGAS_NAN_RETRIES + 1):
        present_metrics = [m for m in metric_names if m in df.columns]
        nan_mask = df[present_metrics].isna().any(axis=1)
        if not nan_mask.any():
            break
        todo = list(df.loc[nan_mask, "tc_no"])
        print(f"\n  NaN retry {attempt}/{config.RAGAS_NAN_RETRIES}: {len(todo)} row(s) with a missing metric: {todo}")
        ds2 = EvaluationDataset.from_list([to_sample(by_tc[t], with_reference) for t in todo])
        retry_meter = TU.Meter()
        try:
            res2 = evaluate(dataset=ds2, metrics=metrics, llm=llm, embeddings=emb,
                            run_config=RunConfig(max_workers=max(1, config.RAGAS_MAX_WORKERS // 2),
                                                 timeout=config.RAGAS_TIMEOUT * 2, max_retries=10),
                            token_usage_parser=retry_meter.ragas_parser)
        except Exception as e:
            print(f"  retry pass failed: {type(e).__name__}: {str(e)[:120]}")
            continue
        finally:
            TU.record(run_dir, "ragas", retry_meter, config.BEDROCK_JUDGE_MODEL_ID, rows=len(todo),
                      mode=f"NaN retry {attempt}")
        d2 = _norm_cols(res2.to_pandas())
        d2.insert(0, "tc_no", todo)
        recovered = 0
        for _, r2 in d2.iterrows():
            i = df.index[df["tc_no"] == r2["tc_no"]][0]
            for m in present_metrics:
                if pd.isna(df.at[i, m]) and m in d2.columns and not pd.isna(r2[m]):
                    df.at[i, m] = r2[m]
                    recovered += 1
        print(f"  recovered {recovered} metric value(s)")
    still = [m for m in metric_names if m in df.columns and df[m].isna().any()]
    if still:
        print(f"  WARNING: NaN metrics remain after retries in: {still} - the scorer will renormalise "
              f"those rows and the report flags them")

    if existing is not None:
        # merge into the full results: recovered values fill gaps; a targeted re-run replaces rows
        changed = 0
        for _, r2 in df.iterrows():
            idx = existing.index[existing["tc_no"] == r2["tc_no"]]
            if not len(idx):
                existing = pd.concat([existing, pd.DataFrame([r2])], ignore_index=True)
                changed += 1
                continue
            i = idx[0]
            for m in metric_names:
                if m not in existing.columns or m not in df.columns:
                    continue
                if replace_rows or (pd.isna(existing.at[i, m]) and not pd.isna(r2[m])):
                    existing.at[i, m] = r2[m]
                    changed += 1
            if replace_rows:
                for c in ("reference", "response", "retrieved_contexts", "user_input"):
                    if c in existing.columns and c in df.columns:
                        existing.at[i, c] = r2[c]
        print(f"  merged {changed} metric value(s) into the existing results")
        df = existing

    df.to_csv(out, index=False)
    print(f"\n  Saved: {out}")

    metric_cols = [c for c in df.columns if c not in META_COLS]
    print("\n  Mean scores:")
    for m in metric_cols:
        series = pd.to_numeric(df[m], errors="coerce").dropna()
        nan_n = len(df) - len(series)
        flag = f"  ({nan_n} NaN)" if nan_n else ""
        print(f"    {m:<28} {series.mean():.3f}{flag}" if len(series)
              else f"    {m:<28} all NaN")
    print(f"\n  This step: {meter.calls:,} RAGAS LLM calls, {meter.input_tokens:,} input + "
          f"{meter.output_tokens:,} output tokens (NaN retries listed separately below)")
    print("\n".join(TU.summary_lines(TU.load(run_dir))))
    return out


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Step 2: RAGAS")
    ap.add_argument("--only-nan", action="store_true",
                    help="re-evaluate only rows whose ragas_results.csv still has a missing metric, and merge")
    ap.add_argument("--only-tc", nargs="*", default=None,
                    help="re-evaluate exactly these tc_no and replace their rows in ragas_results.csv")
    ap.add_argument("--run-dir", default=None, help="run directory (default: latest for this input version)")
    args = ap.parse_args()
    print("=" * 60)
    print("STEP 2: Run RAGAS Evaluation" + (" (recover missing metrics)" if args.only_nan else "")
          + (" (selected rows)" if args.only_tc else ""))
    print("=" * 60)
    run_ragas_evaluation(Path(args.run_dir) if args.run_dir else None, only_nan=args.only_nan,
                         only_tc=args.only_tc)
