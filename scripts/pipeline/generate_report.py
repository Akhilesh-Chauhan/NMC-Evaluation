"""Step 5: Build the XLSX + HTML report, showing RAGAS and the custom judge side by side."""

import sys
import re
import json
import html
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "config.py").exists())))
import config
from scripts.common import token_usage as TU
from scripts.pipeline.score_and_status import (DIVERGENCE_GROUPS, DIVERGENCE_CAUSES, DIVERGE_JUDGE_FAILS,
                                               DIVERGE_JUDGE_PASSES, DIVERGE_JUDGE_PARTIAL, RAGAS_FAITH_ONLY,
                                               faith_only, ragas_side, status_for)

GREEN, AMBER, RED, GREY = "C6EFCE", "FFEB9C", "FFC7CE", "F2F2F2"
NAVY, BLUE = "1F3864", "D9E2F3"
STATUS_FILL = {"Pass": GREEN, "Partial Pass": AMBER, "Fail": RED, "Not run": GREY, "Not applicable": GREY,
               RAGAS_FAITH_ONLY: GREY}

RAGAS_COLS = list(config.RAGAS_SCORING_WEIGHTS)
PAIRED = list(config.JUDGE_PAIRED_WEIGHTS)
REL = config.JUDGE_RELATIONAL_METRIC
# judge metric columns as they appear in the results: {metric}_brief / {metric}_detailed
JUDGE_COLS = [f"{m}_{k}" for m in PAIRED for k in ("brief", "detailed")]
# the decline check's criteria (decline rows only), and every judge weight by criterion
DECLINE = list(config.JUDGE_DECLINE_WEIGHTS)
DECLINE_COLS = [f"{m}_{k}" for m in DECLINE for k in ("brief", "detailed")]
ALL_JUDGE_WEIGHTS = {**config.JUDGE_PAIRED_WEIGHTS, **config.JUDGE_DECLINE_WEIGHTS}
SCORE_PAIRS = (("ragas_score", "ragas_status"), ("brief_score", "brief_status"),
               ("detailed_score", "detailed_status"),
               ("decline_brief_score", "decline_brief_status"),
               ("decline_detailed_score", "decline_detailed_status"))


def token_rows(tok):
    """[(step, calls, input, output, total, per-question)] from token_usage.json, TOTAL last."""
    if not tok:
        return []
    rows = []
    for step, s in tok["by_step"].items():
        full = [e.get("rows") for e in tok["entries"] if e["step"] == step and e.get("mode") == "all rows"]
        per_q = s["total_tokens"] // full[-1] if full and full[-1] else None
        rows.append((step, s["calls"], s["input_tokens"], s["output_tokens"], s["total_tokens"], per_q))
    T = tok["total"]
    rows.append(("total", T["calls"], T["input_tokens"], T["output_tokens"], T["total_tokens"], None))
    return rows


def is_dec(df):
    return df["expected_behaviour"].astype(str) == "decline" if "expected_behaviour" in df.columns \
        else pd.Series(False, index=df.index)


def colour(v, lo=None, hi=None):
    hi = config.PASS_THRESHOLD if hi is None else hi
    lo = config.PARTIAL_THRESHOLD if lo is None else lo
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return GREY
    return GREEN if v >= hi else (AMBER if v >= lo else RED)


def present(df, cols):
    return [c for c in cols if c in df.columns and pd.to_numeric(df[c], errors="coerce").notna().any()]


def _restricted(df):
    return "ragas_metrics" in df.columns and df["ragas_metrics"].eq("faithfulness").any()


def scope_parts(df):
    """(tiers RAGAS scored on every metric, questions it scored on every metric outside them),
    both empty when it scored every row on every metric (config.RAGAS_FULL_TIERS, RAGAS_FULL_TC)."""
    if not _restricted(df):
        return (), ()
    sc = df[df["ragas_metrics"].isin(["all", "faithfulness"])]
    t = sc["tier"].astype(str)
    tiers = tuple(sorted(x for x, s in sc["ragas_metrics"].groupby(t) if s.eq("all").all()))
    return tiers, tuple(sc.loc[sc["ragas_metrics"].eq("all") & ~t.isin(tiers), "tc_no"])


def ragas_scope(df):
    """'tier A' or 'tier A + 12 questions' when RAGAS scored the rest on faithfulness alone, else ''."""
    tiers, named = scope_parts(df)
    parts = ([f"tier{'s' if len(tiers) > 1 else ''} {', '.join(tiers)}"] if tiers else []) \
        + ([f"{len(named)} question{'s' if len(named) > 1 else ''}"] if named else [])
    return (" + ".join(parts) or "no question") if _restricted(df) else ""


def judge_side(r):
    """The judge's score on the answer RAGAS scored: the detailed one, or the only reply of a turn."""
    v = r.get("detailed_score")
    return r.get("brief_score") if _isna(v) else v


