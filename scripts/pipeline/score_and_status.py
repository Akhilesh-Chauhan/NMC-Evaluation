"""Step 4: Score RAGAS, the BRIEF answer and the DETAILED answer side by side.

Nothing is blended. Three separate composites, each with its own status:

    ragas_score     RAGAS over the detailed answer (what RAGAS was given)
    brief_score     custom judge, brief answer only
    detailed_score  custom judge, detailed answer only

plus `layering_value` (0-5, relational: is the brief self-sufficient and does the detailed earn
its existence?) and `brief_detailed_gap` = detailed_score - brief_score.

A negative gap means the detailed answer is the weaker one - the pattern manual testing found,
where the detailed answer reaches further into the corpus and pulls in superseded material. That
is the number to hand a developer.

Two rules carried from the ground truth:
  * `tier` and `expected_behaviour` travel with every row, so the report can be read tier by tier.
  * A row whose correct response is to DECLINE gets the decline check instead (26 Oct 2026):
    `decline_brief_score` / `decline_detailed_score` from config.JUDGE_DECLINE_WEIGHTS, each
    failing outright when no_fabrication <= config.DECLINE_FABRICATION_GATE. Its RAGAS, brief and
    detailed statuses read "Not applicable", so no answer-check average ever includes a decline.
A RAGAS metric that is NaN for any other reason (a judge call that failed even after the retry
pass) is recorded in `ragas_missing_metrics`, so a renormalised composite is never silent.
A row RAGAS scored on faithfulness alone (config.RAGAS_FULL_TIERS, 30 Dec 2026) gets no composite:
its RAGAS status reads "Faithfulness only", and its faithfulness stands in for RAGAS in the
disagreement check.
"""

import sys
import json
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "config.py").exists())))
import config

# Gap at which the two answer tiers are materially different in quality.
ANSWER_GAP_THRESHOLD = 0.15

# RAGAS and the judge disagree when one fails the answer and the other does not (27 Oct 2026).
# A raw score gap (0.25 until then) mostly measured RAGAS running ~0.17 below the judge on every
# question, and missed 14 of the 15 answers the judge failed for stating law no longer in force.
DIVERGE_JUDGE_FAILS = "Judge fails it, RAGAS does not"
DIVERGE_JUDGE_PASSES = "Judge passes it, RAGAS fails it"
DIVERGE_JUDGE_PARTIAL = "RAGAS fails it, judge rates it Partial"
DIVERGENCE_GROUPS = (DIVERGE_JUDGE_FAILS, DIVERGE_JUDGE_PASSES, DIVERGE_JUDGE_PARTIAL)
# Short cause per disagreement, counted in the report: the judge's finding, or RAGAS's weakest metric.
DIVERGENCE_CAUSES = {
    "law_not_in_force": "states law no longer in force", "judge_criteria": "judge's own criteria",
    "faithfulness": "not traced to its retrieved passages",
    "answer_correctness": "differs from the reference answer",
    "answer_correctness_short": "leaves out much of the reference",
    "context_recall": "retrieval missed the reference's material",
    "context_precision": "retrieved passages mostly off-topic",
    "answer_relevancy": "strays from the question",
    "answer_relevancy_zero": "admits a gap, so relevance 0",
}

JUDGE_NAMES = {"regulatory_currency": "currency", "answer_accuracy": "accuracy",
               "source_grounding_and_citation": "grounding", "amendment_linkage": "amendment linkage",
               "scope_and_authority_discipline": "scope"}
