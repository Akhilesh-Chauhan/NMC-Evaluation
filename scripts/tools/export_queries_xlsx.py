# -*- coding: utf-8 -*-
"""
Export the ground-truth question set to XLSX for review and circulation.

Three sheets: a summary of what the set is and how it is built; the new edge-case
queries with the design intent behind each (what it tests, and the hazard it is built
to catch); and the complete set for reference.

    python scripts/tools/export_queries_xlsx.py                     # v3, new queries from TC-Q45
    python scripts/tools/export_queries_xlsx.py --from 1 --out x.xlsx
"""
import sys
import json
import argparse
import collections
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.utils import get_column_letter

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "config.py").exists())))
import config as C

TIERS = {
    "A": ("Core", "The approved NMC query set plus the client's BoT testing-sheet queries."),
    "B": ("Supersession pairs", "Current instrument vs the one it replaced, where both are retrievable."),
    "C": ("Orphaned superseded", "Instruments superseded with no named successor - still retrievable, not current."),
    "D": ("Abeyance / deleted / drafts", "Suspended provisions, deleted clauses, and published drafts that are not law."),
    "E": ("Numeric & thresholds", "Figures, where the superseded volumes give different numbers."),
    "F": ("Multi-hop", "Answers requiring two to six instruments read together."),
    "G": ("UG vs PG", "Parallel instruments where applying the wrong one is an authority error."),
    "H": ("Ambiguity & refusal", "Out of scope, unanswerable, and false-premise questions."),
    "I": ("Temporal & currency", "'Latest', 'as of today', 'has X changed'."),
    "J": ("Language", "The same ten core questions in Hindi (Hindi reference) and Hinglish (English reference)."),
}

HDR_FILL = PatternFill("solid", fgColor="1F3864")
HDR_FONT = Font(color="FFFFFF", bold=True, size=11)
TITLE_FONT = Font(bold=True, size=14, color="1F3864")
BAND = PatternFill("solid", fgColor="EEF2F9")
THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
TOP_WRAP = Alignment(vertical="top", wrap_text=True)


def style_header(ws, row=1):
    for cell in ws[row]:
        if cell.value is None:
            continue
        cell.fill, cell.font = HDR_FILL, HDR_FONT
        cell.alignment = Alignment(vertical="center", wrap_text=True)
    ws.row_dimensions[row].height = 30


def write_table(ws, headers, widths, rows, band_from=2):
    ws.append(headers)
    style_header(ws)
    for i, r in enumerate(rows):
        ws.append(r)
        rownum = band_from + i
        for cell in ws[rownum]:
            cell.alignment = TOP_WRAP
            cell.border = BORDER
            if i % 2:
                cell.fill = BAND
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions


