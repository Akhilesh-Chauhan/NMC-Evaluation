# -*- coding: utf-8 -*-
"""
Trace every hard token in every reference to a cited corpus page.

A "hard token" is anything a reviewer would check first: a date, a rupee or dollar amount, a
percentage, a clause / section / regulation number, a notification or file number, a gazette
number, or a figure with a unit (beds, seats, years, days, attempts...). For each entry the token
is searched on the entry's cited pages; if absent, in the entry's cited files; if still absent,
across the whole corpus. Matching is tolerant of the corpus's OCR habits (a comma with no space
after it, a space inside a file number, a missing space after an ordinal).

The output is a report, not a gate: a token can legitimately be absent (a duration derived from two
dates, a repeal verified outside the corpus) - but each such case should be explainable, and the
report is what the explanation is written against. Run it before every freeze.

    python scripts/ground_truth/audit_reference_tokens.py [--gt-version v3] [--core-only] [--show-uncited]
"""
import re
import sys
import json
import argparse
from pathlib import Path

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "config.py").exists())))
import config as C
from scripts.common import cited_contexts as CC
MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
MON = {m: i for i, m in enumerate(MONTHS.lower().split("|"), 1)}
MONABBR = {m[:3]: i for m, i in MON.items()}
CITE_RE = re.compile(r'^(\S.*?)\s+p\.(\d+)$')


def norm(s):
    s = s.lower()
    s = s.replace("₹", "rs ").replace("inr ", "rs ").replace("rs.", "rs ").replace("rupees", "rs")
    s = re.sub(r"[‘’´`]", "'", s)
    s = re.sub(r"[“”]", '"', s)
    s = re.sub(r"[–—−]", "-", s)
    s = re.sub(r"(?<=\d),(?=\d)", "", s)            # 3,54,000 -> 354000
    s = re.sub(r"(?<=\d)\s+(?=\d{3}\b)", "", s)     # OCR "3 54 000"
    s = re.sub(r"\b([a-z]{1,4})\.\s+(?=\d)", r"\1.", s)   # "U. 11022" / "Cdn. 19012" / "R. 11061"
    s = re.sub(r"(?<=[a-z])\s+-\s*(?=\d)", "-", s)  # "U -14021"
    s = re.sub(r"(?<=\d)(st|nd|rd|th)(?=[a-z])", r"\1 ", s)  # "29thdecember" -> "29th december"
    s = re.sub(r",(?=\S)", ", ", s)                 # "february,2002" -> "february, 2002"
    s = re.sub(r"\s+", " ", s)
    return s


def date_variants(d, m, y):
    out = set()
    mname = [k for k, v in MON.items() if v == m][0]
    for dd in {str(d), f"{d:02d}"}:
        for sfx in ("", "st", "nd", "rd", "th"):
            out.add(f"{dd}{sfx} {mname} {y}")
            out.add(f"{dd}{sfx} {mname}, {y}")
            out.add(f"{dd}{sfx} {mname[:3]} {y}")
            out.add(f"{dd}{sfx} {mname[:3]}. {y}")
            out.add(f"{dd}{sfx} {mname[:3]}, {y}")
        out.add(f"{mname} {dd}, {y}")
        out.add(f"{mname} {dd} {y}")
        for mm in {str(m), f"{m:02d}"}:
            for sep in (".", "-", "/"):
                out.add(f"{dd}{sep}{mm}{sep}{y}")
    out.add(f"{y}-{m:02d}-{d:02d}")
    return {norm(v) for v in out}