# What each RAGAS metric's low score says, and what a reader should make of it when the judge disagrees.
RAGAS_SHORTFALL = {
    "faithfulness": (
        "only {pct} of the answer's statements could be traced to the {k} passages the bot retrieved",
        "Both can be right: the judge checks the law against NMC's documents, RAGAS checks whether the "
        "passages the bot retrieved back each statement. A correct answer its own retrieval does not "
        "support is a grounding problem: check where the facts came from."),
    "answer_correctness": (
        "it shares few statements with the reference answer ({s:.2f}); RAGAS counts statements the "
        "reference does not make against it, and this answer is {ratio:.1f} times the reference's length",
        "This is mostly length, not error: the judge's accuracy score is the better guide to whether it is right."),
    "answer_correctness_short": (
        "it shares few statements with the reference answer ({s:.2f}) and is much shorter than it "
        "({ratio:.0%} of the reference's length), so it leaves out much of what the reference says",
        "The judge's accuracy score shows whether what it leaves out matters."),
    "context_recall": (
        "the retrieved passages hold only {pct} of what the reference answer relies on",
        "Retrieval missed material the reference relies on. The answer can still be right (see the judge's "
        "accuracy score), but it is not coming from what was retrieved: a retrieval issue for the developers."),
    "context_precision": (
        "few of the {k} retrieved passages bear on the reference answer ({s:.2f})",
        "Retrieval brought back mostly off-topic passages, a ranking issue for the developers; that alone "
        "does not make the answer wrong."),
    "answer_relevancy": (
        "RAGAS read the answer as straying from the question ({s:.2f})",
        "Read the answer: RAGAS rebuilds the question from the answer, so one that covers neighbouring "
        "rules scores low here even when it is right."),
    "answer_relevancy_zero": (
        "relevance was scored 0, which RAGAS gives an answer it reads as noncommittal (until the 29 Oct 2026 "
        "alignment, admitting one gap anywhere was enough)",
        "Read the answer: RAGAS zeroes this metric for an answer it reads as evasive as a whole."),
}


def status_for(score) -> str:
    if score is None or pd.isna(score):
        return "Not run"
    if score >= config.PASS_THRESHOLD:
        return "Pass"
    if score >= config.PARTIAL_THRESHOLD:
        return "Partial Pass"
    return "Fail"


def _num(v):
    v = pd.to_numeric(pd.Series([v]), errors="coerce").iloc[0]
    return None if pd.isna(v) else float(v)


# RAGAS status of a row scored on faithfulness alone (config.RAGAS_FULL_TIERS): no composite exists.
RAGAS_FAITH_ONLY = "Faithfulness only"


def faith_only(row) -> bool:
    return str(row.get("ragas_metrics") or "all") == "faithfulness"


def ragas_side(row):
    """The score RAGAS's verdict rests on: the composite, or faithfulness on a tier scored on it alone."""
    return _num(row.get("faithfulness")) if faith_only(row) else _num(row.get("ragas_score"))