def build(gt_path, plan_path, start_tc, out_path):
    gt = json.load(open(gt_path, encoding="utf-8"))
    plan = {p["tc"]: p for p in json.load(open(plan_path, encoding="utf-8"))} \
        if Path(plan_path).exists() else {}
    num = lambda g: int(g["tc_no"].split("Q")[1])
    gt.sort(key=num)
    new = [g for g in gt if num(g) >= start_tc]

    wb = Workbook()

    # ---------------- Summary ----------------
    ws = wb.active
    ws.title = "Summary"
    ws["A1"] = "NMC Chatbot - Evaluation Question Set"
    ws["A1"].font = TITLE_FONT
    ws["A2"] = (f"Ground truth {C.GROUND_TRUTH_VERSION} | {len(gt)} questions | "
                f"{sum(len(g['ground_truth'].split()) for g in gt):,} words of reference answers | "
                f"{sum(len(g['source_pages'].split(';')) for g in gt):,} source citations")
    ws["A2"].font = Font(italic=True, color="555555")
    ws["A4"] = ("Every reference answer is verified claim by claim against the NMC corpus, and every "
                "citation resolves to a real document and a real page in it.")
    ws["A4"].alignment = Alignment(wrap_text=True, vertical="top")
    ws.merge_cells("A4:E4")
    ws.row_dimensions[4].height = 30

    ws["A6"] = "Why the set is built this way"
    ws["A6"].font = Font(bold=True, size=12)
    ws["A7"] = ("The core questions test whether the bot answers what it was built for. They do not test the "
                "failure mode manual evaluation actually found: the bot answering faithfully from an instrument "
                "that is no longer in force. Standard RAG metrics cannot catch that - faithfulness rewards "
                "accurately reproducing a superseded document. The other tiers exist to catch it.")
    ws["A7"].alignment = Alignment(wrap_text=True, vertical="top")
    ws.merge_cells("A7:E7")
    ws.row_dimensions[7].height = 58

    counts = collections.Counter(g.get("tier", "A") for g in gt)
    ws.append([])
    hdr_row = 10
    ws.cell(row=hdr_row, column=1, value="Tier")
    ws.cell(row=hdr_row, column=2, value="Name")
    ws.cell(row=hdr_row, column=3, value="Questions")
    ws.cell(row=hdr_row, column=4, value="What it tests")
    style_header(ws, hdr_row)
    r = hdr_row + 1
    for k in "ABCDEFGHI":
        if not counts.get(k):
            continue
        name, desc = TIERS[k]
        ws.cell(row=r, column=1, value=k)
        ws.cell(row=r, column=2, value=name)
        ws.cell(row=r, column=3, value=counts[k])
        ws.cell(row=r, column=4, value=desc)
        for c in range(1, 5):
            cell = ws.cell(row=r, column=c)
            cell.alignment = TOP_WRAP
            cell.border = BORDER
        r += 1
    ws.cell(row=r, column=2, value="TOTAL").font = Font(bold=True)
    ws.cell(row=r, column=3, value=sum(counts.values())).font = Font(bold=True)
    for col, w in zip("ABCD", (8, 30, 12, 82)):
        ws.column_dimensions[col].width = w

    # ---------------- New queries ----------------
    ws = wb.create_sheet("New Queries")
    rows = []
    for g in new:
        p = plan.get(g["tc_no"], {})
        tier = g.get("tier", p.get("tier", ""))
        rows.append([
            g["tc_no"],
            f"{tier} - {TIERS.get(tier, ('', ''))[0]}" if tier else "",
            g["question"],
            p.get("tests", ""),
            p.get("trap", ""),
            g["ground_truth"],
            g["source_pages"].replace("; ", ";\n"),
            len(g["ground_truth"].split()),
        ])
    write_table(
        ws,
        ["TC No.", "Tier", "Query", "What it tests",
         "Hazard it is built to catch", "Expected answer (corpus-verified)",
         "Source documents & pages", "Words"],
        [10, 26, 46, 46, 52, 100, 38, 8],
        rows,
    )

    # ---------------- Full set ----------------
    ws = wb.create_sheet("All Questions")
    rows = [[g["tc_no"],
             f"{g.get('tier','A')} - {TIERS.get(g.get('tier','A'), ('',''))[0]}",
             g["question"],
             len(g["ground_truth"].split()),
             len(g["source_pages"].split(";"))] for g in gt]
    write_table(ws, ["TC No.", "Tier", "Query", "Answer words", "Citations"],
                [10, 26, 96, 14, 11], rows)

    wb.save(out_path)
    return len(new), len(gt)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Export the question set to XLSX")
    ap.add_argument("--gt-version", default=None)
    ap.add_argument("--from", dest="start", type=int, default=45,
                    help="first TC number to treat as 'new' (default 45)")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()

    ver = a.gt_version or C.GROUND_TRUTH_VERSION
    base = C.PROJECT_ROOT / "input" / "ground_truth" / ver
    out = Path(a.out) if a.out else C.PROJECT_ROOT / f"NMC_Chatbot_Query_Set_{ver}.xlsx"
    n_new, n_all = build(base / "ground_truth_dataset.json", base / "build_plan.json", a.start, out)
    print(f"\n  Wrote {out.name}")
    print(f"    Summary      - tier breakdown")
    print(f"    New Queries  - {n_new} rows with design intent")
    print(f"    All Questions- {n_all} rows\n")