PATTERNS = {
    "date": re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(%s|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\.?,?\s+(\d{4})\b" % MONTHS, re.I),
    "date_us": re.compile(r"\b(%s)\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b" % MONTHS, re.I),
    "date_num": re.compile(r"\b(\d{1,2})[./-](\d{1,2})[./-](\d{4})\b"),
    "money": re.compile(r"(?:Rs\.?|₹|INR|USD|US\$|\$)\s?[\d,]+(?:\.\d+)?", re.I),
    "percent": re.compile(r"\b\d+(?:\.\d+)?\s?(?:%|per cent|percent)", re.I),
    "clause": re.compile(r"\b(?:Sections?|Sec\.|Regulations?|Reg\.|Clauses?|Rules?|Paras?|Paragraphs?|Chapters?|Schedules?|Tables?|Appendix|Annexure)\s+([IVX]+|\d+(?:\.\d+)*)(?:\s?\([a-z0-9]{1,4}\))*", re.I),
    "unit": re.compile(r"(?<!Step )\b\d+(?:\.\d+)?\s?(?:beds?|seats?|years?|months?|days?|hours?|weeks?|km|kms|acres?|sq\.?\s?(?:m|ft|metres?|meters?)|students?|attempts?|posts?|credit hours?|marks?)\b", re.I),
    "file_no": re.compile(r"\b(?:F\.\s?)?(?:No\.?\s?)?[A-Z]{1,4}[.-]?\s?\d{4,6}/[A-Za-z0-9()./-]+(?:-[A-Za-z]+)?"),
    "gazette": re.compile(r"\bCG-DL-E-\d+-\d+\b|\bG\.?S\.?R\.?\s?\d+\s?\(E\)|\bS\.?O\.?\s?\d+\s?\(E\)", re.I),
    "word_unit": re.compile(r"\b(?:one|two|three|four|five|six|seven|eight|nine|ten|twelve|fifteen|twenty|thirty|sixty|ninety|hundred)\s?(?:\(\d+\)\s?)?(?:beds?|seats?|years?|months?|days?|hours?|weeks?|attempts?|semesters?|per cent|lakh|thousand)\b", re.I),
}
NUM_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
             "ten": 10, "twelve": 12, "fifteen": 15, "twenty": 20, "thirty": 30, "sixty": 60, "ninety": 90, "hundred": 100}


def extract(text):
    toks, seen = [], set()
    for kind, rx in PATTERNS.items():
        for m in rx.finditer(text):
            surf = m.group(0).strip()
            key = (kind, norm(surf))
            if key in seen:
                continue
            seen.add(key)
            var = {norm(surf)}
            try:
                if kind == "date":
                    var = date_variants(int(m.group(1)), MONABBR[m.group(2).lower()[:3]], m.group(3))
                elif kind == "date_us":
                    var = date_variants(int(m.group(2)), MONABBR[m.group(1).lower()[:3]], m.group(3))
                elif kind == "date_num":
                    d, mo, y = int(m.group(1)), int(m.group(2)), m.group(3)
                    if 1 <= mo <= 12 and 1 <= d <= 31:
                        var = date_variants(d, mo, y)
                elif kind == "percent":
                    n = re.match(r"[\d.]+", surf).group(0)
                    var = {norm(x) for x in (f"{n}%", f"{n} %", f"{n} per cent", f"{n} percent", f"{n}per cent")}
                elif kind == "money":
                    var = {norm(re.search(r"[\d,]+(?:\.\d+)?", surf).group(0).replace(",", ""))}
                elif kind == "unit":
                    n = re.match(r"[\d.]+", surf).group(0)
                    unit = surf[len(n):].strip()
                    u1 = re.sub(r"s$", "", unit)
                    var = {norm(x) for x in (f"{n} {unit}", f"{n}{unit}", f"{n} ({n}) {unit}", f"{n} {u1}",
                                             f"{n} ({n}) {u1}")}
                    if n.isdigit():
                        var.add(norm(f"{n} ({int(n):02d}) {u1}"))
                    if unit.lower() in ("per cent", "percent"):
                        var |= {norm(f"{n}%"), norm(f"{n} %")}
                    if len(n.replace(".", "")) >= 3:
                        var.add(norm(n))
                elif kind == "word_unit":
                    w = surf.split()[0].lower()
                    unit = re.sub(r"^\(\d+\)\s?", "", " ".join(surf.split()[1:]))
                    u1 = re.sub(r"s$", "", unit)
                    n = NUM_WORDS.get(w)
                    var = {norm(surf), norm(f"{w} {unit}"), norm(f"{w} {u1}")}
                    if n:
                        for uu in (unit, u1):
                            var |= {norm(x) for x in (f"{n} {uu}", f"{w} ({n}) {uu}", f"{w} ({n:02d}) {uu}",
                                                      f"{n}{uu}", f"{w}({n}) {uu}", f"{w}({n:02d}) {uu}")}
                        if unit.lower() in ("per cent", "percent"):
                            var |= {norm(f"{n}%"), norm(f"{n} %")}
                elif kind == "clause":
                    num, word = m.group(1), surf.split()[0]
                    var = {norm(surf)}
                    base = re.sub(r"s$", "", word.lower())
                    for alt in (base, base + "s", base[:3] + ".", base[:4] + "."):
                        var.add(norm(f"{alt} {surf[len(word):].strip()}"))
                elif kind == "file_no":
                    core = re.sub(r"^(F\.\s?)?(No\.?\s?)?", "", surf).rstrip(").,;:")
                    var = {norm(surf), norm(core), norm(core.replace(".", "-", 1)), norm(core.replace("-", ".", 1)),
                           norm(core.replace(" ", ""))}
                elif kind == "gazette":
                    num = re.search(r"\d+", surf).group(0)
                    var = {norm(x) for x in (surf, f"g.s.r. {num}(e)", f"g.s.r. {num} (e)", f"g.s.r {num}(e)",
                                             f"gsr {num}(e)", f"g.s.r.{num}(e)", f"gsr {num} (e)", f"{num}(अ)")}
            except Exception:
                pass
            toks.append((kind, surf, var))
    return toks