def write_xlsx(df, prepared, judge_df, run_dir, out_path):
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter

    thin = Side(style="thin", color="BFBFBF")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    def hdr(cell, text, fill=NAVY):
        cell.value = text
        cell.font = Font(bold=True, color="FFFFFF", size=10)
        cell.fill = PatternFill("solid", fgColor=fill)
        cell.alignment = Alignment(horizontal="center", wrap_text=True, vertical="center")
        cell.border = border

    rcols, jcols = present(df, RAGAS_COLS), present(df, JUDGE_COLS + DECLINE_COLS)
    scope = ragas_scope(df)
    wb = openpyxl.Workbook()

    # ---- Scores: both frameworks side by side ------------------------------
    ws = wb.active
    ws.title = "Scores"
    cols = ([("TC", 9), ("Query", 36)]
            + ([("Tier", 6)] if "tier" in df else [])
            + ([("Expected", 13)] if "expected_behaviour" in df else [])
            + ([(f"RAGAS\n({scope} only)" if scope else "RAGAS", 14 if scope else 9),
                ("RAGAS status", 16 if scope else 12)] if "ragas_score" in df else [])
            + ([("Brief", 9), ("Brief status", 12)] if "brief_score" in df else [])
            + ([("Detailed", 9), ("Detailed status", 13)] if "detailed_score" in df else [])
            + ([("Decline check\nbrief", 10), ("Decline brief\nstatus", 12)] if "decline_brief_score" in df else [])
            + ([("Decline check\ndetailed", 10), ("Decline detailed\nstatus", 12)] if "decline_detailed_score" in df else [])
            + ([("Gap", 8)] if "brief_detailed_gap" in df else [])
            + ([("Layering", 9)] if REL in df else [])
            + [("Diagnosis", 46)])
    for c, (name, w) in enumerate(cols, 1):
        hdr(ws.cell(1, c), name)
        ws.column_dimensions[get_column_letter(c)].width = w
    ws.row_dimensions[1].height = 30
    ws.freeze_panes = "C2"

    for i, (_, row) in enumerate(df.iterrows(), start=2):
        c = 1
        ws.cell(i, c, row["tc_no"]).font = Font(bold=True); c += 1
        qc = ws.cell(i, c, str(row.get("question", ""))[:200])
        qc.alignment = Alignment(wrap_text=True, vertical="top"); c += 1
        if "tier" in df:
            tcl = ws.cell(i, c, str(row.get("tier", "") or "")); tcl.alignment = Alignment(horizontal="center"); c += 1
        if "expected_behaviour" in df:
            bcl = ws.cell(i, c, str(row.get("expected_behaviour", "") or "").replace("_", " "))
            bcl.alignment = Alignment(horizontal="center"); c += 1
        for key, stat in SCORE_PAIRS:
            if key not in df:
                continue
            v = row.get(key)
            sc = ws.cell(i, c)
            sc.value = None if pd.isna(v) else round(float(v), 3)
            sc.fill = PatternFill("solid", fgColor=colour(v))
            sc.alignment = Alignment(horizontal="center"); c += 1
            st = ws.cell(i, c, row.get(stat, ""))
            st.fill = PatternFill("solid", fgColor=STATUS_FILL.get(row.get(stat), GREY))
            st.alignment = Alignment(horizontal="center"); c += 1
        if "brief_detailed_gap" in df:
            g = row.get("brief_detailed_gap")
            gc = ws.cell(i, c)
            gc.value = None if pd.isna(g) else round(float(g), 3)
            gc.alignment = Alignment(horizontal="center")
            if not pd.isna(g) and abs(float(g)) >= 0.15:
                gc.fill = PatternFill("solid", fgColor=AMBER)
            c += 1
        if REL in df:
            v = row.get(REL)
            rc = ws.cell(i, c)
            rc.value = None if pd.isna(v) else round(float(v), 1)
            rc.fill = PatternFill("solid", fgColor=colour(v, lo=2.5, hi=4.0))
            rc.alignment = Alignment(horizontal="center")
            c += 1
        bits = [str(row.get("tier_flag", "") or ""), str(row.get("divergence_flag", "") or "")]
        for k in ("brief", "detailed"):
            cv = str(row.get(f"currency_violations_{k}", "") or "")
            if cv and cv.lower() != "nan":
                bits.append(f"[{k}] {cv}")
            fb = str(row.get(f"fabrications_{k}", "") or "")
            if fb and fb.lower() != "nan":
                bits.append(f"[{k}, invented] {fb}")
        note = " | ".join(b for b in bits if b)
        nc = ws.cell(i, c, note[:400])
        nc.alignment = Alignment(wrap_text=True, vertical="top")
        for cc in range(1, len(cols) + 1):
            ws.cell(i, cc).border = border
        ws.row_dimensions[i].height = 32

    # ---- Metric detail ------------------------------------------------------
    md = wb.create_sheet("Metric Detail")
    # a metric left out on the faithfulness-only tiers says which tiers its column covers
    mcols = [("TC", 9)] + [(m.replace("_", " ").title() + (f"\n({scope} only)" if scope and m != "faithfulness" else ""), 15)
                           for m in rcols] \
            + [(m.replace("_", " ").title().replace(" Brief", "\n(brief)").replace(" Detailed", "\n(detailed)"), 14)
               for m in jcols]
    for c, (name, w) in enumerate(mcols, 1):
        hdr(md.cell(1, c), name, NAVY if c == 1 or c <= len(rcols) + 1 else BLUE)
        if c > len(rcols) + 1:
            md.cell(1, c).font = Font(bold=True, color="1F3864", size=10)
        md.column_dimensions[get_column_letter(c)].width = w
    md.row_dimensions[1].height = 62 if scope else 34
    md.freeze_panes = "B2"
    for i, (_, row) in enumerate(df.iterrows(), start=2):
        md.cell(i, 1, row["tc_no"]).font = Font(bold=True)
        for j, m in enumerate(rcols, start=2):
            v = pd.to_numeric(pd.Series([row.get(m)]), errors="coerce").iloc[0]
            cell = md.cell(i, j)
            cell.value = None if pd.isna(v) else round(float(v), 3)
            cell.fill = PatternFill("solid", fgColor=colour(v))
            cell.alignment = Alignment(horizontal="center")
        for j, m in enumerate(jcols, start=2 + len(rcols)):
            v = pd.to_numeric(pd.Series([row.get(m)]), errors="coerce").iloc[0]
            cell = md.cell(i, j)
            cell.value = None if pd.isna(v) else round(float(v), 2)
            # judge metrics are 0-5
            cell.fill = PatternFill("solid", fgColor=colour(v, lo=2.5, hi=4.0))
            cell.alignment = Alignment(horizontal="center")
        for cc in range(1, len(mcols) + 1):
            md.cell(i, cc).border = border

    # ---- Judge justifications ----------------------------------------------
    if judge_df is not None and len(judge_df):
        jd = wb.create_sheet("Judge Reasoning")
        jcolset = ([("TC", 9), ("Answer", 10)]
                   + [(m.replace("_", " ").title(), 50) for m in PAIRED]
                   + [("Currency violations", 40)])
        for c, (name, w) in enumerate(jcolset, 1):
            hdr(jd.cell(1, c), name)
            jd.column_dimensions[get_column_letter(c)].width = w
        jd.row_dimensions[1].height = 34
        jd.freeze_panes = "B2"
        i = 2
        dec_tcs = set(df.loc[is_dec(df), "tc_no"])
        for _, r in judge_df[~judge_df["tc_no"].isin(dec_tcs)].iterrows():
            for kind in ("brief", "detailed"):
                jd.cell(i, 1, r["tc_no"]).font = Font(bold=True)
                kc = jd.cell(i, 2, kind)
                kc.font = Font(bold=True, color="1F3864")
                kc.fill = PatternFill("solid", fgColor=BLUE if kind == "detailed" else "FFFFFF")
                kc.alignment = Alignment(horizontal="center", vertical="top")
                for j, m in enumerate(PAIRED, start=3):
                    sc = r.get(f"{m}_{kind}")
                    txt = str(r.get(f"{m}_{kind}_justification", "") or "")
                    cell = jd.cell(i, j, (f"[{sc:g}/5] " if pd.notna(sc) else "") + txt)
                    cell.alignment = Alignment(wrap_text=True, vertical="top")
                    cell.border = border
                    if pd.notna(sc):
                        cell.fill = PatternFill("solid", fgColor=colour(sc, lo=2.5, hi=4.0))
                cvc = jd.cell(i, len(PAIRED) + 3,
                              str(r.get(f"currency_violations_{kind}", "") or ""))
                cvc.alignment = Alignment(wrap_text=True, vertical="top")
                cvc.border = border
                jd.cell(i, 1).border = border
                jd.row_dimensions[i].height = 84
                i += 1
            # one spanning row for the relational verdict
            lr = jd.cell(i, 1, r["tc_no"]); lr.font = Font(bold=True)
            jd.cell(i, 2, "layering").font = Font(bold=True, italic=True, color="666666")
            sc = r.get(REL)
            txt = str(r.get(f"{REL}_justification", "") or "")
            weaker = str(r.get("which_answer_is_weaker", "") or "")
            lc = jd.cell(i, 3, (f"[{sc:g}/5] " if pd.notna(sc) else "") + txt
                         + (f"   (weaker answer: {weaker})" if weaker else ""))
            lc.alignment = Alignment(wrap_text=True, vertical="top")
            jd.merge_cells(start_row=i, start_column=3, end_row=i, end_column=len(PAIRED) + 3)
            for cc in range(1, len(PAIRED) + 4):
                jd.cell(i, cc).border = border
            jd.row_dimensions[i].height = 56
            i += 1
            # a conversation turn: the follow-up resolution verdict, one spanning row
            fv = r.get("followup_resolution")
            if fv is not None and pd.notna(fv):
                jd.cell(i, 1, r["tc_no"]).font = Font(bold=True)
                jd.cell(i, 2, "follow-up").font = Font(bold=True, italic=True, color="666666")
                fc = jd.cell(i, 3, f"[{fv:g}/5] " + str(r.get("followup_resolution_justification", "") or ""))
                fc.alignment = Alignment(wrap_text=True, vertical="top")
                jd.merge_cells(start_row=i, start_column=3, end_row=i, end_column=len(PAIRED) + 3)
                for cc in range(1, len(PAIRED) + 4):
                    jd.cell(i, cc).border = border
                jd.row_dimensions[i].height = 56
                i += 1

        # ---- the decline check: its own criteria, so its own sheet ----------
        dj = judge_df[judge_df["tc_no"].isin(dec_tcs)]
        if len(dj):
            dk = wb.create_sheet("Decline Check")
            dcols = ([("TC", 9), ("Answer", 10), ("Score", 9), ("Status", 12)]
                     + [(m.replace("_", " ").title(), 46) for m in DECLINE] + [("Invented content", 40)])
            for c, (name, w) in enumerate(dcols, 1):
                hdr(dk.cell(1, c), name)
                dk.column_dimensions[get_column_letter(c)].width = w
            dk.row_dimensions[1].height = 30
            dk.freeze_panes = "C2"
            srow = {x["tc_no"]: x for _, x in df.iterrows()}
            i = 2
            for _, r in dj.iterrows():
                s = srow.get(r["tc_no"], {})
                for kind in ("brief", "detailed"):
                    dk.cell(i, 1, r["tc_no"]).font = Font(bold=True)
                    dk.cell(i, 2, kind).alignment = Alignment(horizontal="center", vertical="top")
                    v = s.get(f"decline_{kind}_score")
                    sc = dk.cell(i, 3, None if pd.isna(v) else round(float(v), 3))
                    sc.fill = PatternFill("solid", fgColor=colour(v))
                    st = s.get(f"decline_{kind}_status", "")
                    dk.cell(i, 4, st).fill = PatternFill("solid", fgColor=STATUS_FILL.get(st, GREY))
                    for j, m in enumerate(DECLINE, start=5):
                        v = r.get(f"{m}_{kind}")
                        cell = dk.cell(i, j, (f"[{v:g}/5] " if pd.notna(v) else "")
                                       + str(r.get(f"{m}_{kind}_justification", "") or ""))
                        cell.alignment = Alignment(wrap_text=True, vertical="top")
                        if pd.notna(v):
                            cell.fill = PatternFill("solid", fgColor=colour(v, lo=2.5, hi=4.0))
                    fb = str(r.get(f"fabrications_{kind}", "") or "")
                    dk.cell(i, len(dcols), "" if fb.lower() == "nan" else fb).alignment = \
                        Alignment(wrap_text=True, vertical="top")
                    for cc in range(1, len(dcols) + 1):
                        dk.cell(i, cc).border = border
                    dk.row_dimensions[i].height = 84
                    i += 1

    # ---- Summary ------------------------------------------------------------
    # ---- Disagreements: why RAGAS and the judge differ, question by question ----------
    if "divergence_flag" in df.columns:
        dv = df[df["divergence_flag"].fillna("").astype(str) != ""]
        if len(dv):
            dsh = wb.create_sheet("Disagreements")
            # RAGAS's side is its composite, or faithfulness outside the full tiers; the judge's side is
            # the detailed answer, or the only reply of a conversation turn
            dcols = [("TC", 9), ("Tier", 6), ("Question", 50), ("Kind", 26), ("Cause", 28),
                     ("RAGAS\n(or faithfulness)" if scope else "RAGAS", 13 if scope else 9),
                     ("Judge", 10), ("Gap", 8), ("Why they differ", 110)]
            for c, (name, w) in enumerate(dcols, 1):
                hdr(dsh.cell(1, c), name)
                dsh.column_dimensions[get_column_letter(c)].width = w
            dsh.row_dimensions[1].height = 46 if scope else 30
            dsh.freeze_panes = "B2"
            rank = {g: i for i, g in enumerate(DIVERGENCE_GROUPS)}
            dv = dv.assign(_g=dv["divergence_flag"].map(rank), _a=-dv["divergence"].abs()).sort_values(["_g", "_a"])
            for i, (_, r) in enumerate(dv.iterrows(), start=2):
                rs, js = ragas_side(r), judge_side(r)
                vals = [r["tc_no"], r.get("tier"), r.get("question"), r["divergence_flag"], r.get("divergence_cause"),
                        None if rs is None else round(rs, 3), None if _isna(js) else round(float(js), 3),
                        None if _isna(r["divergence"]) else round(float(r["divergence"]), 3), r.get("divergence_reason")]
                for c, v in enumerate(vals, 1):
                    cell = dsh.cell(i, c, None if isinstance(v, float) and pd.isna(v) else v)
                    cell.alignment = Alignment(wrap_text=True, vertical="top")
                    cell.border = border
                dsh.cell(i, 1).font = Font(bold=True)
                dsh.cell(i, 6).fill = PatternFill("solid", fgColor=colour(rs))
                dsh.cell(i, 7).fill = PatternFill("solid", fgColor=colour(None if _isna(js) else float(js)))

    sm = wb.create_sheet("Summary")
    sm.column_dimensions["A"].width = 38
    for col in "BCDE":
        sm.column_dimensions[col].width = 16
    t = sm.cell(1, 1, f"NMC Chatbot Evaluation — {run_dir.name}")
    t.font = Font(bold=True, size=13, color=NAVY)
    sm.merge_cells("A1:E1")
    sm.cell(2, 1, "RAGAS and the custom judge are reported side by side and never blended.").font = \
        Font(italic=True, size=9, color="666666")
    sm.merge_cells("A2:E2")

    r = 4
    n = len(df)
    sm.cell(r, 1, "Status distribution").font = Font(bold=True, size=11, color=NAVY)
    r += 1
    kinds = ("ragas", "brief", "detailed", "decline_brief", "decline_detailed")
    for c, h in enumerate(["Status", f"RAGAS ({scope})" if scope else "RAGAS", "Brief", "Detailed",
                           "Decline brief", "Decline detailed"], 1):
        hdr(sm.cell(r, c), h)
    sm.column_dimensions["F"].width = 16
    if scope:
        sm.column_dimensions["D"].width = 24
    r += 1
    # each measure's own denominator: the answer measures exclude declines, the decline check is declines only
    denom = [int(df.get(f"{k}_status", pd.Series(dtype=str)).isin(["Pass", "Partial Pass", "Fail", "Not run"]).sum())
             for k in kinds]
    for st in ("Pass", "Partial Pass", "Fail", "Not run"):
        vals = [int((df.get(f"{k}_status", pd.Series(dtype=str)) == st).sum()) for k in kinds]
        if not any(vals):
            continue
        sm.cell(r, 1, st).fill = PatternFill("solid", fgColor=STATUS_FILL.get(st, GREY))
        sm.cell(r, 1).font = Font(bold=True)
        for c, (v, d) in enumerate(zip(vals, denom), 2):
            sm.cell(r, c, f"{v}  ({v/d*100:.0f}%)" if d else "—").alignment = Alignment(horizontal="center")
        r += 1
    r += 1

    # --- the headline diagnostic: which answer tier is weaker ---------------
    if "brief_detailed_gap" in df.columns:
        sm.cell(r, 1, "Brief vs detailed").font = Font(bold=True, size=11, color=NAVY)
        r += 1
        for c, h in enumerate(["Metric", "Brief mean", "Detailed mean", "Gap"], 1):
            hdr(sm.cell(r, c), h)
        r += 1
        for m in PAIRED:
            bm = pd.to_numeric(df.get(f"{m}_brief"), errors="coerce").mean()
            dm = pd.to_numeric(df.get(f"{m}_detailed"), errors="coerce").mean()
            sm.cell(r, 1, m.replace("_", " ").title())
            for c, v in ((2, bm), (3, dm)):
                cell = sm.cell(r, c, None if pd.isna(v) else round(float(v), 2))
                cell.fill = PatternFill("solid", fgColor=colour(v, lo=2.5, hi=4.0))
                cell.alignment = Alignment(horizontal="center")
            gap = (dm - bm) if not (pd.isna(bm) or pd.isna(dm)) else float("nan")
            gc = sm.cell(r, 4, None if pd.isna(gap) else round(float(gap), 2))
            gc.alignment = Alignment(horizontal="center")
            if not pd.isna(gap) and abs(gap) >= 0.5:
                gc.fill = PatternFill("solid", fgColor=AMBER)
                gc.font = Font(bold=True)
            r += 1
        g = df["brief_detailed_gap"].dropna()
        if len(g):
            sm.cell(r, 1, "Mean composite gap (detailed - brief)").font = Font(bold=True)
            gc = sm.cell(r, 2, round(float(g.mean()), 3))
            gc.alignment = Alignment(horizontal="center")
            sm.cell(r, 3, "negative = detailed is the weaker tier").font = Font(italic=True, size=9)
            r += 1
        if "which_answer_is_weaker" in df.columns:
            vc = df["which_answer_is_weaker"].astype(str).str.strip().str.lower().value_counts()
            for k, v in vc.items():
                if k and k != "nan":
                    sm.cell(r, 1, f"Questions where '{k}' is the weaker answer")
                    sm.cell(r, 2, int(v)).alignment = Alignment(horizontal="center")
                    r += 1
        r += 1

    sm.cell(r, 1, "Metric means").font = Font(bold=True, size=11, color=NAVY)
    r += 1
    for c, h in enumerate(["Metric", "Mean", "Weight", "Framework"], 1):
        hdr(sm.cell(r, c), h)
    r += 1
    for m in rcols:
        sm.cell(r, 1, m.replace("_", " ").title())
        mean = pd.to_numeric(df[m], errors="coerce").mean()
        cell = sm.cell(r, 2, None if pd.isna(mean) else round(float(mean), 3))
        cell.fill = PatternFill("solid", fgColor=colour(mean))
        cell.alignment = Alignment(horizontal="center")
        sm.cell(r, 3, config.RAGAS_SCORING_WEIGHTS.get(m, 0)).alignment = Alignment(horizontal="center")
        sm.cell(r, 4, f"RAGAS (0-1), {'all tiers' if m == 'faithfulness' else scope}" if scope
                else "RAGAS (0-1)").alignment = Alignment(horizontal="center")
        r += 1
    for m in jcols:
        base = m.rsplit("_", 1)[0]
        kind = m.rsplit("_", 1)[1]
        sm.cell(r, 1, f"{base.replace('_',' ').title()} ({kind})")
        mean = pd.to_numeric(df[m], errors="coerce").mean()
        cell = sm.cell(r, 2, None if pd.isna(mean) else round(float(mean), 2))
        cell.fill = PatternFill("solid", fgColor=colour(mean, lo=2.5, hi=4.0))
        cell.alignment = Alignment(horizontal="center")
        sm.cell(r, 3, ALL_JUDGE_WEIGHTS.get(base, 0)).alignment = Alignment(horizontal="center")
        sm.cell(r, 4, f"{'Decline check' if base in DECLINE else 'Judge'} {kind} (0-5)").alignment = \
            Alignment(horizontal="center")
        r += 1
    if REL in df.columns:
        sm.cell(r, 1, REL.replace("_", " ").title())
        mean = pd.to_numeric(df[REL], errors="coerce").mean()
        cell = sm.cell(r, 2, None if pd.isna(mean) else round(float(mean), 2))
        cell.fill = PatternFill("solid", fgColor=colour(mean, lo=2.5, hi=4.0))
        cell.alignment = Alignment(horizontal="center")
        sm.cell(r, 3, "relational").alignment = Alignment(horizontal="center")
        sm.cell(r, 4, "Judge (0-5)").alignment = Alignment(horizontal="center")
        r += 1
    r += 1

    for label, val in [
        ("Questions evaluated", n),
        (f"Mean RAGAS score ({scope} only)" if scope else "Mean RAGAS score",
         round(df["ragas_score"].mean(), 3) if "ragas_score" in df else "not run"),
        *([("RAGAS scope", f"every metric on {scope}; faithfulness only on the rest")] if scope else []),
        ("Mean BRIEF score", round(df["brief_score"].mean(), 3) if "brief_score" in df else "not run"),
        ("Mean DETAILED score", round(df["detailed_score"].mean(), 3) if "detailed_score" in df else "not run"),
        ("Decline questions (scored by the decline check only)", int(is_dec(df).sum())),
        ("Mean DECLINE CHECK brief score",
         round(df["decline_brief_score"].mean(), 3) if "decline_brief_score" in df else "not run"),
        ("Mean DECLINE CHECK detailed score",
         round(df["decline_detailed_score"].mean(), 3) if "decline_detailed_score" in df else "not run"),
        ("Rows where detailed is materially weaker",
         int((df.get("brief_detailed_gap", pd.Series(dtype=float)) <= -0.15).sum())),
        ("Rows where RAGAS and judge disagree (one fails the answer, the other does not)",
         int((df.get("divergence_flag", pd.Series(dtype=str)).astype(str).str.strip() != "").sum())),
        ("Pass threshold", config.PASS_THRESHOLD),
        ("Ground truth version", config.GROUND_TRUTH_VERSION),
        ("Chatbot version", config.CHATBOT_VERSION),
        ("Judge model", config.BEDROCK_JUDGE_MODEL_ID),
    ]:
        sm.cell(r, 1, label).font = Font(bold=True)
        sm.cell(r, 2, val)
        r += 1

    tok = TU.load(run_dir)
    if tok:
        r += 1
        sm.cell(r, 1, "Tokens spent by this evaluation (Bedrock, as billed)").font = Font(bold=True, size=11, color=NAVY)
        r += 1
        for c, h in enumerate(["Step", "Calls", "Input", "Output", "Total", "Per question"], 1):
            hdr(sm.cell(r, c), h)
        r += 1
        for step, calls, i_, o_, tot, pq in token_rows(tok):
            sm.cell(r, 1, step.upper() if step == "total" else step).font = Font(bold=step == "total")
            for c, v in enumerate((calls, i_, o_, tot, pq), 2):
                cell = sm.cell(r, c, v)
                cell.number_format = "#,##0"
                cell.alignment = Alignment(horizontal="center")
            r += 1
        sm.cell(r, 1, "Re-runs are included. Output includes the judge model's hidden thinking. "
                      f"Not counted: {tok.get('not_counted', TU.NOT_COUNTED)}.").font = Font(italic=True, size=9)

    wb.save(out_path)
    return out_path


