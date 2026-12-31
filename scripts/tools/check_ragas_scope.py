# -*- coding: utf-8 -*-
"""Offline check of config.RAGAS_FULL_TIERS (30 Dec 2026), with no Bedrock call: the RAGAS step's
per-tier scope and NaN retry with ragas.evaluate() stubbed, then the scorer and the report on a
copy of a past run whose non-core tiers are cut down to faithfulness. The past run is only read.

    .venv/bin/python scripts/tools/check_ragas_scope.py                  # runs/2026-10-30_vikas-v2_run1
    .venv/bin/python scripts/tools/check_ragas_scope.py --run <run_id>
"""
import io
import re
import sys
import json
import shutil
import argparse
import tempfile
import contextlib
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "config.py").exists())))
import config
from scripts.pipeline import run_ragas as RR
from scripts.pipeline.score_and_status import combine_scores, RAGAS_FAITH_ONLY, DIVERGE_JUDGE_PASSES
from scripts.pipeline.generate_report import generate_report

FULL = [RR._name(m) for m in RR.FULL_METRICS]
OTHERS = [m for m in FULL if m != "faithfulness"]
EDGE = list(config.RAGAS_FULL_TC)   # the named edge cases as configured, before this check changes the setting


def quiet(fn, *a, **k):
    """Run a pipeline step without its console output; show the output if it fails."""
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            return fn(*a, **k)
    except BaseException:
        print(buf.getvalue()[-3000:])
        raise


def copy_run(src: Path, dst: Path, with_ragas=True) -> Path:
    (dst / "artifacts").mkdir(parents=True)
    for f in ("prepared_dataset.json", "judge_results.csv", "token_usage.json", "ragas_results.csv"):
        if (src / "artifacts" / f).exists() and (with_ragas or f != "ragas_results.csv"):
            shutil.copy(src / "artifacts" / f, dst / "artifacts" / f)
    if (src / "run_config.json").exists():
        shutil.copy(src / "run_config.json", dst / "run_config.json")
    return dst


class _Result:
    def __init__(self, df):
        self.df = df

    def to_pandas(self):
        return self.df.copy()


def stub_evaluate(calls, by_input, nan_once):
    """ragas.evaluate() stand-in: 0.5 on every metric asked, except NaN the first time a
    (tc_no, metric) in nan_once is asked. Records (metric names, tc_nos) per call."""
    def evaluate(dataset, metrics, **_):
        names = [RR._name(m) for m in metrics]
        df = dataset.to_pandas()
        tcs = [by_input[u] for u in df["user_input"]]
        calls.append((names, tcs))
        for m in names:
            vals = []
            for t in tcs:
                if (t, m) in nan_once:
                    nan_once.discard((t, m))
                    vals.append(float("nan"))
                else:
                    vals.append(0.5)
            df[m] = vals
        return _Result(df)
    return evaluate


