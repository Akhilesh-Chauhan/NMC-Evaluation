# -*- coding: utf-8 -*-
"""
Helper library: resolve document citations to the exact corpus page text.

Parses citations of the form [Title](.../FILE.pdf) (Page N) and pulls the cited page out of
the local corpus. Page markers come in three styles across the corpus (see PAGE_MARKER), and
stems are resolved case-sensitively first because some stems differ only by case.

NOT part of the evaluation pipeline. The chatbot API returns its own retrieved chunks, so
contexts no longer have to be reconstructed from citations - see
scripts/tools/fetch_chatbot_responses.py. These helpers now serve ground-truth work:

    build_ground_truth.py   gathers source pages to synthesize reference answers
    fetch_missing_pdfs.py   finds cited documents absent from the corpus

Public helpers:
    corpus_stem_map()                    -> matchers over every corpus file
    resolve_file(stem, maps)             -> corpus Path for a cited filename stem
    stem_from_url(url)                   -> filename stem from a citation URL
    load_pages(path)                     -> {page_int: text}
    cited_contexts_for(answer, maps, ..) -> ([page texts], n_resolved, n_missed)
"""
import re
import sys
from pathlib import Path
from urllib.parse import unquote

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "config.py").exists())))
import config as C

# Match a markdown-linked URL terminated at ".pdf" (handles parentheses INSIDE the
# url, e.g. document%20(62).pdf, which a naive [^)]+ pattern truncates). The page
# reference that follows in a separate "(Page N)" is captured by scanning ahead.
URL_RE = re.compile(r'\]\(\s*(https?://\S+?\.pdf)', re.I)
PAGE_AHEAD = re.compile(r'\s*\(?\s*Pages?\s*([\d,\-\s]+)', re.I)
PAGE_NUMS = re.compile(r'\d+')


def _norm(s):
    return re.sub(r'[^a-z0-9]', '', s.lower())


def corpus_stem_map():
    """Return matchers over every corpus file:
       exact  : lowercased stem -> Path
       norm   : alnum-only stem -> Path
       normed : list of (alnum-only stem, Path) for prefix fallback
    """
    cased, exact, norm, normed = {}, {}, {}, []
    for fp in C.CORPUS_DIR.glob(C.CORPUS_GLOB):
        # Case-SENSITIVE map first. The corpus contains stems that differ only by case
        # (notice.md with 64 pages vs NOTICE.md with 1), and folding them into one
        # lowercased dict let whichever file glob returned last silently win.
        cased.setdefault(fp.stem, fp)
        exact.setdefault(fp.stem.lower(), fp)
        n = _norm(fp.stem)
        norm.setdefault(n, fp)
        normed.append((n, fp))
    return {'cased': cased, 'exact': exact, 'norm': norm, 'normed': normed}


def resolve_file(stem, maps):
    """Resolve a cited filename stem to a corpus Path, tolerating trailing spaces
    and suffixes like _compressed / _origin / _merged."""
    if stem in maps.get('cased', {}):          # exact spelling, including case
        return maps['cased'][stem]
    s = stem.lower()
    if s in maps['exact']:
        return maps['exact'][s]
    n = _norm(stem)
    if n in maps['norm']:
        return maps['norm'][n]
    # prefix fallback: corpus stem starts with the cited stem (or vice-versa)
    cands = [fp for cn, fp in maps['normed'] if cn.startswith(n) or n.startswith(cn)]
    if len(cands) == 1:
        return cands[0]
    if cands:                       # pick the closest by length
        return min(cands, key=lambda fp: abs(len(_norm(fp.stem)) - len(n)))
    return None


def stem_from_url(url):
    base = url.split('?')[0].rstrip('/').rsplit('/', 1)[-1]
    base = unquote(base)
    if base.lower().endswith('.pdf'):
        base = base[:-4]
    if base.lower().endswith('.md'):
        base = base[:-3]
    return base.strip()


# The corpus was extracted by more than one tool, so page markers come in three styles:
#   >>> PageNumber 3            (750 files)
#   > 📄 Page 3                 (40 files)
#   > Page 3                    (4 files)
#   <!-- page 3 | lang: en -->  (47 files, the Apr-Sep 2026 batch)
# Matching only the first silently returned an EMPTY page map for 45 files - including
# Ethics-Regulations-2002 and mci-regulations-2000, which the references cite heavily - so any
# page lookup against them failed without raising. The HTML-comment style arrived with a different
# extractor and would have failed the same way, so new styles get added here, not worked around.
PAGE_MARKER = re.compile(
    r'^\s*(?:>>>\s*PageNumber|>\s*(?:\U0001F4C4\s*)?Page|<!--\s*page)\s+(\d+)', re.I)


def load_pages(fp):
    """return {page_int: text}, tolerating every page-marker style in the corpus.

    A document with NO page markers at all is returned as a single page 1 rather than an
    empty dict. details_of_officers.md is an HTML table scraped from the website, not a PDF
    extract, so it has no pagination to find - and an empty dict made every page lookup
    against it fail while looking like a parser bug.
    """
    pages, cur, buf = {}, None, []
    for line in fp.read_text(encoding='utf-8', errors='ignore').splitlines():
        mk = PAGE_MARKER.match(line)
        if mk:
            if cur is not None:
                pages[cur] = '\n'.join(buf).strip()
            cur = int(mk.group(1))
            buf = []
        else:
            buf.append(line)
    if cur is not None:
        pages[cur] = '\n'.join(buf).strip()
    if not pages:                       # unpaginated document -> the whole thing is page 1
        whole = '\n'.join(buf).strip()
        if whole:
            pages[1] = whole
    return pages


def cited_contexts_for(answer, maps, page_cache, missing_log=None):
    contexts, resolved, missed = [], 0, 0
    seen = set()
    for m in URL_RE.finditer(answer):
        url = m.group(1)
        stem = stem_from_url(url)
        # page reference sits just after the closing ")" of the link
        tail = answer[m.end(): m.end() + 30]
        pm = PAGE_AHEAD.match(answer[m.end():]) or PAGE_AHEAD.search(tail)
        pagestr = pm.group(1) if pm else ''
        fp = resolve_file(stem, maps)
        if not fp:
            missed += 1
            if missing_log is not None:
                missing_log.add(stem)
            continue
        if fp not in page_cache:
            page_cache[fp] = load_pages(fp)
        pages = page_cache[fp]
        nums = [int(x) for x in PAGE_NUMS.findall(pagestr or '')]
        if not nums:                       # cited a doc without a page -> use whole doc (capped)
            nums = sorted(pages)[:2]
        for n in nums:
            key = (fp.name, n)
            if key in seen:
                continue
            seen.add(key)
            txt = pages.get(n)
            if not txt and pages:                       # cited page out of range ->
                nearest = min(pages, key=lambda p: abs(p - n))   # nearest real page
                txt = pages.get(nearest, '')
            if txt:
                contexts.append(f'[{fp.name} p.{n}] {txt}'[:6000])
                resolved += 1
            else:
                missed += 1
    return contexts, resolved, missed


if __name__ == '__main__':
    # Smoke test: report corpus coverage so a broken corpus path is obvious immediately.
    maps = corpus_stem_map()
    print(f'corpus: {C.CORPUS_DIR}')
    print(f'  files indexed : {len(maps["exact"])}')
    sample = sorted(maps['exact'])[:3]
    for stem in sample:
        fp = maps['exact'][stem]
        print(f'  {fp.name[:60]:<62} {len(load_pages(fp))} pages')