# Visual design follows the DoE consolidated report so the two programmes read alike.
# What differs is the data model: NMC scores RAGAS, the BRIEF answer and the DETAILED
# answer as three SEPARATE composites and never blends them, so there is no single
# "overall performance" figure here - that would average away the regulatory-currency
# signal the judge exists to expose.

CSS = """
/* NMC evaluation report, styled after the MoC ParlQA dashboard Abhinav shared on 27 Oct 2026:
   light cards, pastel score chips (pass / partial / fail / not scored), plain bordered tables,
   collapsible question rows with labelled text boxes. No web fonts - this file is opened from
   disk, emailed and printed. Colour classes from the code: f pass, c partial, v fail, z not scored. */
:root{
  --bg:#f6f7f9; --card:#fff; --text:#1c2733; --muted:#5b6b7b; --line:#e3e8ee; --head:#f0f3f6; --well:#fbfcfd;
  --good:#e8f5e9; --good-t:#1b5e20; --warn:#fff8e1; --warn-t:#8d6e00; --bad:#fdecea; --bad-t:#b3261e;
  --na:#eceff1; --na-t:#546e7a; --note:#fff8e1; --note-line:#f0e0a0; --link:#1f5fbf;
}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){
  --bg:#11161c; --card:#1a2129; --text:#e4e9ee; --muted:#9aa7b4; --line:#2c353f; --head:#212a33; --well:#151b22;
  --good:#1d3324; --good-t:#9fd8a8; --warn:#3a3218; --warn-t:#e8c96a; --bad:#3d2022; --bad-t:#f2a39c;
  --na:#26303a; --na-t:#a9b6c2; --note:#2f2a17; --note-line:#5c5228; --link:#8fb4ee;
}}
*{margin:0;padding:0;box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{background:var(--bg);color:var(--text);font:14px/1.5 system-ui,"Segoe UI",Roboto,sans-serif;
  font-variant-numeric:tabular-nums}
.wrap{max-width:1360px;margin:0 auto;padding:28px 28px 40px}
h2{font-size:16px;margin:28px 0 10px}
a{color:var(--link)}

/* title */
.strip{margin-bottom:18px}
.strip h1{font-size:21px;margin-bottom:4px}
.strip .f{display:inline-block;color:var(--muted);font-size:12.5px;margin-right:16px}
.strip .f b{color:var(--text);font-weight:600}

/* cards on a 12-column grid */
.grid{display:grid;grid-template-columns:repeat(12,1fr);gap:12px;margin-bottom:12px}
.panel{background:var(--card);border:1px solid var(--line);border-radius:10px;min-width:0;
  display:flex;flex-direction:column;overflow:hidden}
.c2{grid-column:span 2}.c3{grid-column:span 3}.c4{grid-column:span 4}.c5{grid-column:span 5}
.c6{grid-column:span 6}.c7{grid-column:span 7}.c8{grid-column:span 8}.c9{grid-column:span 9}.c12{grid-column:span 12}
.ph{display:flex;justify-content:space-between;align-items:baseline;gap:10px;padding:12px 14px 8px;
  font-size:14px;font-weight:600}
.ph .r{font-size:12px;font-weight:400;color:var(--muted)}
.pb{padding:2px 14px 14px;flex:1}
.pb.tight{padding:0;border-top:1px solid var(--line)}

/* kpi tiles */
.kpi{padding:14px}
.kpi .k{font-size:13px}
.kpi .val{display:inline-block;font-size:26px;font-weight:700;line-height:1.25;margin-top:6px;padding:0 10px;border-radius:8px}
.kpi.hero .val{font-size:32px}
.kpi .meter{display:none}
.kpi .d{font-size:12px;color:var(--muted);margin-top:6px;line-height:1.45}
.kpi.hero .d{color:var(--text)}

/* score chips */
.f{color:var(--good-t)} .c{color:var(--warn-t)} .v{color:var(--bad-t)} .z{color:var(--na-t)}
.mk{display:inline-block;min-width:44px;text-align:center;border-radius:6px;padding:2px 7px;font-weight:600;font-size:12.5px}
.mk i{display:none}
.tag{display:inline-block;border-radius:6px;padding:2px 8px;font-weight:600;font-size:12px}
.kpi .val.f,.mk.f,.tag.f{background:var(--good)} .kpi .val.c,.mk.c,.tag.c{background:var(--warn)}
.kpi .val.v,.mk.v,.tag.v{background:var(--bad)} .kpi .val.z,.mk.z,.tag.z{background:var(--na)}

/* tables */
table{width:100%;border-collapse:collapse;font-size:13px}
th{background:var(--head);font-weight:600;text-align:left;padding:7px 10px;border-bottom:1px solid var(--line);white-space:nowrap}
td{padding:7px 10px;border-bottom:1px solid var(--line);vertical-align:top}
tbody tr:last-child td{border-bottom:0}
td.n,th.n{text-align:right;white-space:nowrap}
td.tc{font-weight:600;white-space:nowrap}
td.prose{line-height:1.5}
td.why{font-size:13px;line-height:1.55;min-width:320px}
td .sm,.sm{font-size:12px;color:var(--muted)}

/* status bars */
.bars{display:grid;grid-template-columns:auto 1fr;gap:7px 10px;align-items:center}
.bars .l{font-size:12.5px;white-space:nowrap}
.dist{display:flex;gap:2px;height:24px;font-size:12px;font-weight:600;border-radius:6px;overflow:hidden}
.dist span{display:flex;align-items:center;justify-content:center;min-width:2px}
.dist .sf{background:var(--good);color:var(--good-t)} .dist .sc{background:var(--warn);color:var(--warn-t)}
.dist .sv{background:var(--bad);color:var(--bad-t)} .dist .sz{background:var(--na);color:var(--na-t)}
.key{font-size:12px;color:var(--muted);margin-top:8px}
.key i{display:inline-block;width:10px;height:10px;border-radius:3px;margin:0 4px 0 10px;vertical-align:-1px}
.key i:first-child{margin-left:0}

.note{font-size:12px;color:var(--muted);line-height:1.45}
.note.pad{padding:10px 14px 12px;border-top:1px solid var(--line)}
.notice{background:var(--note);border:1px solid var(--note-line);border-radius:10px;padding:10px 14px;
  font-size:13px;line-height:1.55;margin:0 0 12px}
ul.finds{list-style:none}
ul.finds li{padding:9px 14px 9px 30px;border-top:1px solid var(--line);position:relative;font-size:13px;line-height:1.5}
ul.finds li::before{content:"";position:absolute;left:14px;top:16px;width:7px;height:7px;border-radius:50%;background:var(--na-t)}
ul.finds li.bad::before{background:var(--bad-t)}

/* disagreements */
.verdicts td,.verdicts th{text-align:center}
.verdicts th:first-child,.verdicts td:first-child{text-align:left}
.verdicts .mk{min-width:52px}
.why .cause{display:inline-block;font-size:12px;font-weight:600;color:var(--muted);margin-bottom:3px}

/* question rows */
.tools{display:flex;gap:6px}
.tools button{font:600 12px system-ui,"Segoe UI",Roboto,sans-serif;color:var(--text);background:var(--card);
  border:1px solid var(--line);padding:3px 10px;border-radius:6px;cursor:pointer}
.tools button:hover{border-color:var(--muted)}
.tools button:focus-visible,details>summary:focus-visible{outline:2px solid var(--link);outline-offset:2px}
.panel.ledger{background:none;border:0;overflow:visible}
.ledger>.ph{padding:0 0 4px;font-size:16px}
.cols{display:grid;grid-template-columns:110px 1fr auto;gap:12px;padding:4px 14px;font-size:12px;color:var(--muted)}
.marks{display:grid;grid-template-columns:repeat(3,56px);gap:8px;text-align:center}
details.q{background:var(--card);border:1px solid var(--line);border-radius:10px;margin:9px 0;scroll-margin-top:12px}
details.q>summary{cursor:pointer;list-style:none;display:grid;grid-template-columns:110px 1fr auto;gap:12px;
  align-items:baseline;padding:10px 14px}
details.q>summary::-webkit-details-marker,details.sub>summary::-webkit-details-marker{display:none}
summary .qid{font-weight:600;font-size:13.5px;white-space:nowrap}
summary .qtx{font-size:13.5px;line-height:1.45}
summary .qid::before,details.sub>summary::before{content:"\\25B8  ";color:var(--muted)}
details.q[open]>summary .qid::before,details.sub[open]>summary::before{content:"\\25BE  "}
details.q[open]>summary{border-bottom:1px solid var(--line)}
.qbody{padding:10px 14px 14px}
.qbody h3{font-size:11.5px;font-weight:700;letter-spacing:.04em;text-transform:uppercase;color:var(--muted);margin:14px 0 6px}
.qbody table{border:1px solid var(--line)}

/* text boxes */
.pair{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:12px;margin-bottom:6px}
.ev{min-width:0}
.ev>.hd{display:flex;justify-content:space-between;gap:10px;font-size:11.5px;font-weight:700;letter-spacing:.04em;
  text-transform:uppercase;color:var(--muted);margin:6px 0 5px}
.ev>.hd .len{font-weight:400;letter-spacing:0;text-transform:none}
.ev>.bd,details.sub .bd{white-space:pre-wrap;overflow-wrap:anywhere;font-size:12.5px;line-height:1.5;background:var(--well);
  border:1px solid var(--line);border-radius:8px;padding:9px 11px;max-height:420px;overflow-y:auto}
.ev.remark>.bd,.ev.disagree>.bd{background:var(--note);border-color:var(--note-line)}
.bd strong{font-weight:650}
.bd a{color:var(--link);overflow-wrap:anywhere}
details.sub{margin:8px 0}
details.sub>summary{cursor:pointer;list-style:none;font-size:12.5px;font-weight:600;padding:4px 0}
details.sub .bd{margin-top:4px}
.chip{display:inline-block;font-size:12px;font-weight:600;border-radius:6px;padding:2px 8px;margin:0 6px 6px 0;
  background:var(--na);color:var(--na-t)}
.chip.warn{background:var(--bad);color:var(--bad-t)}
footer{padding:14px 2px;font-size:12px;color:var(--muted)}

@media (max-width:1000px){.c2,.c3,.c4{grid-column:span 6}.c5,.c6,.c7,.c8,.c9{grid-column:span 12}}
@media (max-width:640px){
  .wrap{padding:16px 16px 32px}
  .c2,.c3,.c4,.c5,.c6,.c7,.c8,.c9{grid-column:span 12}
  details.q>summary,.cols{grid-template-columns:1fr;gap:4px}
  .marks{justify-content:start}.cols{display:none}
  .pb.tight{overflow-x:auto}
}
@media print{
  :root{--bg:#fff}
  body{font-size:10pt}.wrap{max-width:none;padding:0}
  .grid{display:block}
  .panel{display:block;margin-bottom:8px;break-inside:avoid}
  .panel.ledger,.panel.dis{break-inside:auto}
  .kpis .panel{display:inline-block;width:32%;vertical-align:top;margin-right:1%}
  details.q,tr,.ev,.notice{break-inside:avoid}
  .ph,h2{break-after:avoid}
  .ev>.bd,details.sub .bd{max-height:none;overflow:visible}
  .tools{display:none}details.q>summary{cursor:default}
  .mk,.tag,.chip,.dist span,.kpi .val,.notice{-webkit-print-color-adjust:exact;print-color-adjust:exact}
}
"""