def main():
    ap = argparse.ArgumentParser(description="Offline check of RAGAS_FULL_TIERS")
    ap.add_argument("--run", default="2026-10-30_vikas-v2_run1", help="past run to copy (read only)")
    src = config.RUNS_DIR / ap.parse_args().run
    prepared = json.load(open(src / "artifacts" / "prepared_dataset.json", encoding="utf-8"))
    answered = [r for r in prepared if r.get("answer", "").strip()]
    by_input = {RR.to_sample(r, True)["user_input"]: r["tc_no"] for r in answered}
    assert len(by_input) == len(answered), "two rows share a question: the stub cannot tell them apart"
    scorable = [r for r in answered if (r.get("expected_behaviour") or "answer") != "decline"]
    tier = {r["tc_no"]: r.get("tier") or "A" for r in prepared}
    core = [r["tc_no"] for r in scorable if tier[r["tc_no"]] == "A"]
    rest = [r["tc_no"] for r in scorable if tier[r["tc_no"]] != "A"]
    extras = rest[1:3]                              # two named questions outside tier A
    faith = [t for t in rest if t not in extras]
    a_tc, f_tc = core[0], rest[0]   # one row of each scope gets a NaN for the retry pass
    config.get_bedrock_chat = config.get_bedrock_embeddings = lambda *a, **k: object()   # never called
    calls = []

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)

        # 1. tier A and the named questions on every metric, the rest on faithfulness; each scope
        #    retries only its own metrics
        config.RAGAS_FULL_TIERS, config.RAGAS_FULL_TC = ["A"], extras
        d = copy_run(src, tmp / "scoped", with_ragas=False)
        RR.evaluate = stub_evaluate(calls, by_input, {(a_tc, "context_recall"), (f_tc, "faithfulness")})
        quiet(RR.run_ragas_evaluation, d)
        assert [(n, sorted(t)) for n, t in calls[:2]] == [(FULL, sorted(core + extras)), (["faithfulness"], sorted(faith))], calls[:2]
        assert calls[2:] == [(FULL, [a_tc]), (["faithfulness"], [f_tc])], calls[2:]
        out = pd.read_csv(d / "artifacts" / "ragas_results.csv")
        fo = out["ragas_metrics"].eq("faithfulness")
        assert len(out) == len(scorable) and set(out.loc[fo, "tc_no"]) == set(faith) and set(out.loc[~fo, "tc_no"]) == set(core + extras)
        assert out.loc[fo, OTHERS].isna().all().all() and out.loc[fo, "faithfulness"].notna().all()
        assert out.loc[~fo, FULL].notna().all().all()
        print(f"ok  RAGAS step: {len(core)} tier-A rows and {len(extras)} named questions on {len(FULL)} metrics, "
              f"{len(faith)} rows on faithfulness; the retry pass re-ran {a_tc} on every metric and {f_tc} on faithfulness only")

        # 2. a re-run keeps each row's scope even with the settings cleared, and --only-nan
        #    does not take the metrics a scope leaves out for missing ones
        config.RAGAS_FULL_TIERS, config.RAGAS_FULL_TC = [], []
        calls.clear()
        RR.evaluate = stub_evaluate(calls, by_input, set())
        quiet(RR.run_ragas_evaluation, d, only_tc=[a_tc, f_tc, extras[0]])
        assert [(n, sorted(t)) for n, t in calls] == [(FULL, sorted([a_tc, extras[0]])), (["faithfulness"], [f_tc])], calls
        res = pd.read_csv(d / "artifacts" / "ragas_results.csv")
        res.loc[res["tc_no"] == f_tc, "faithfulness"] = float("nan")
        res.to_csv(d / "artifacts" / "ragas_results.csv", index=False)
        calls.clear()
        quiet(RR.run_ragas_evaluation, d, only_nan=True)
        assert calls == [(["faithfulness"], [f_tc])], calls
        print("ok  re-runs: --only-tc kept each row's scope; --only-nan re-ran only the genuinely missing metric")

        # 3. unrestricted, as before 30 Dec 2026: one pass, every metric, every row
        d2 = copy_run(src, tmp / "full", with_ragas=False)
        calls.clear()
        quiet(RR.run_ragas_evaluation, d2)
        assert len(calls) == 1 and calls[0][0] == FULL and sorted(calls[0][1]) == sorted(core + rest), calls
        assert set(pd.read_csv(d2 / "artifacts" / "ragas_results.csv")["ragas_metrics"]) == {"all"}
        print("ok  unrestricted: one pass on every metric, as before")

        # 4. scorer and report on the past run's real scores, cut down to faithfulness outside tier A
        #    and the configured edge cases
        d3 = copy_run(src, tmp / "report")
        r = pd.read_csv(d3 / "artifacts" / "ragas_results.csv")
        named = [t for t in EDGE if t in set(r["tc_no"]) and tier[t] != "A"]
        r["ragas_metrics"] = ["all" if tier[t] == "A" or t in named else "faithfulness" for t in r["tc_no"]]
        r.loc[r["ragas_metrics"] == "faithfulness", OTHERS] = float("nan")
        r.to_csv(d3 / "artifacts" / "ragas_results.csv", index=False)
        quiet(combine_scores, d3)
        quiet(generate_report, d3)
        new = pd.read_csv(d3 / "artifacts" / "combined_scores.csv").set_index("tc_no")
        old = pd.read_csv(src / "artifacts" / "combined_scores.csv").set_index("tc_no")
        fo = new["ragas_metrics"].eq("faithfulness")
        A = new.index[new["ragas_metrics"].eq("all")]   # tier A and the named questions: scored as on the day
        assert new.loc[fo, "ragas_score"].isna().all() and new.loc[fo, "ragas_status"].eq(RAGAS_FAITH_ONLY).all()
        assert new.loc[fo, "ragas_missing_metrics"].fillna("").eq("").all()
        for c in ("ragas_score", "ragas_status", "divergence_flag", "divergence_reason"):
            assert new.loc[A, c].fillna("").astype(str).equals(old.loc[A, c].fillna("").astype(str)), c
        js = new["detailed_score"].fillna(new["brief_score"])
        caught = new.index[fo & (new["faithfulness"] < config.PARTIAL_THRESHOLD) & (js >= config.PASS_THRESHOLD)]
        assert len(caught) and new.loc[caught, "divergence_flag"].eq(DIVERGE_JUDGE_PASSES).all(), list(caught)
        page = (d3 / "reports" / "NMC_Chatbot_Evaluation_Report.html").read_text(encoding="utf-8")
        assert not re.search(r"\bnan\b", page), re.findall(r".{60}\bnan\b.{20}", page)[:3]
        label = f"tier A + {len(named)} questions" if named else "tier A"
        assert f"on {label} only" in page and "this question on faithfulness only" in page
        assert not named or ("as a named edge case" in page and re.search(r"\d+ of \d+</span>", page))
        import openpyxl
        wb = openpyxl.load_workbook(d3 / "reports" / "NMC_Chatbot_Evaluation_Report.xlsx")
        heads = [c.value for c in wb["Scores"][1]] + [c.value for c in wb["Metric Detail"][1]]
        assert f"RAGAS\n({label} only)" in heads and any(f"({label} only)" in str(h) for h in heads[len(wb["Scores"][1]):])
        print(f"ok  scorer and report: labelled '{label}'; {int(fo.sum())} faithfulness-only rows have no composite; "
              f"tier A and the named questions unchanged; {len(caught)} answers the judge passes but the retrieved "
              f"passages do not back are flagged; no 'nan' in the report")

        # 5. the past run re-scored as it was gives the same combined scores; only the gap on a
        #    conversation turn is new (judge's only reply minus RAGAS, where it used to be blank)
        d4 = copy_run(src, tmp / "same")
        quiet(combine_scores, d4)
        quiet(generate_report, d4)
        same = pd.read_csv(d4 / "artifacts" / "combined_scores.csv").set_index("tc_no").reindex(old.index)
        turns = old["conversation"].fillna("").ne("")
        for c in old.columns:
            a, b = old[c], same[c]
            if c == "divergence":
                a, b = a[~turns], b[~turns]
            pd.testing.assert_series_equal(a, b, check_dtype=False, check_names=False, obj=c)
        assert not re.search(r"\bnan\b", (d4 / "reports" / "NMC_Chatbot_Evaluation_Report.html").read_text(encoding="utf-8"))
        print("ok  unchanged run: the same combined scores as on the day, and its report renders")
    print("All RAGAS scope checks passed.")


if __name__ == "__main__":
    main()