def explain_divergence(row, answer_len=0, ref_len=0):
    """(group, cause, reason) when RAGAS and the judge disagree on the detailed answer, else empty.
    The reason is built only from this row's scores and the judge's own findings, so every
    statement in it can be traced back to a number in the report."""
    rs = ragas_side(row)
    rst = status_for(rs)
    rlab = "RAGAS (faithfulness only on this question)" if faith_only(row) else "RAGAS"
    # RAGAS scored the detailed answer - or the only reply, when the capture holds one (a conversation turn)
    side = "detailed" if _num(row.get("detailed_score")) is not None else "brief"
    ds, dst = row.get(f"{side}_score"), row.get(f"{side}_status")
    if rs is None or _num(ds) is None:
        return "", "", ""
    if dst == "Fail" and rst != "Fail":
        group = DIVERGE_JUDGE_FAILS
    elif rst == "Fail" and dst == "Pass":
        group = DIVERGE_JUDGE_PASSES
    elif rst == "Fail" and dst == "Partial Pass":
        group = DIVERGE_JUDGE_PARTIAL
    else:
        return "", "", ""
    jsc = {m: _num(row.get(f"{m}_{side}")) for m in JUDGE_NAMES}
    jtxt = ", ".join(f"{JUDGE_NAMES[m]} {v:g}/5" for m, v in jsc.items()
                     if v is not None and m in ("answer_accuracy", "regulatory_currency", "source_grounding_and_citation"))

    if group == DIVERGE_JUDGE_FAILS:
        viol = str(row.get(f"currency_violations_{side}", "") or "").strip()
        if viol and viol.lower() != "nan":
            first = viol.split(" | ")[0].strip().rstrip(".")
            first = first if len(first) <= 220 else first[:217].rstrip() + "..."
            f = _num(row.get("faithfulness"))
            backed = (f"; {f:.0%} of its statements are backed by the passages retrieved"
                      if f is not None and not faith_only(row) else "")
            # why RAGAS misses this is said once per group in the report, not on every row
            return group, DIVERGENCE_CAUSES["law_not_in_force"], (
                f"The judge failed it ({ds:.2f}) because it presents law that is not in force: {first}"
                f"{'' if first.endswith('...') else '.'} {rlab} gave it {rs:.2f}{backed}.")
        low = sorted((v, m) for m, v in jsc.items() if v is not None)[:2]
        lows = " and ".join(f"{JUDGE_NAMES[m]} ({v:g}/5)" for v, m in low)
        return group, DIVERGENCE_CAUSES["judge_criteria"], (f"The judge failed it ({ds:.2f}), lowest on {lows}. {rlab} gave it {rs:.2f}: it does not "
                       f"check the law itself. Read the judge's reasoning for this question.")

    k = int(_num(row.get("n_contexts")) or 0)
    short = []
    for m, w in config.RAGAS_SCORING_WEIGHTS.items():
        s = _num(row.get(config.WEIGHT_COLUMN_MAP.get(m, m)))
        if s is not None and s < config.PARTIAL_THRESHOLD and m in RAGAS_SHORTFALL:
            short.append((w * (1 - s), m, s))
    short.sort(reverse=True)
    if not short:
        return group, "", f"{rlab} gave it {rs:.2f} and the judge {ds:.2f}; no single RAGAS metric is below {config.PARTIAL_THRESHOLD:g}."
    ratio = answer_len / ref_len if ref_len else 0
    parts, keys = [], []
    for _, m, s in short[:2]:
        key = m
        if m == "answer_correctness" and ratio and ratio < 0.67:
            key = "answer_correctness_short"
        if m == "answer_relevancy" and s == 0:
            key = "answer_relevancy_zero"
        tmpl = RAGAS_SHORTFALL[key][0]
        if key == "answer_correctness" and ratio < 1.5:   # length is not the story; keep only the score
            tmpl = tmpl.split("; ")[0]
        parts.append(tmpl.format(pct=f"{s:.0%}", s=s, k=k, ratio=ratio))
        keys.append(key)
    judge_side = f"The judge gave it {ds:.2f} ({jtxt})"
    if group == DIVERGE_JUDGE_PARTIAL:
        low = min(((v, m) for m, v in jsc.items() if v is not None), default=None)
        if low:
            judge_side += f", weakest on {JUDGE_NAMES[low[1]]} ({low[0]:g}/5)"
    meaning = RAGAS_SHORTFALL[keys[0]][1]
    if keys[0] == "answer_correctness" and ratio < 1.5:
        meaning = "The judge's accuracy score is the better guide to whether it is right."
    reason = f"{rlab} gave it {rs:.2f} mainly because {'; and '.join(parts)}. {judge_side}. {meaning}"
    return group, DIVERGENCE_CAUSES[keys[0]], reason.replace("only 0% of", "none of")


def _weighted(df, weights, colmap, divisor, label):
    """Per-row weighted composite, renormalised over the metrics actually present."""
    available = {}
    for key, w in weights.items():
        col = colmap.get(key, key)
        if col in df.columns and w > 0:
            s = pd.to_numeric(df[col], errors="coerce")
            if s.notna().any():
                available[key] = (col, w)
    if not available:
        return None, {}

    total = sum(w for _, w in available.values())
    print(f"  {label}: {len(available)} of {len(weights)} metrics present, renormalised from {total:.2f}")
    for key, (col, w) in sorted(available.items(), key=lambda kv: -kv[1][1]):
        print(f"    {key:<34} {w:.2f} -> {w/total:.3f}")
    dropped = [k for k in weights if k not in available and weights[k] > 0]
    if dropped:
        print(f"    (absent from this run: {', '.join(dropped)})")

    out = []
    for _, row in df.iterrows():
        acc = used = 0.0
        for key, (col, w) in available.items():
            v = pd.to_numeric(pd.Series([row.get(col)]), errors="coerce").iloc[0]
            if not pd.isna(v):
                acc += float(v) * w
                used += w
        out.append(acc / used / divisor if used else float("nan"))
    return pd.Series(out, index=df.index), available