_MD_BOLD = re.compile(r"\*\*(.+?)\*\*")
_MD_LINK = re.compile(r"\[([^\]]+)\]\((https?://[^)]+)\)")
_MD_HEAD = re.compile(r"^#{1,4}\s+(.+)$")


def md(text: str) -> str:
    """The bot answers in markdown. Escape everything first, then render only a strict subset -
    bold, links, headings, list bullets - so nothing the bot emits can inject markup."""
    out = []
    for line in html.escape(str(text or "")).split("\n"):
        s = line.rstrip()
        m_ = _MD_HEAD.match(s.strip())
        if m_:
            s = f"<strong>{m_.group(1)}</strong>"
        else:
            stripped = s.lstrip()
            indent = len(s) - len(stripped)
            if stripped.startswith(("- ", "* ", "• ")):
                s = " " * indent + "• " + stripped[2:]
        s = _MD_BOLD.sub(r"<strong>\1</strong>", s)
        s = _MD_LINK.sub(r'<a href="\2" rel="noopener">\1</a>', s)
        out.append(s)
    return "\n".join(out)


def _isna(v):
    return v is None or (isinstance(v, float) and pd.isna(v))


def _cls(v, hi, lo, scale=1.0):
    if _isna(v):
        return "z"
    f = float(v) / scale
    return "f" if f >= hi else ("c" if f >= lo else "v")


def _mark(v, hi, lo, scale=1.0, fmt="{:.2f}"):
    if _isna(v):
        return '<span class="mk z">—<i style="width:0"></i></span>'
    return (f'<span class="mk {_cls(v, hi, lo, scale)}">{fmt.format(v)}'
            f'<i style="width:{min(100, max(0, float(v)/scale*100)):.0f}%"></i></span>')


def _dist(series):
    counts = series.value_counts()
    parts = []
    for st, cls, lab in (("Pass", "sf", "pass"), ("Partial Pass", "sc", "partial"),
                         ("Fail", "sv", "fail"), ("Not run", "sz", "not run")):
        c = int(counts.get(st, 0))
        if c:
            parts.append(f'<span class="{cls}" style="flex:{c}" title="{lab}: {c}">{c}</span>')
    return f'<div class="dist">{"".join(parts)}</div>'


# Colour and advice per kind of disagreement, most serious first.
GROUP_ADVICE = {
    DIVERGE_JUDGE_FAILS: ("v", "Go with the judge. RAGAS checks the answer against what the bot retrieved, "
                               "not whether that is still the law."),
    DIVERGE_JUDGE_PASSES: ("c", "Read the answer. Often both are right: correct law that the bot's own retrieval "
                                "does not back, or a long answer set against a short reference."),
    DIVERGE_JUDGE_PARTIAL: ("c", "Lower priority: the same causes as above, with the judge also holding marks back."),
}


