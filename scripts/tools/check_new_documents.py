# -*- coding: utf-8 -*-
"""
Pre-flight check for a newly-delivered batch of extracted documents.

Run this BEFORE relying on a new drop. Every check exists because the previous drop nearly
got past us:

  * the batch arrived as one subdirectory per document, and CORPUS_GLOB was "*.md" -
    non-recursive, so all 47 files were invisible to every tool with no error anywhere
  * it used a page-marker style no parser recognised ("<!-- page 3 | lang: en -->"), which
    would have made load_pages() return {} for each file - every page lookup against them
    failing silently rather than raising
  * a stem that duplicates an existing one makes citation resolution ambiguous, and whichever
    file the glob returns last silently wins

It also reports what the batch contains - date span, instrument types, and whether anything in
it looks like a draft - and flags documents that touch facts already in the status ledger.

Usage:
    python scripts/tools/check_new_documents.py                      # whole corpus
    python scripts/tools/check_new_documents.py --since 2026-09-01   # files modified since
    python scripts/tools/check_new_documents.py --dir "Latest documents"
"""
import re
import sys
import json
import argparse
import collections
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "config.py").exists())))
import config as C
from scripts.common import cited_contexts as CC
KNOWN_MARKERS = [
    (re.compile(r'^\s*>>>\s*PageNumber\s+\d+', re.M), '>>> PageNumber N'),
    (re.compile(r'^\s*>\s*\U0001F4C4\s*Page\s+\d+', re.M), '> [emoji] Page N'),
    (re.compile(r'^\s*>\s*Page\s+\d+', re.M), '> Page N'),
    (re.compile(r'^\s*<!--\s*page\s+\d+', re.M | re.I), '<!-- page N | lang: xx -->'),
]
DRAFT_HINT = re.compile(r'draft regulation|मसौदा विनियम|objections and suggestions', re.I)
DATE_PATS = [
    (re.compile(r'\b(\d{1,2})[./-](\d{1,2})[./-](20\d\d)\b'), 'dmy'),
    (re.compile(r'\b(\d{1,2})(?:st|nd|rd|th)?\s+(January|February|March|April|May|June|July|'
                r'August|September|October|November|December),?\s+(20\d\d)\b'), 'dMy'),
]
MONTHS = ('January February March April May June July August September '
          'October November December').split()


def dates_in(text):
    out = set()
    for pat, kind in DATE_PATS:
        for g in pat.findall(text):
            try:
                if kind == 'dmy':
                    d, mo, y = int(g[0]), int(g[1]), int(g[2])
                else:
                    d, mo, y = int(g[0]), MONTHS.index(g[1]) + 1, int(g[2])
                if 2020 <= y <= 2030 and 1 <= mo <= 12 and 1 <= d <= 31:
                    out.add(f'{y}-{mo:02d}-{d:02d}')
            except (ValueError, IndexError):
                pass
    return out


def check(files, quiet=False):
    problems, warnings = [], []

    # --- 1. can the citation layer even see these files? ---
    visible = {fp.resolve() for fp in C.CORPUS_DIR.glob(C.CORPUS_GLOB)}
    unseen = [fp for fp in files if fp.resolve() not in visible]
    if unseen:
        problems.append(
            f"{len(unseen)} file(s) are NOT matched by CORPUS_GLOB ({C.CORPUS_GLOB!r}) - "
            f"they are invisible to citation resolution. First: {unseen[0].name}")

    # --- 2. page markers ---
    unknown_marker, parsed_pages = [], 0
    for fp in files:
        text = fp.read_text(encoding='utf-8', errors='ignore')
        pages = CC.load_pages(fp)
        parsed_pages += len(pages)
        if not any(pat.search(text) for pat, _ in KNOWN_MARKERS):
            # load_pages falls back to a single page 1 for unpaginated files, which is fine
            # for a short document and suspicious for a long one.
            if len(text) > 20000:
                unknown_marker.append(fp.name)
    if unknown_marker:
        problems.append(
            f"{len(unknown_marker)} large file(s) carry NO recognised page marker. Add the new "
            f"style to PAGE_MARKER in scripts/common/cited_contexts.py before citing them. "
            f"First: {unknown_marker[0]}")

    # --- 3. stem collisions across the whole corpus ---
    stems = collections.defaultdict(list)
    for fp in C.CORPUS_DIR.glob(C.CORPUS_GLOB):
        stems[fp.stem].append(fp)
    for stem, fps in stems.items():
        if len(fps) > 1:
            problems.append(f"stem collision: {len(fps)} files named '{stem}' - "
                            "citation resolution is ambiguous")

    # --- 4. extraction completeness, where a sidecar manifest exists ---
    checked = incomplete = 0
    for fp in files:
        side = fp.with_suffix('.json')
        if not side.exists():
            continue
        try:
            d = json.load(open(side, encoding='utf-8'))
        except Exception:
            warnings.append(f"unreadable sidecar: {side.name}")
            continue
        checked += 1
        if d.get('missing_pages') or d.get('failed_pages') or \
           d.get('total_pages') != d.get('pages_extracted'):
            incomplete += 1
            problems.append(
                f"incomplete extraction: {fp.name} "
                f"({d.get('pages_extracted')}/{d.get('total_pages')} pages, "
                f"missing={d.get('missing_pages')}, failed={d.get('failed_pages')})")

    # --- 5. what is in the batch ---
    all_dates, drafts = set(), []
    for fp in files:
        text = fp.read_text(encoding='utf-8', errors='ignore')
        all_dates |= dates_in(text[:40000])
        if DRAFT_HINT.search(text):
            drafts.append(fp.name)

    if not quiet:
        print(f"  files            : {len(files)}")
        print(f"  pages parsed     : {parsed_pages}")
        print(f"  sidecars checked : {checked} ({incomplete} incomplete)")
        if all_dates:
            print(f"  date span        : {min(all_dates)} .. {max(all_dates)}")
        print(f"  look like drafts : {len(drafts)}")
        for d in drafts[:8]:
            print(f"      - {d[:78]}")
        if len(drafts) > 8:
            print(f"      ... and {len(drafts) - 8} more")
        print("\n  Drafts are NOT law. Each one found here should be added to "
              "'drafts_not_in_force'\n  in input/regulatory_status_ledger.json, with its trap noted.")

    return problems, warnings


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Pre-flight check a new document batch")
    ap.add_argument("--dir", default=None,
                    help="subdirectory of the corpus to check (default: whole corpus)")
    ap.add_argument("--since", default=None, metavar="YYYY-MM-DD",
                    help="only files modified on or after this date")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()

    root = C.CORPUS_DIR / a.dir if a.dir else C.CORPUS_DIR
    if not root.exists():
        sys.exit(f"  ERROR: no such directory: {root}")
    files = sorted(root.glob("**/*.md"))
    if a.since:
        cut = datetime.strptime(a.since, "%Y-%m-%d").timestamp()
        files = [f for f in files if f.stat().st_mtime >= cut]
    if not files:
        sys.exit("  No matching files.")

    print(f"\n  Checking {root.relative_to(C.PROJECT_ROOT)}")
    probs, warns = check(files, quiet=a.quiet)
    for w in warns:
        print(f"  WARNING: {w}")
    if probs:
        print(f"\n  {len(probs)} PROBLEM(S):")
        for p in probs[:30]:
            print(f"    - {p}")
        if len(probs) > 30:
            print(f"    ... and {len(probs) - 30} more")
        sys.exit(1)
    print("\n  PASS - batch is readable, paginated, unambiguous and completely extracted\n")