def main():
    ap = argparse.ArgumentParser(description="Trace reference figures, dates and numbers to cited corpus pages")
    ap.add_argument("--gt-version", default=None)
    ap.add_argument("--core-only", action="store_true", help="skip supporting_detail")
    ap.add_argument("--show-uncited", action="store_true", help="also list tokens that sit in an uncited corpus file")
    ap.add_argument("--skip-clauses", action="store_true", default=True,
                    help="clause numbers are rendered as bare headings in OCR text and mostly noise (default: skipped)")
    a = ap.parse_args()
    ver = a.gt_version or C.GROUND_TRUTH_VERSION
    gt = json.load(open(C.PROJECT_ROOT / "input" / "ground_truth" / ver / "ground_truth_dataset.json", encoding="utf-8"))
    maps, cache = CC.corpus_stem_map(), {}
    corpus = {}
    for fp in sorted(C.CORPUS_DIR.glob(C.CORPUS_GLOB)):
        cache[fp] = CC.load_pages(fp)
        corpus[fp] = norm("\n".join(cache[fp].values()))
    n_tok = 0
    nowhere, uncited = [], []
    for g in gt:
        files, pages = set(), []
        for cite in g["source_pages"].split(";"):
            m = CITE_RE.match(cite.strip())
            if not m:
                continue
            fp = CC.resolve_file(m.group(1).strip(), maps)
            if fp is None:
                continue
            files.add(fp)
            pages.append(cache[fp].get(int(m.group(2)), ""))
        hay_pages = norm("\n".join(pages))
        hay_files = norm("\n".join("\n".join(cache[fp].values()) for fp in files))
        parts = [("core", g["ground_truth"])] + ([] if a.core_only else [("supporting", g.get("supporting_detail", ""))])
        for where, txt in parts:
            for kind, surf, var in extract(txt or ""):
                if kind == "clause" and a.skip_clauses:
                    continue
                n_tok += 1
                if any(v in hay_pages for v in var) or any(v in hay_files for v in var):
                    continue
                hits = [fp.stem for fp, t in corpus.items() if any(v in t for v in var)]
                (uncited if hits else nowhere).append((g["tc_no"], where, kind, surf, hits[:3]))
    print(f"  {ver}: {len(gt)} entries, {n_tok} hard tokens checked against cited pages/files")
    print(f"  in an uncited corpus file: {len(uncited)}   not found anywhere: {len(nowhere)}")
    if nowhere:
        print("\n  NOT FOUND ANYWHERE IN THE CORPUS - each needs an explanation (OCR spelling, derived figure, verified outside the corpus):")
        for tc, where, kind, surf, _ in nowhere:
            print(f"    {tc:<8} {where:<10} {kind:<9} {surf}")
    if a.show_uncited and uncited:
        print("\n  IN AN UNCITED FILE - consider citing it:")
        for tc, where, kind, surf, hits in uncited:
            print(f"    {tc:<8} {where:<10} {kind:<9} {surf:<40} -> {hits}")


if __name__ == "__main__":
    main()