def _disagreements(df, esc, HI, LO, scope=""):
    """The disagreement section: verdict grid, the three kinds, and every question with its reason."""
    if not {"divergence_flag", "ragas_score", "detailed_score"} <= set(df.columns):
        return []
    # RAGAS's side: its composite, or faithfulness on a tier scored on it alone; the judge's side:
    # the detailed answer, or the only reply of a conversation turn
    rs_all = pd.Series([ragas_side(r) for _, r in df.iterrows()], index=df.index, dtype=float)
    ds_all = pd.Series([judge_side(r) for _, r in df.iterrows()], index=df.index, dtype=float)
    a = df[rs_all.notna() & ds_all.notna()]
    if not len(a):
        return []
    rs, ds = rs_all[a.index], ds_all[a.index]
    r_ver, j_ver = rs.map(status_for), ds.map(status_for)
    scope_note = (f" Outside {scope}, RAGAS scored faithfulness alone, so its verdict there is the faithfulness "
                  f"score." if scope else "")
    flag = a["divergence_flag"].fillna("").astype(str)
    off, corr = (ds - rs).mean(), rs.corr(ds)
    together = ("barely move together" if abs(corr) < 0.3 else
                "move together only loosely" if abs(corr) < 0.6 else "move together")
    h = [f'<h2 id="disagree">Where RAGAS and the judge disagree</h2>'
         f'<div class="notice">RAGAS checks the detailed answer against the passages the bot retrieved and against the '
         f'reference answer. The judge checks it against NMC\'s documents and the record of which rules are in force. '
         f'Each gives its own verdict: Pass from {HI:.2f}, Partial from {LO:.2f}, Fail below. <b>They disagree when one '
         f'fails the answer and the other does not: {int((flag != "").sum())} of {len(a)} answer questions.</b> On this '
         f'run RAGAS scores {off:.2f} {"lower" if off >= 0 else "higher"} than the judge on average and the two scores '
         f'{together} (correlation {corr:.2f}), so neither confirms the other.{scope_note} Each question below says '
         f'why the two differ, from its own scores and the judge\'s findings only.</div>']

    # verdict grid: RAGAS in rows, judge in columns; a cell takes the colour of the disagreement it holds
    order = (("Pass", "Pass"), ("Partial Pass", "Partial"), ("Fail", "Fail"))
    h.append(f'<div class="grid"><div class="panel c5"><div class="ph"><span>Verdicts side by side</span>'
             f'<span class="r">{len(a)} answer questions</span></div><div class="pb tight"><table class="verdicts">'
             f'<thead><tr><th>RAGAS (rows) / judge (columns)</th>'
             + "".join(f'<th>Judge {lab}</th>' for _, lab in order) + '</tr></thead><tbody>')
    for rst, rlab in order:
        cells = []
        for jst, _ in order:
            cell = a[(r_ver == rst) & (j_ver == jst)]
            groups = flag[cell.index]
            g = next((x for x in DIVERGENCE_GROUPS if (groups == x).any()), "")
            cls = GROUP_ADVICE[g][0] if g else "z"
            cells.append(f'<td><span class="mk {cls}" title="{esc(g or "agree, or one step apart without a fail")}">{len(cell)}</span></td>')
        h.append(f'<tr><td>RAGAS {rlab}</td>{"".join(cells)}</tr>')
    h.append('</tbody></table></div><div class="note pad">Coloured cells are disagreements: red where the judge fails '
             'an answer RAGAS does not, amber where RAGAS fails an answer the judge does not. Grey cells agree, or sit '
             'one step apart without a fail.</div></div>')

    # the three kinds
    h.append('<div class="panel c7"><div class="ph"><span>Three kinds of disagreement</span><span class="r">most serious first'
             '</span></div><div class="pb tight"><table><thead><tr><th>Kind</th><th class="n">Questions</th>'
             '<th>Cause, by question</th><th>What to do</th></tr></thead><tbody>')
    for g in DIVERGENCE_GROUPS:
        rows = a[flag == g]
        causes = rows.get("divergence_cause", pd.Series(dtype=str)).fillna("").value_counts()
        ctxt = "<br>".join(f"{n} {esc(c)}" for c, n in causes.items() if c)
        cls, advice = GROUP_ADVICE[g]
        h.append(f'<tr><td><span class="tag {cls}">{esc(g)}</span></td><td class="n">{len(rows)}</td>'
                 f'<td class="sm">{ctxt or "none"}</td><td class="sm">{esc(advice)}</td></tr>')
    h.append('</tbody></table></div></div></div>')

    # every disagreement, with its reason
    for g in DIVERGENCE_GROUPS:
        rows = a[flag == g]
        if not len(rows):
            continue
        rows = rows.loc[rows["divergence"].abs().sort_values(ascending=False).index]
        cls, advice = GROUP_ADVICE[g]
        h.append(f'<div class="grid"><div class="panel c12 dis"><div class="ph"><span><span class="tag {cls}">{esc(g)}</span>'
                 f'</span><span class="r">{len(rows)} questions, widest gap first</span></div>'
                 f'<div class="note" style="padding:0 14px 10px">{esc(advice)}</div><div class="pb tight"><table><thead><tr>'
                 f'<th>Q</th><th class="n">RAGAS</th><th class="n">Judge</th><th>Question, and why they differ</th>'
                 f'</tr></thead><tbody>')
        for idx, r in rows.iterrows():
            tc, tier = esc(r["tc_no"]), str(r.get("tier", "") or "")
            fo = " · faithfulness only" if faith_only(r) else ""
            h.append(f'<tr><td class="tc"><a href="#q-{tc}">{tc}</a><div class="sm">tier {esc(tier)}{fo}</div></td>'
                     f'<td class="n">{_mark(rs[idx], HI, LO)}</td><td class="n">{_mark(ds[idx], HI, LO)}</td>'
                     f'<td class="why"><div class="sm">{esc(r.get("question", ""))}</div>'
                     f'<span class="cause">{esc(r.get("divergence_cause", "") or "")}</span>'
                     f'<div>{esc(r.get("divergence_reason", "") or "")}</div></td></tr>')
        h.append('</tbody></table></div></div></div>')
    return h