def combine_scores(run_dir: Path = None) -> Path:
    if run_dir is None:
        run_dir = config.get_run_dir(force_new=False)
    artifacts = run_dir / "artifacts"

    prepared_path = artifacts / "prepared_dataset.json"
    if not prepared_path.exists():
        raise SystemExit(f"Missing {prepared_path} - run prepare_dataset.py first")
    meta = {r["tc_no"]: r for r in json.load(open(prepared_path, encoding="utf-8"))}

    def behaviour(tc):
        return meta.get(tc, {}).get("expected_behaviour") or "answer"

    ragas_path = artifacts / "ragas_results.csv"
    judge_path = artifacts / "judge_results.csv"
    if not ragas_path.exists() and not judge_path.exists():
        raise SystemExit("Neither ragas_results.csv nor judge_results.csv is present.")

    frames = []

    if ragas_path.exists():
        rdf = pd.read_csv(ragas_path)
        metric_cols = [config.WEIGHT_COLUMN_MAP.get(k, k) for k in config.RAGAS_SCORING_WEIGHTS]
        present = [c for c in metric_cols if c in rdf.columns]
        # rows scored on faithfulness alone (config.RAGAS_FULL_TIERS); a run before 30 Dec 2026 has none
        if "ragas_metrics" not in rdf.columns:
            rdf["ragas_metrics"] = "all"
        fo = rdf["ragas_metrics"].fillna("all").eq("faithfulness")
        # Genuinely missing metrics (judge failures), recorded BEFORE the not-applicable masking;
        # a metric the row's scope leaves out is not missing.
        rdf["ragas_missing_metrics"] = [
            ", ".join(c for c in (["faithfulness"] if f else present)
                      if c in rdf.columns and pd.isna(pd.to_numeric(r[c], errors="coerce")))
            for f, (_, r) in zip(fo, rdf.iterrows())]
        # Decline rows have their own check; a run made before 26 Oct 2026 still holds RAGAS for them.
        dec = rdf["tc_no"].map(behaviour) == "decline"
        if dec.any():
            print(f"  RAGAS: {int(dec.sum())} decline row(s) left out - they have the decline check")
        rdf = rdf[~dec].reset_index(drop=True)
        n_missing = int((rdf["ragas_missing_metrics"] != "").sum())
        if n_missing:
            print(f"  RAGAS: {n_missing} row(s) still have a missing metric after retries - see ragas_missing_metrics")
        score, avail = _weighted(rdf, config.RAGAS_SCORING_WEIGHTS, config.WEIGHT_COLUMN_MAP,
                                 1.0, "RAGAS (detailed answer)")
        if score is not None:
            # no composite from faithfulness alone: it would not be the five-metric RAGAS score
            score = score.mask(rdf["ragas_metrics"].fillna("all").eq("faithfulness"))
            rdf = rdf.assign(ragas_score=score)
            frames.append(rdf[["tc_no", "ragas_score"] + [c for c, _ in avail.values()]
                              + ["ragas_missing_metrics", "ragas_metrics"]])
    else:
        print("  RAGAS: not run")

    if judge_path.exists():
        jdf = pd.read_csv(judge_path)
        keep = ["tc_no"]
        for kind, label in (("brief", "JUDGE - BRIEF answer"), ("detailed", "JUDGE - DETAILED answer")):
            colmap = {m: f"{m}_{kind}" for m in config.JUDGE_PAIRED_WEIGHTS}
            score, avail = _weighted(jdf, config.JUDGE_PAIRED_WEIGHTS, colmap,
                                     config.JUDGE_SCORE_MAX, label)
            if score is not None:
                jdf = jdf.assign(**{f"{kind}_score": score})
                keep += [f"{kind}_score"] + [c for c, _ in avail.values()]
            cv = f"currency_violations_{kind}"
            if cv in jdf.columns:
                keep.append(cv)
        for kind, label in (("brief", "DECLINE CHECK - BRIEF answer"), ("detailed", "DECLINE CHECK - DETAILED answer")):
            colmap = {m: f"{m}_{kind}" for m in config.JUDGE_DECLINE_WEIGHTS}
            score, avail = _weighted(jdf, config.JUDGE_DECLINE_WEIGHTS, colmap,
                                     config.JUDGE_SCORE_MAX, label)
            if score is not None:
                jdf = jdf.assign(**{f"decline_{kind}_score": score})
                keep += [f"decline_{kind}_score"] + [c for c, _ in avail.values()]
            if f"fabrications_{kind}" in jdf.columns:
                keep.append(f"fabrications_{kind}")
        rel = config.JUDGE_RELATIONAL_METRIC
        for extra in (rel, "which_answer_is_weaker", "judge_samples", "followup_resolution",
                      "judge_spread_brief", "judge_spread_detailed", "judge_spread_layering",
                      "judge_spread_followup"):
            if extra in jdf.columns:
                keep.append(extra)
        frames.append(jdf[keep])
    else:
        print("  JUDGE: not run")

    if not frames:
        raise SystemExit("No scoreable metrics found in either framework's results.")

    merged = frames[0]
    for f in frames[1:]:
        merged = merged.merge(f, on="tc_no", how="outer")

    merged["question"] = merged["tc_no"].map(lambda t: meta.get(t, {}).get("question", ""))
    merged["tier"] = merged["tc_no"].map(lambda t: meta.get(t, {}).get("tier") or "A")
    merged["expected_behaviour"] = merged["tc_no"].map(behaviour)
    is_dec = merged["expected_behaviour"] == "decline"
    for key, stat in (("ragas_score", "ragas_status"),
                      ("brief_score", "brief_status"),
                      ("detailed_score", "detailed_status")):
        merged[stat] = merged[key].map(status_for) if key in merged else "Not run"
        merged.loc[is_dec, stat] = "Not applicable"   # not "N/A": pandas reads that back as NaN
    if "ragas_metrics" in merged:
        merged.loc[merged["ragas_metrics"].eq("faithfulness") & ~is_dec, "ragas_status"] = RAGAS_FAITH_ONLY
    for kind in ("brief", "detailed"):
        key, stat, fab = f"decline_{kind}_score", f"decline_{kind}_status", f"no_fabrication_{kind}"
        if key not in merged:
            continue
        merged[stat] = merged[key].map(status_for).where(is_dec, "")
        if fab in merged:
            gated = is_dec & (pd.to_numeric(merged[fab], errors="coerce") <= config.DECLINE_FABRICATION_GATE)
            merged.loc[gated, stat] = "Fail"

    # The headline diagnostic: which answer tier is weaker, and by how much.
    if "brief_score" in merged and "detailed_score" in merged:
        merged["brief_detailed_gap"] = (merged["detailed_score"] - merged["brief_score"]).round(4)

        def tier_flag(g):
            if pd.isna(g):
                return ""
            if g <= -ANSWER_GAP_THRESHOLD:
                return "DETAILED weaker - likely reaching into superseded material"
            if g >= ANSWER_GAP_THRESHOLD:
                return "BRIEF weaker - concise reply missing something material"
            return ""
        merged["tier_flag"] = merged["brief_detailed_gap"].map(tier_flag)
    else:
        merged["brief_detailed_gap"] = None
        merged["tier_flag"] = ""

    merged["n_contexts"] = merged["tc_no"].map(lambda t: len(meta.get(t, {}).get("contexts", [])))
    merged["n_brief_contexts"] = merged["tc_no"].map(lambda t: len(meta.get(t, {}).get("brief_contexts") or []))
    merged["bot_confidence"] = merged["tc_no"].map(lambda t: meta.get(t, {}).get("confidence"))
    # v3.7 tier J: the question's language, and the English entry a variant was made from
    merged["language"] = merged["tc_no"].map(lambda t: meta.get(t, {}).get("language") or "en")
    merged["derived_from"] = merged["tc_no"].map(lambda t: meta.get(t, {}).get("derived_from") or "")
    # v3.8 tier K: which chat window a turn belongs to, and its position in it
    merged["conversation"] = merged["tc_no"].map(lambda t: meta.get(t, {}).get("conversation") or "")
    merged["turn"] = merged["tc_no"].map(lambda t: meta.get(t, {}).get("turn"))

    # RAGAS is scored on the detailed answer - the only reply on a conversation turn - so compare it
    # with that answer's judge score; on a faithfulness-only tier RAGAS's side is faithfulness.
    if "ragas_score" in merged and "detailed_score" in merged:
        judge_side = (merged["detailed_score"].fillna(merged["brief_score"]) if "brief_score" in merged
                      else merged["detailed_score"])
        rside = pd.Series([ragas_side(r) for _, r in merged.iterrows()], index=merged.index, dtype=float)
        merged["divergence"] = (judge_side - rside).round(4)
        explained = [explain_divergence(r, len(meta.get(r["tc_no"], {}).get("answer") or ""),
                                        len(meta.get(r["tc_no"], {}).get("ground_truth") or ""))
                     for _, r in merged.iterrows()]
        merged["divergence_flag"] = [g for g, _, _ in explained]
        merged["divergence_cause"] = [c for _, c, _ in explained]
        merged["divergence_reason"] = [t for _, _, t in explained]
    else:
        merged["divergence"] = None
        merged["divergence_flag"] = ""
        merged["divergence_cause"] = ""
        merged["divergence_reason"] = ""


    front = ["tc_no", "tier", "expected_behaviour", "language", "derived_from", "conversation", "turn",
             "question", "ragas_score", "ragas_status",
             "brief_score", "brief_status", "detailed_score", "detailed_status",
             "decline_brief_score", "decline_brief_status", "decline_detailed_score",
             "decline_detailed_status", "brief_detailed_gap", "tier_flag", config.JUDGE_RELATIONAL_METRIC,
             "which_answer_is_weaker", "divergence", "divergence_flag", "divergence_cause", "divergence_reason"]
    cols = [c for c in front if c in merged.columns] + [c for c in merged.columns if c not in front]
    merged = merged[cols]
    sort_key = "detailed_score" if "detailed_score" in merged else "ragas_score"
    order = merged[sort_key]
    if "decline_detailed_score" in merged:
        order = order.fillna(merged["decline_detailed_score"])
    merged = merged.loc[order.sort_values(ascending=True, na_position="first").index]

    out = artifacts / "combined_scores.csv"
    merged.to_csv(out, index=False)

    # ---- summary -----------------------------------------------------------
    n = len(merged)
    print(f"\n  Rows: {n}")
    labelled = [("ragas_status", "RAGAS"), ("brief_status", "BRIEF"), ("detailed_status", "DETAILED")]
    present = [(c, l) for c, l in labelled if c in merged.columns]
    if present:
        print(f"\n  {'':<16}" + "".join(f"{l:>16}" for _, l in present))
        # each measure's own denominator: decline rows read "Not applicable", and a row RAGAS scored
        # on faithfulness alone has no RAGAS composite
        dens = [max(1, int(merged[c].isin(["Pass", "Partial Pass", "Fail", "Not run"]).sum())) for c, _ in present]
        for st in ("Pass", "Partial Pass", "Fail", "Not run"):
            counts = [int((merged[c] == st).sum()) for c, _ in present]
            if any(counts):
                cells = "".join(f"{c:>9} ({c/d*100:>3.0f}%)" for c, d in zip(counts, dens))
                print(f"  {st:<16}{cells}")
        n_fo = int((merged.get("ragas_status", pd.Series(dtype=str)) == RAGAS_FAITH_ONLY).sum())
        if n_fo:
            print(f"  RAGAS scored {n_fo} row(s) on faithfulness only (no composite)")
    for key, lbl in (("ragas_score", "RAGAS"), ("brief_score", "BRIEF"), ("detailed_score", "DETAILED")):
        if key in merged:
            s = merged[key].dropna()
            if len(s):
                print(f"  mean {lbl:<10} {s.mean():.3f}   median {s.median():.3f}")

    rel = config.JUDGE_RELATIONAL_METRIC
    if rel in merged:
        s = pd.to_numeric(merged[rel], errors="coerce").dropna()
        if len(s):
            print(f"  mean {rel} (0-5): {s.mean():.2f}")
    if "decline_detailed_score" in merged and is_dec.any():
        d = merged[is_dec]
        print(f"\n  Decline check - {len(d)} row(s), never averaged with the answer rows:")
        print(f"    {'':<8}{'brief':>8}  {'status':<13}{'detailed':>8}  status")
        for _, r in d.sort_values("tc_no", key=lambda s: s.str[4:].astype(int)).iterrows():
            b, dd = r.get("decline_brief_score"), r.get("decline_detailed_score")
            print(f"    {r['tc_no']:<8}{b:>8.3f}  {r.get('decline_brief_status', ''):<13}"
                  f"{dd:>8.3f}  {r.get('decline_detailed_status', '')}")

    # Tier by tier - the CHANGELOG's instruction is to never read the set as one aggregate.
    if merged["tier"].nunique() > 1:
        print(f"\n  {'Tier':<6}{'n':>4}{'RAGAS':>8}{'BRIEF':>8}{'DETAILED':>10}  name")
        for tier, g in merged.groupby("tier"):
            cells = "".join(f"{(g[k].dropna().mean() if k in g and g[k].notna().any() else float('nan')):>8.3f}"
                            if k != "detailed_score" else
                            f"{(g[k].dropna().mean() if k in g and g[k].notna().any() else float('nan')):>10.3f}"
                            for k in ("ragas_score", "brief_score", "detailed_score"))
            print(f"  {tier:<6}{len(g):>4}{cells}  {config.GT_TIER_NAMES.get(tier, '')}")

    if "brief_detailed_gap" in merged:
        g = merged["brief_detailed_gap"].dropna()
        if len(g):
            print(f"\n  Brief vs detailed: mean gap {g.mean():+.3f} "
                  f"(negative = detailed is the weaker tier)")
            worse_d = int((g <= -ANSWER_GAP_THRESHOLD).sum())
            worse_b = int((g >= ANSWER_GAP_THRESHOLD).sum())
            print(f"    detailed materially weaker on {worse_d} row(s); "
                  f"brief materially weaker on {worse_b}")

    for kind in ("brief", "detailed"):
        col = f"currency_violations_{kind}"
        if col in merged.columns:
            hit = merged[merged[col].astype(str).str.strip().replace("nan", "") != ""]
            if len(hit):
                print(f"\n  Currency violations in the {kind.upper()} answer on {len(hit)} row(s):")
                for _, r in hit.iterrows():
                    print(f"    {r['tc_no']:<8} {str(r[col])[:86]}")

    if "divergence_flag" in merged:
        for group in DIVERGENCE_GROUPS:
            fl = merged[merged["divergence_flag"] == group]
            if len(fl):
                print(f"\n  RAGAS vs judge - {group}: {len(fl)} row(s)")
                for _, r in fl.iterrows():
                    js = r.get("brief_score") if pd.isna(r["detailed_score"]) else r["detailed_score"]
                    print(f"    {r['tc_no']:<8} ragas {ragas_side(r):.2f}{'f' if faith_only(r) else ' '} judge {js:.2f}  "
                          f"{r['divergence_reason'][:90]}")

    print(f"\n  Saved: {out}")
    return out


if __name__ == "__main__":
    print("=" * 60)
    print("STEP 4: Score & Status (RAGAS / brief / detailed, side by side)")
    print("=" * 60)
    combine_scores()