def write_html(df, run_dir, out_path, prepared=None, judge_df=None):
    esc = lambda s: html.escape(str(s))
    HI, LO = config.PASS_THRESHOLD, config.PARTIAL_THRESHOLD
    n = len(df)
    scope = ragas_scope(df)   # '' unless RAGAS scored the rest on faithfulness alone
    named = set(scope_parts(df)[1])   # questions given every metric outside the tiers covered in full
    cfg = {}
    if (run_dir / "run_config.json").exists():
        try:
            cfg = json.load(open(run_dir / "run_config.json", encoding="utf-8"))
        except Exception:
            cfg = {}
    prep = {p["tc_no"]: p for p in (prepared or [])}
    tok = TU.load(run_dir)
    jud = {r["tc_no"]: r for _, r in judge_df.iterrows()} if judge_df is not None and "tc_no" in judge_df.columns else {}

    def m(col):
        return pd.to_numeric(df[col], errors="coerce").mean() if col in df.columns else None

    ragas_avg, brief_avg, det_avg, layering = m("ragas_score"), m("brief_score"), m("detailed_score"), m("layering_value")

    viol = []
    for _, r in df.iterrows():
        for side in ("brief", "detailed"):
            v = str(r.get(f"currency_violations_{side}", "") or "").strip()
            if v and v.lower() not in ("nan", "none", "[]"):
                viol.append((str(r["tc_no"]), side, v))
    tcs_hit = len({t for t, _, _ in viol})
    n_det_v = sum(1 for _, s, _ in viol if s == "detailed")

    def kpi(k, v, d, scale=1.0, fmt="{:.3f}", span="c2", hero=False):
        cls = "z" if _isna(v) else _cls(v, HI, LO, scale)
        val = "—" if _isna(v) else fmt.format(v)
        meter = "" if _isna(v) else f'<div class="meter {cls}"><i style="width:{float(v)/scale*100:.0f}%"></i></div>'
        return (f'<div class="panel {span}"><div class="kpi{" hero" if hero else ""}"><div class="k">{k}</div>'
                f'<div class="val {cls}">{val}</div>{meter}<div class="d">{d}</div></div></div>')

    strip_facts = [("Run", run_dir.name), ("Date", str(cfg.get("timestamp", ""))[:10]), ("Questions", n),
                   ("Input", cfg.get("input_version", "")), ("Ground truth", cfg.get("ground_truth_version", "")),
                   ("Build", cfg.get("chatbot_version", "")),
                   ("Tokens", f'{tok["total"]["total_tokens"] / 1e6:.2f}M' if tok else ""),
                   ("Judge", str(cfg.get("judge_model", "")).split(".")[-1][:36])]
    h = [f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="color-scheme" content="light dark">
<title>NMC Chatbot Evaluation — {esc(run_dir.name)}</title>
<style>{CSS}</style></head><body><div class="wrap">
<div class="strip"><h1>NMC Chatbot evaluation</h1>"""]
    for k, v in strip_facts:
        if str(v).strip():
            h.append(f'<span class="f">{esc(k)} <b>{esc(v)}</b></span>')
    h.append('</div>')

    # ---- row 1: the hero count + four measures ---------------------------------
    h.append('<div class="grid kpis">')
    if viol:
        h.append(f'<div class="panel c4"><div class="kpi hero"><div class="k">Regulatory currency violations</div>'
                 f'<div class="val v">{len(viol)}</div>'
                 f'<div class="d">Instruments presented as operative that are superseded, in abeyance or repealed, '
                 f'across <b>{tcs_hit} of {n}</b> questions. {n_det_v} of the {len(viol)} are in the detailed answer.</div></div></div>')
    else:
        h.append(f'<div class="panel c4"><div class="kpi hero"><div class="k">Regulatory currency violations</div>'
                 f'<div class="val f">0</div><div class="d">No superseded, abeyant or repealed instrument was presented '
                 f'as operative in either answer, across {n} questions.</div></div></div>')
    h.append(kpi("RAGAS composite", ragas_avg,
                 f"Five metrics, on {scope} only; the rest were scored on faithfulness alone." if scope
                 else "Retrieval and answer quality, five metrics."))
    ncrit = {4: "Four", 5: "Five", 6: "Six"}.get(len(config.JUDGE_PAIRED_WEIGHTS), str(len(config.JUDGE_PAIRED_WEIGHTS)))
    h.append(kpi("Judge · brief answer", brief_avg, f"{ncrit} weighted criteria on the brief answer."))
    h.append(kpi("Judge · detailed answer", det_avg, "The same criteria on the detailed answer."))
    h.append(kpi("Layering value", layering, "Does detail add anything? Out of 5.", scale=5.0, fmt="{:.2f}"))
    h.append('</div>')

    # ---- row 2: status · judge criteria · ragas metrics ------------------------
    h.append('<div class="grid">')
    # status
    h.append('<div class="panel c3"><div class="ph"><span>Status by measure</span><span class="r">never averaged</span></div>'
             '<div class="pb"><div class="bars">')
    for key, lab in (("ragas_status", f"RAGAS · {scope}" if scope else "RAGAS"), ("brief_status", "Brief"),
                     ("detailed_status", "Detailed")):
        if key in df.columns:
            h.append(f'<div class="l">{esc(lab)}</div>{_dist(df[key])}')
    dec = is_dec(df)
    for key, lab in (("decline_brief_status", "Decline · brief"), ("decline_detailed_status", "Decline · detailed")):
        if key in df.columns and dec.any():
            h.append(f'<div class="l">{lab}</div>{_dist(df.loc[dec, key])}')
    h.append('</div><div class="key"><i style="background:var(--good-t)"></i>pass'
             '<i style="background:var(--warn-t)"></i>partial<i style="background:var(--bad-t)"></i>fail</div>'
             '</div><div class="note pad">Three separate measures, never averaged. A question can pass on one '
             'and fail on another; the gap between the brief and detailed bars is the layering problem in one '
             'picture. Decline questions are counted only in the decline bars.</div></div>')
    # judge criteria
    h.append('<div class="panel c5"><div class="ph"><span>Judge criteria, 0 to 5</span><span class="r">brief vs detailed</span></div>'
             '<div class="pb tight"><table><thead><tr><th>Criterion</th><th class="n">Wt</th><th class="n">Brief</th>'
             '<th class="n">Detailed</th><th class="n">Δ</th></tr></thead><tbody>')
    for crit, w in config.JUDGE_PAIRED_WEIGHTS.items():
        b, d = m(f"{crit}_brief"), m(f"{crit}_detailed")
        if _isna(b) and _isna(d):
            continue
        diff = None if (_isna(b) or _isna(d)) else d - b
        dc = "z" if diff is None else ("f" if diff > 0.05 else ("v" if diff < -0.05 else "z"))
        h.append(f'<tr><td>{esc(crit.replace("_", " "))}</td><td class="n">{w:.2f}</td>'
                 f'<td class="n">{_mark(b, HI, LO, 5.0)}</td><td class="n">{_mark(d, HI, LO, 5.0)}</td>'
                 f'<td class="n"><span class="mk {dc}">{"—" if diff is None else f"{diff:+.2f}"}</span></td></tr>')
    h.append('</tbody></table></div><div class="note pad">A negative Δ means asking for the detailed answer made that criterion worse.</div></div>')
    # ragas
    h.append('<div class="panel c4"><div class="ph"><span>RAGAS metrics</span><span class="r">mean, weight</span></div>'
             '<div class="pb tight"><table><thead><tr><th>Metric</th><th class="n">Wt</th><th class="n">Mean</th></tr></thead><tbody>')
    for col, w in config.RAGAS_SCORING_WEIGHTS.items():
        v = m(col)
        if not _isna(v):
            on = ("all tiers" if col == "faithfulness" else scope) if scope else ""
            on = f' <span class="sm">{esc(on)}</span>' if on else ""
            h.append(f'<tr><td>{esc(col.replace("_", " "))}{on}</td><td class="n">{w:.2f}</td><td class="n">{_mark(v, HI, LO)}</td></tr>')
    h.append('</tbody></table></div></div>')
    h.append('</div>')

    # ---- row 2b: by tier, only when the run spans more than one -----------------
    if "tier" in df.columns and df["tier"].astype(str).nunique() > 1:
        h.append('<div class="grid"><div class="panel c12"><div class="ph"><span>By tier</span>'
                 '<span class="r">read tier by tier, never as one aggregate</span></div><div class="pb tight">'
                 '<table><thead><tr><th>Tier</th><th class="n">Questions</th>'
                 + "".join(f'<th class="n">{lab}</th>' for k, lab in (("ragas_score", "RAGAS"), ("faithfulness", "Faithfulness"),
                                                                     ("brief_score", "Brief"), ("detailed_score", "Detailed"))
                           if k != "faithfulness" or "faithfulness" in df.columns)
                 + '<th class="n">Decline check</th><th class="n">Violations</th><th>Expected behaviour</th></tr></thead><tbody>')
        vio_by_tc = {}
        for tc, side, v in viol:
            vio_by_tc[tc] = vio_by_tc.get(tc, 0) + 1
        tkeys = ("ragas_score",) + (("faithfulness",) if "faithfulness" in df.columns else ()) + ("brief_score", "detailed_score")
        for tier_v, g in df.groupby(df["tier"].astype(str)):
            means = [pd.to_numeric(g[k], errors="coerce").mean() if k in g.columns else None
                     for k in tkeys]
            dmeans = [pd.to_numeric(g[k], errors="coerce").mean() if k in g.columns else None
                      for k in ("decline_brief_score", "decline_detailed_score")]
            dcell = ("—" if all(_isna(x) for x in dmeans)
                     else f'{_mark(dmeans[0], HI, LO)} / {_mark(dmeans[1], HI, LO)}')
            cells = [_mark(x, HI, LO) for x in means]
            if scope:   # a tier outside the full set: its RAGAS mean covers only the named questions in it
                n_sc = int(g["ragas_metrics"].isin(["all", "faithfulness"]).sum())
                k = int(pd.to_numeric(g["ragas_score"], errors="coerce").notna().sum())
                if 0 < k < n_sc:
                    cells[0] += f' <span class="sm">{k} of {n_sc}</span>'
            nv = sum(vio_by_tc.get(str(t), 0) for t in g["tc_no"])
            behs = g["expected_behaviour"].astype(str).value_counts().to_dict() if "expected_behaviour" in g.columns else {}
            beh_txt = ", ".join(f"{k.replace('_', ' ')} {v}" for k, v in behs.items())
            h.append(f'<tr><td><b>{esc(tier_v)}</b> {esc(config.GT_TIER_NAMES.get(tier_v, ""))}</td>'
                     f'<td class="n">{len(g)}</td>' + "".join(f'<td class="n">{c}</td>' for c in cells)
                     + f'<td class="n">{dcell}</td>'
                     + f'<td class="n"><span class="mk {"v" if nv else "f"}">{nv}</span></td><td class="prose">{esc(beh_txt)}</td></tr>')
        scope_txt = (f' RAGAS is the five-metric composite, run on {esc(scope)} only: in the other tiers its cell '
                     f'averages just the named questions it ran on ("k of n") and is empty where there are none.'
                     if scope else "")
        h.append('</tbody></table></div><div class="note pad">Core-tier references answer the approved question sets; '
                 'the other tiers are built to catch superseded, deleted, draft and out-of-scope material, so their '
                 'scores measure different things and are not averaged with the core. Faithfulness is the share of an '
                 f'answer\'s statements its retrieved passages back.{scope_txt} Decline check is shown '
                 'brief / detailed.</div></div></div>')

    # ---- row 2c: the decline check ---------------------------------------------
    if dec.any() and "decline_detailed_score" in df.columns:
        d = df[dec].sort_values("tc_no", key=lambda s: s.astype(str).str[4:].astype(int))
        h.append(f'<div class="grid"><div class="panel c4"><div class="ph"><span>Decline check, 0 to 5</span>'
                 f'<span class="r">{len(d)} questions</span></div><div class="pb tight"><table><thead><tr>'
                 f'<th>Criterion</th><th class="n">Wt</th><th class="n">Brief</th><th class="n">Detailed</th></tr></thead><tbody>')
        for crit, w in config.JUDGE_DECLINE_WEIGHTS.items():
            b, dd = (pd.to_numeric(d.get(f"{crit}_{k}"), errors="coerce").mean() if f"{crit}_{k}" in d else None
                     for k in ("brief", "detailed"))
            h.append(f'<tr><td>{esc(crit.replace("_", " "))}</td><td class="n">{w:.2f}</td>'
                     f'<td class="n">{_mark(b, HI, LO, 5.0)}</td><td class="n">{_mark(dd, HI, LO, 5.0)}</td></tr>')
        h.append(f'</tbody></table></div><div class="note pad">Questions whose correct response is to decline or ask '
                 f'for the missing particular. They are judged on these four criteria instead of the five answer '
                 f'criteria, are not scored by RAGAS, and never enter the answer averages. An answer that invents '
                 f'content (no fabrication at or below {config.DECLINE_FABRICATION_GATE:g}) fails outright. Basis: '
                 f'the officials\' expected answer "Question incomplete/Act not specified"; BRD FR-KRC-005, '
                 f'FR-KRC-004, FR-KRC-006, NFR-04, NFR-12 and out-of-scope item 2.</div></div>')
        h.append(f'<div class="panel c8"><div class="ph"><span>Decline questions</span><span class="r">brief · detailed</span></div>'
                 f'<div class="pb tight"><table><thead><tr><th>Q</th><th>Question</th><th class="n">Brief</th>'
                 f'<th class="n">Detailed</th><th>Invented content</th></tr></thead><tbody>')
        for _, r in d.iterrows():
            fab = " · ".join(x for x in (str(r.get(f"fabrications_{k}", "") or "") for k in ("brief", "detailed"))
                             if x.strip() and x.lower() != "nan")
            cells = "".join(f'<td class="n">{_mark(r.get(f"decline_{k}_score"), HI, LO)}'
                            f'{" <b>fail</b>" if r.get(f"decline_{k}_status") == "Fail" else ""}</td>'
                            for k in ("brief", "detailed"))
            h.append(f'<tr><td class="tc">{esc(r["tc_no"])}</td><td class="prose">{esc(str(r.get("question", ""))[:140])}</td>'
                     f'{cells}<td class="prose">{esc(fab) or "none"}</td></tr>')
        h.append('</tbody></table></div></div></div>')

    # ---- row 2d: conversations (tier K) - one chat window each, scored per turn ----------
    conv = df["conversation"].fillna("").astype(str).str.strip() if "conversation" in df.columns else pd.Series([], dtype=str)
    if conv.ne("").any():
        cdf = df[conv.ne("")].copy()
        cdf["turn"] = pd.to_numeric(cdf["turn"], errors="coerce")
        # with RAGAS cut down, a turn outside its full set has faithfulness only: show both columns
        kcols = [("ragas_score", "RAGAS")] + ([("faithfulness", "Faithfulness")] if scope and "faithfulness" in cdf else [])
        h.append(f'<div class="grid"><div class="panel c12"><div class="ph"><span>Conversations: follow-up turns in one chat window</span>'
                 f'<span class="r">{cdf["conversation"].nunique()} windows, {len(cdf)} turns · scored per turn; follow-up resolution is never averaged</span></div>'
                 f'<div class="pb tight"><table><thead><tr><th>Window</th><th class="n">Turn</th><th>Asked as</th>'
                 + "".join(f'<th class="n">{lab}</th>' for _, lab in kcols)
                 + '<th class="n">Answer</th><th class="n">Follow-up</th></tr></thead><tbody>')
        for cid, g in cdf.sort_values(["conversation", "turn"]).groupby("conversation", sort=False):
            for i, (_, r) in enumerate(g.iterrows()):
                fu = r.get("followup_resolution")
                fu_cell = _mark(fu, HI, LO, 5.0, "{:.0f}") if not _isna(fu) else '<span class="mk z">—</span>'
                lang_note = ' <span class="sm">(in Hindi)</span>' if str(r.get("language") or "") == "hi" else ""
                turn = "—" if _isna(r["turn"]) else int(r["turn"])
                h.append(f'<tr><td class="tc">{esc(cid) if i == 0 else ""}</td><td class="n">{turn}</td>'
                         f'<td class="prose"><a href="#q-{esc(r["tc_no"])}">{esc(r["tc_no"])}</a> · {esc(str(r.get("question", ""))[:120])}{lang_note}</td>'
                         + "".join(f'<td class="n">{_mark(r.get(k), HI, LO)}</td>' for k, _ in kcols)
                         + f'<td class="n">{_mark(r.get("brief_score"), HI, LO)}</td><td class="n">{fu_cell}</td></tr>')
        rnote = "RAGAS scores each turn against the follow-up's standalone meaning." + (
            f" With RAGAS cut to {scope}, a turn outside it has faithfulness only: the share of the reply's "
            "statements that turn's retrieved passages back." if scope else "")
        h.append('</tbody></table></div><div class="note pad">Each window is one chat: every turn was sent with the whole '
                 'thread so far, as the UI does, and no "Get detailed answer" call was made. Answer is the judge\'s five criteria on '
                 'that turn\'s reply; Follow-up (0–5, turns 2 on) is whether the reply read the follow-up in the light of the '
                 f'conversation (BRD FR-LCF-002). {esc(rnote)}</div></div></div>')

    # ---- row 3: retrieval · weaker · divergence -------------------------------
    h.append('<div class="grid">')
    if "n_contexts" in df.columns:
        nc = pd.to_numeric(df["n_contexts"], errors="coerce").dropna()
        thin = df[pd.to_numeric(df["n_contexts"], errors="coerce") < 3]
        if len(nc):
            h.append(f'<div class="panel c6"><div class="ph"><span>Retrieval depth</span><span class="r">chunks per question</span></div>'
                     f'<div class="pb tight"><table><tbody>'
                     f'<tr><td>Minimum</td><td class="n">{int(nc.min())}</td></tr>'
                     f'<tr><td>Median</td><td class="n">{int(nc.median())}</td></tr>'
                     f'<tr><td>Mean</td><td class="n">{nc.mean():.1f}</td></tr>'
                     f'<tr><td>Maximum</td><td class="n">{int(nc.max())}</td></tr>'
                     f'<tr><td>Under three chunks</td><td class="n"><span class="mk {"v" if len(thin) else "f"}">{len(thin)}</span></td></tr>'
                     f'</tbody></table></div>')
            if len(thin):
                h.append(f'<div class="note pad"><b>{", ".join(esc(t) for t in thin["tc_no"])}</b>: too few chunks for '
                         f'faithfulness or the context metrics to mean much. Read a low score there as a retrieval failure.</div>')
            h.append('</div>')
    if "which_answer_is_weaker" in df.columns:
        w = df["which_answer_is_weaker"].fillna("").astype(str).str.strip().str.lower()
        counts = w[w != ""].value_counts()
        nd_ = int(counts.get("detailed", 0))
        h.append(f'<div class="panel c6"><div class="ph"><span>Weaker answer, per the judge</span><span class="r">of {n}</span></div>'
                 f'<div class="pb tight"><table><tbody>'
                 f'<tr><td>Detailed is weaker</td><td class="n"><span class="mk {"v" if nd_ else "z"}">{nd_}</span></td></tr>'
                 f'<tr><td>Brief is weaker</td><td class="n"><span class="mk z">{int(counts.get("brief", 0))}</span></td></tr>'
                 f'<tr><td>Equivalent</td><td class="n"><span class="mk z">{int(counts.get("equivalent", 0))}</span></td></tr>'
                 f'</tbody></table></div><div class="note pad">Layering value asks whether the detailed answer adds provisions, '
                 f'citations or qualifications the brief one lacked.</div></div>')
    h.append('</div>')
    h += _disagreements(df, esc, HI, LO, scope)

    # ---- row 4: violations (full width) ----------------------------------------
    if viol:
        h.append(f'<div class="grid"><div class="panel c12"><div class="ph"><span>Regulatory currency violations</span>'
                 f'<span class="r">{len(viol)} across {tcs_hit} questions · the defect RAGAS cannot see: faithfulness rewards '
                 f'reproducing a superseded chunk accurately</span></div><div class="pb tight"><table><thead><tr>'
                 f'<th style="width:80px">Q</th><th style="width:80px">Answer</th><th>Presented as current</th></tr></thead><tbody>')
        for tc, side, v in sorted(viol, key=lambda x: (int(x[0].split("Q")[1]), x[1])):
            h.append(f'<tr><td class="tc">{esc(tc)}</td><td>{side}</td><td class="prose">{esc(v)}</td></tr>')
        h.append('</tbody></table></div></div></div>')

    # ---- row 5: key findings ---------------------------------------------------
    finds = []
    if not _isna(brief_avg) and not _isna(det_avg):
        if brief_avg - det_avg > 0.05:
            finds.append(("bad", f"The brief answer scores higher than the detailed one, {brief_avg:.3f} against {det_avg:.3f}. "
                                 f"Asking for more detail currently makes the answer worse on the regulatory criteria."))
        elif det_avg - brief_avg > 0.05:
            finds.append(("", f"The detailed answer scores higher than the brief one, {det_avg:.3f} against {brief_avg:.3f}, as intended."))
    if "which_answer_is_weaker" in df.columns:
        nd_ = int((df["which_answer_is_weaker"].fillna("").astype(str).str.lower() == "detailed").sum())
        if nd_:
            finds.append(("bad", f"The judge named the detailed answer the weaker of the two on {nd_} of {n} questions."))
    if viol:
        finds.append(("bad", f"{len(viol)} instruments presented as operative that are not, across {tcs_hit} questions; "
                             f"{n_det_v} of them in the detailed answer."))
    if "divergence_flag" in df.columns:
        fl = df["divergence_flag"].fillna("").astype(str)
        if (fl != "").any():
            n_law = int((df.get("divergence_cause", pd.Series(dtype=str)) == DIVERGENCE_CAUSES["law_not_in_force"]).sum())
            finds.append(("bad" if n_law else "", f"RAGAS and the judge disagree on {int((fl != '').sum())} answer questions: one "
                          f"fails the answer and the other does not. On {n_law} the judge fails it for stating law no longer "
                          f"in force, which RAGAS cannot see. Each is explained under Where RAGAS and the judge disagree."))
    if "n_contexts" in df.columns:
        thin = df[pd.to_numeric(df["n_contexts"], errors="coerce") < 3]
        if len(thin):
            finds.append(("", f"{len(thin)} question(s) retrieved fewer than three chunks ({', '.join(esc(t) for t in thin['tc_no'])}); "
                              f"their retrieval-based metrics should not be read as answer quality."))
    cr = m("context_recall")
    if not _isna(cr) and cr < LO:
        finds.append(("", f"Context recall averages {cr:.3f}{f' on {esc(scope)}' if scope else ''}: retrieval is not surfacing much of what the reference needs, "
                          f"which caps answer correctness however well the answer is written."))
    if not _isna(layering) and layering < 3.0:
        finds.append(("", f"Mean layering value is {layering:.2f} of 5: on average the detailed answer adds little the brief one did not carry."))
    nd_ = int(is_dec(df).sum())
    if nd_:
        finds.append(("", f"{nd_} question(s) expect a decline or a request for the missing particular. They have "
                          f"their own check and are left out of the RAGAS, brief and detailed averages."))
        failed = [str(r["tc_no"]) for _, r in df[is_dec(df)].iterrows()
                  if "Fail" in (r.get("decline_brief_status"), r.get("decline_detailed_status"))]
        if failed:
            finds.append(("bad", f"The decline check fails on {len(failed)} of {nd_} decline questions "
                                 f"({', '.join(esc(t) for t in failed)})."))
    if "ragas_missing_metrics" in df.columns:
        miss = df[df["ragas_missing_metrics"].fillna("").astype(str).str.strip() != ""]
        if len(miss):
            finds.append(("bad", f"{len(miss)} row(s) still have a RAGAS metric missing after the retry pass "
                                 f"({', '.join(esc(t) for t in miss['tc_no'])}); their composite is renormalised over fewer metrics."))
    if finds:
        h.append('<div class="grid"><div class="panel c12"><div class="ph"><span>Key findings</span>'
                 '<span class="r">derived from this run · one run is one sample</span></div><ul class="finds">')
        for cls, txt in finds:
            h.append(f'<li class="{cls}">{txt}</li>')
        h.append('</ul></div></div>')

    # ---- row 5b: what the evaluation itself spent ---------------------------------
    if tok:
        h.append('<div class="grid"><div class="panel c12"><div class="ph"><span>Tokens spent by this evaluation</span>'
                 '<span class="r">Bedrock, as billed · re-runs included</span></div><div class="pb tight"><table><thead><tr>'
                 '<th>Step</th><th class="n">Calls</th><th class="n">Input</th><th class="n">Output</th>'
                 '<th class="n">Total</th><th class="n">Per question</th></tr></thead><tbody>')
        for step, calls, i_, o_, tot, pq in token_rows(tok):
            b0, b1 = ("<b>", "</b>") if step == "total" else ("", "")
            h.append(f'<tr><td>{b0}{esc(step)}{b1}</td>' + "".join(
                f'<td class="n">{b0}{"—" if v is None else f"{v:,}"}{b1}</td>' for v in (calls, i_, o_, tot, pq)) + '</tr>')
        h.append(f'</tbody></table></div><div class="note pad">Counted from Bedrock\'s own figure on every reply, '
                 f'including replies that failed to parse and the RAGAS NaN-retry passes. Output tokens include the judge '
                 f'model\'s hidden thinking. Not counted: {esc(tok.get("not_counted", TU.NOT_COUNTED))}. '
                 f'Per-step entries are in artifacts/token_usage.json; per-question judge spend is in judge_results.csv.</div></div></div>')

    # ---- row 6: the question ledger --------------------------------------------
    h.append(f'<div class="grid"><div class="panel c12 ledger"><div class="ph"><span>All questions</span>'
             f'<span class="r" style="display:flex;gap:14px;align-items:center">{n}, weakest detailed answer first'
             f'<span class="tools"><button type="button" data-open="1">Expand all</button>'
             f'<button type="button" data-open="0">Collapse all</button></span></span></div>'
             f'<div class="cols"><span></span><span>Question</span><span class="marks"><span>RAGAS</span><span>Brief</span><span>Detailed</span></span></div>')
    sort_key = "detailed_score" if "detailed_score" in df.columns else ("ragas_score" if "ragas_score" in df.columns else "tc_no")
    order = df[sort_key] if sort_key in df.columns else df["tc_no"]
    if "decline_detailed_score" in df.columns and sort_key == "detailed_score":
        order = order.fillna(df["decline_detailed_score"])
    for _, r in df.loc[order.sort_values(ascending=True, na_position="last").index].iterrows():
        tc, q = str(r["tc_no"]), str(r.get("question", ""))
        p, j = prep.get(tc, {}), jud.get(tc, {})
        row_dec = str(r.get("expected_behaviour", "")) == "decline"
        keys = (("ragas_score", "decline_brief_score", "decline_detailed_score") if row_dec
                else ("ragas_score", "brief_score", "detailed_score"))
        marks = "".join(_mark(r.get(k), HI, LO) if k in df.columns else '<span class="mk z">—</span>'
                        for k in keys)
        h.append(f'<details class="q" id="q-{esc(tc)}"><summary><span class="qid">{esc(tc)}</span><span class="qtx">{esc(q)}</span>'
                 f'<span class="marks">{marks}</span></summary><div class="qbody">')
        flag = str(r.get("divergence_flag", "") or "")
        if flag and flag.lower() != "nan":
            h.append(f'<div class="ev disagree"><div class="hd"><span>RAGAS and the judge disagree: {esc(flag)}</span></div>'
                     f'<div class="bd">{esc(r.get("divergence_reason", ""))}</div></div>')
        ba, da = p.get("brief_answer") or "", p.get("answer") or ""
        if p.get("conversation"):
            # one turn of a chat window: the thread it was asked in, then the single reply
            hist = p.get("history") or []
            if hist:
                h.append(f'<div class="ev"><div class="hd"><span>Conversation so far · window {esc(p["conversation"])}, '
                         f'turn {esc(p.get("turn", ""))}</span><span class="len">{len(hist) // 2} earlier turn(s)</span></div><div class="bd">'
                         + "\n\n".join(("USER: " if m.get("role") == "user" else "CHATBOT: ") + md(m.get("content", "")) for m in hist)
                         + '</div></div>')
            if p.get("question_standalone"):
                h.append(f'<div class="note" style="padding:6px 0 8px">Meaning in context: {esc(p["question_standalone"])}</div>')
            h.append(f'<div class="pair"><div class="ev brief"><div class="hd"><span>Reply, turn {esc(p.get("turn", ""))}</span>'
                     f'<span class="len">{len(da):,} characters</span></div><div class="bd">{md(da)}</div></div></div>')
        elif ba or da:
            h.append('<div class="pair">')
            if ba:
                h.append(f'<div class="ev brief"><div class="hd"><span>Brief answer</span><span class="len">{len(ba):,} characters</span></div><div class="bd">{md(ba)}</div></div>')
            if da:
                h.append(f'<div class="ev det"><div class="hd"><span>{esc(str(p.get("answer_kind", "detailed")).capitalize())} answer</span>'
                         f'<span class="len">{len(da):,} characters</span></div><div class="bd">{md(da)}</div></div>')
            h.append('</div>')
        gt_txt = p.get("ground_truth") or ""
        if gt_txt:
            h.append(f'<details class="sub"><summary>Reference, corpus-verified ground truth · {len(gt_txt.split()):,} words</summary><div class="bd">{esc(gt_txt)}</div></details>')
        ctxs = p.get("contexts") or []
        if ctxs:
            joined = "\n\n".join(f"[{i}] {c}" for i, c in enumerate(ctxs, 1))
            h.append(f'<details class="sub"><summary>Retrieved chunks · {len(ctxs)}</summary><div class="bd">{esc(joined)}</div></details>')
        if j is not None and len(j):
            rows_j = []
            for crit in PAIRED + DECLINE:
                for side in ("brief", "detailed"):
                    sc, ju = j.get(f"{crit}_{side}"), str(j.get(f"{crit}_{side}_justification", "") or "")
                    ju = "" if ju.lower() == "nan" else ju
                    if _isna(sc) and not ju.strip():
                        continue
                    rows_j.append(f'<tr><td>{esc(crit.replace("_"," "))}</td><td>{side}</td><td class="n">{_mark(sc, HI, LO, 5.0, "{:.0f}")}</td><td class="prose">{esc(ju)}</td></tr>')
            for side in ("brief", "detailed"):
                fb = str(j.get(f"fabrications_{side}", "") or "")
                if fb.strip() and fb.lower() != "nan":
                    rows_j.append(f'<tr><td><b>invented content</b></td><td>{side}</td><td class="n">—</td><td class="prose">{esc(fb)}</td></tr>')
            lv, lj = j.get("layering_value"), str(j.get("layering_value_justification", "") or "")
            if lj.strip() or not _isna(lv):
                rows_j.append(f'<tr><td><b>layering value</b></td><td>both</td><td class="n">{_mark(lv, HI, LO, 5.0, "{:.0f}")}</td><td class="prose">{esc(lj)}</td></tr>')
            fv, fj = j.get("followup_resolution"), str(j.get("followup_resolution_justification", "") or "")
            if not _isna(fv) or (fj.strip() and fj.lower() != "nan"):
                rows_j.append(f'<tr><td><b>follow-up resolution</b></td><td>turn</td><td class="n">{_mark(fv, HI, LO, 5.0, "{:.0f}")}</td><td class="prose">{esc(fj)}</td></tr>')
            if rows_j:
                h.append('<h3>Judge reasoning</h3><table><thead><tr><th>Criterion</th><th>Answer</th><th class="n">Score</th><th>Why</th></tr></thead><tbody>'
                         + "".join(rows_j) + '</tbody></table>')
            rem = str(j.get("overall_remarks", "") or "").strip()
            if rem:
                h.append(f'<div class="ev remark" style="margin-top:10px"><div class="hd"><span>Judge, overall</span></div><div class="bd">{esc(rem)}</div></div>')
        cells = [f'<td class="n">{_mark(r.get(c), HI, LO)}</td>' for c in config.RAGAS_SCORING_WEIGHTS if c in df.columns]
        if cells:
            heads = "".join(f'<th class="n">{esc(c.replace("_", " "))}</th>' for c in config.RAGAS_SCORING_WEIGHTS if c in df.columns)
            h.append(f'<h3>RAGAS</h3><table><thead><tr>{heads}</tr></thead><tbody><tr>{"".join(cells)}</tr></tbody></table>')
        chips = []
        tier_v = str(r.get("tier", "") or p.get("tier", "") or "").strip()
        if tier_v and tier_v.lower() != "nan":
            chips.append(f'<span class="chip">tier {esc(tier_v)} · {esc(config.GT_TIER_NAMES.get(tier_v, ""))}</span>')
        lang_v = str(r.get("language", "") or p.get("language", "") or "").strip()
        if lang_v and lang_v not in ("nan", "en"):
            src_tc = str(r.get("derived_from", "") or p.get("derived_from", "") or "").strip()
            link = f' · English original <a href="#q-{esc(src_tc)}">{esc(src_tc)}</a>' if src_tc and src_tc != "nan" else ""
            chips.append(f'<span class="chip">{"Hindi" if lang_v == "hi" else esc(lang_v)}{link}</span>')
        conv_v = str(r.get("conversation", "") or p.get("conversation", "") or "").strip()
        if conv_v and conv_v != "nan":
            turn_v = str(r.get("turn", "") or p.get("turn", "") or "").split(".")[0]
            chips.append(f'<span class="chip">conversation {esc(conv_v)} · turn {esc(turn_v)} · one chat window, no detailed call</span>')
        beh_v = str(r.get("expected_behaviour", "") or p.get("expected_behaviour", "") or "").strip()
        if beh_v and beh_v.lower() != "nan" and beh_v != "answer":
            chips.append(f'<span class="chip warn">expected behaviour: {esc(beh_v.replace("_", " "))}</span>')
        if beh_v == "decline":
            chips.append('<span class="chip">decline check: scored on the four decline criteria, not by RAGAS; '
                         'the Brief and Detailed marks above are the decline check</span>')
        miss_v = str(r.get("ragas_missing_metrics", "") or "").strip()
        if miss_v and miss_v.lower() != "nan":
            chips.append(f'<span class="chip warn">RAGAS metric missing after retries: {esc(miss_v.replace("_", " "))}</span>')
        if faith_only(r):
            chips.append('<span class="chip">RAGAS scored this question on faithfulness only: no RAGAS composite, '
                         'and the other four metrics were not run</span>')
        elif tc in named:
            chips.append('<span class="chip">RAGAS ran every metric on this question as a named edge case, '
                         'outside the tiers it covers in full</span>')
        if p.get("brief_contexts"):
            chips.append(f'<span class="chip">brief call retrieved {len(p["brief_contexts"])} different chunks, shown to the judge</span>')
        js = r.get("judge_samples")
        if not _isna(js) and float(js) > 1:
            sb, sd = r.get("judge_spread_brief"), r.get("judge_spread_detailed")
            chips.append(f'<span class="chip">judge {int(js)} passes · max spread brief {"—" if _isna(sb) else f"{float(sb):g}"}, detailed {"—" if _isna(sd) else f"{float(sd):g}"} of 5</span>')
        conf = r.get("bot_confidence")
        if not _isna(conf):
            chips.append(f'<span class="chip{" warn" if float(conf) < 0.5 else ""}">bot confidence {conf}{", flagged low by the bot itself" if float(conf) < 0.5 else ""}</span>')
        if "n_contexts" in df.columns and not _isna(r.get("n_contexts")):
            k = int(r["n_contexts"])
            chips.append(f'<span class="chip{" warn" if k < 3 else ""}">{k} chunk{"s" if k != 1 else ""} retrieved</span>')
        if chips:
            h.append(f'<p style="margin-top:10px">{"".join(chips)}</p>')
        h.append('</div></details>')
    h.append('</div></div>')

    h.append(f'<footer>NMC RAGAS evaluation pipeline · run {esc(run_dir.name)} · RAGAS and the regulatory judge are reported '
             f'side by side and never blended into one score.</footer></div>'
             f'<script>document.querySelectorAll(".ledger .tools button").forEach(function(b){{'
             f'b.addEventListener("click",function(){{var open=b.dataset.open==="1";'
             f'b.closest(".ledger").querySelectorAll("details").forEach(function(d){{d.open=open;}});}});}});'
             f'function openHash(){{var el=document.getElementById(decodeURIComponent(location.hash.slice(1)));'
             f'if(el&&el.tagName==="DETAILS"){{el.open=true;el.scrollIntoView();}}}}'
             f'window.addEventListener("hashchange",openHash);openHash();'
             f'</script></body></html>')
    out_path.write_text("".join(h), encoding="utf-8")
    return out_path


def generate_report(run_dir: Path = None):
    if run_dir is None:
        run_dir = config.get_run_dir(force_new=False)
    artifacts = run_dir / "artifacts"
    scores_path = artifacts / "combined_scores.csv"
    if not scores_path.exists():
        raise SystemExit(f"Missing {scores_path} - run score_and_status.py first")

    df = pd.read_csv(scores_path)
    prepared = json.load(open(artifacts / "prepared_dataset.json", encoding="utf-8"))
    judge_path = artifacts / "judge_results.csv"
    judge_df = pd.read_csv(judge_path) if judge_path.exists() else None

    reports = run_dir / "reports"
    reports.mkdir(exist_ok=True)
    x = write_xlsx(df, prepared, judge_df, run_dir, reports / "NMC_Chatbot_Evaluation_Report.xlsx")
    print(f"  Saved: {x}")
    h = write_html(df, run_dir, reports / "NMC_Chatbot_Evaluation_Report.html",
                   prepared=prepared, judge_df=judge_df)
    print(f"  Saved: {h}")
    return x, h


if __name__ == "__main__":
    print("=" * 60)
    print("STEP 5: Generate Report")
    print("=" * 60)
    generate_report()
