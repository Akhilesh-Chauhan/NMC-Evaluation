# -*- coding: utf-8 -*-
"""
Step 2 (API mode) - Ask the live NMC chatbot every approved query, capture its
answer + the sources it retrieved, and write artifacts/ragas_with_contexts.csv.

This replaces prepare_dataset.py + cited_contexts.py once the bot exposes an API:
questions and ground_truth come from artifacts/golden_dataset.csv, while the
answer and its contexts come straight from the API - so no answers are pasted by
hand and contexts no longer have to be reverse-engineered from the citations in
the answer text.

    python run_chatbot.py                 # ask all 32 queries
    python run_chatbot.py --tc TC-Q5      # re-ask one query
    python run_chatbot.py --reparse       # re-parse cached responses, no API calls
    python run_chatbot.py --workers 1     # serialise if the API rate-limits

Raw API responses are cached under artifacts/chatbot_raw/<tc_no>.json, so re-runs
and parser edits never re-query the bot.

Then:  RAGAS_MODE=full python run_ragas.py
"""
import os
import csv
import json
import time
import uuid
import random
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests

import config as C
import cited_contexts as CC

RAW_DIR = C.WORK_DIR / 'chatbot_raw'
GOLDEN_CSV = C.WORK_DIR / 'golden_dataset.csv'

API_URL = os.getenv('CHATBOT_API_URL', '')
API_TIMEOUT = int(os.getenv('CHATBOT_TIMEOUT', '120'))
MAX_RETRIES = int(os.getenv('CHATBOT_MAX_RETRIES', '4'))
# One fresh conversation per query by default: shared sessions let an earlier
# answer leak into a later one, which would invalidate per-query scoring.
FRESH_SESSION = os.getenv('CHATBOT_FRESH_SESSION', '1') != '0'
# 'detailed' mirrors the bot's "Get Detailed Answer"; 'brief' is the first reply.
ANSWER_KIND = os.getenv('CHATBOT_ANSWER_KIND', 'detailed')


# ===========================================================================
# ADAPTER - the only part that depends on the actual API. Fill in from the curl.
# ===========================================================================

def api_headers():
    """Headers from the curl's -H flags. Keep secrets in .env, not here."""
    h = {'Content-Type': 'application/json', 'Accept': 'application/json'}
    token = os.getenv('CHATBOT_AUTH_TOKEN', '')
    if token:
        h['Authorization'] = token if token.lower().startswith('bearer') else f'Bearer {token}'
    extra = os.getenv('CHATBOT_EXTRA_HEADERS', '')      # '{"X-Api-Key": "..."}'
    if extra:
        h.update(json.loads(extra))
    return h


def build_payload(question, session_id):
    """The curl's --data body, with the query substituted in."""
    return {
        'query': question,
        'session_id': session_id,
        'mode': ANSWER_KIND,
    }


def extract_answer(raw):
    """Pull the chatbot's answer text out of the parsed response."""
    for key in ('answer', 'response', 'output', 'text', 'message', 'result'):
        val = raw.get(key) if isinstance(raw, dict) else None
        if isinstance(val, str) and val.strip():
            return val.strip()
        if isinstance(val, dict):                        # e.g. {"response": {"text": ...}}
            for sub in ('text', 'content', 'answer'):
                if isinstance(val.get(sub), str) and val[sub].strip():
                    return val[sub].strip()
    raise ValueError(f'could not find answer text in response keys: '
                     f'{list(raw)[:12] if isinstance(raw, dict) else type(raw).__name__}')


def extract_sources(raw):
    """Return the sources the bot retrieved, as a list of dicts:
        {'text': <chunk text, if the API returns it>,
         'doc':  <document name / filename / url>,
         'page': <page number or None>}
    Any field may be missing; resolve_contexts() below copes with each case.
    """
    if not isinstance(raw, dict):
        return []
    blob = None
    for key in ('sources', 'citations', 'contexts', 'documents', 'retrieved', 'chunks'):
        if isinstance(raw.get(key), list) and raw[key]:
            blob = raw[key]
            break
    if blob is None:
        return []
    out = []
    for s in blob:
        if isinstance(s, str):
            out.append({'text': s, 'doc': None, 'page': None})
            continue
        out.append({
            'text': next((s.get(k) for k in ('text', 'content', 'chunk', 'page_content', 'snippet')
                          if isinstance(s.get(k), str) and s[k].strip()), None),
            'doc': next((s.get(k) for k in ('document', 'doc', 'source', 'file', 'filename', 'title', 'url')
                         if isinstance(s.get(k), str) and s[k].strip()), None),
            'page': next((s.get(k) for k in ('page', 'page_number', 'pageNo', 'page_num')
                          if s.get(k) is not None), None),
        })
    return out

# ======================= end of adapter =====================================


def ask(question, tc_no):
    """POST one query, with retries + backoff. Returns the parsed response."""
    if not API_URL:
        raise SystemExit('CHATBOT_API_URL is not set - add it to .env')
    session_id = str(uuid.uuid4()) if FRESH_SESSION else 'ragas-eval-shared'
    payload = build_payload(question, session_id)
    last = None
    for attempt in range(MAX_RETRIES):
        try:
            r = requests.post(API_URL, headers=api_headers(), json=payload, timeout=API_TIMEOUT)
            if r.status_code in (429, 502, 503, 504):
                raise RuntimeError(f'HTTP {r.status_code}')
            r.raise_for_status()
            try:
                return r.json()
            except ValueError:
                return {'answer': r.text}          # plain-text endpoint
        except Exception as e:
            last = e
            if attempt < MAX_RETRIES - 1:
                time.sleep(min(30, 2 ** attempt) + random.random())
    raise RuntimeError(f'{tc_no}: API failed after {MAX_RETRIES} attempts: {last}')


def resolve_contexts(answer, sources, maps, page_cache):
    """Turn the API's sources into RAGAS contexts (a list of strings).

    Three cases, best first:
      api-text  - the API returned the retrieved chunk text -> use it verbatim
      api-refs  - it returned doc+page refs -> pull those pages from the corpus
      cited     - it returned nothing usable -> fall back to parsing the answer's
                  own markdown citations (the old cited_contexts.py behaviour)
    """
    texts = [s['text'].strip() for s in sources if s.get('text') and s['text'].strip()]
    if texts:
        return [t[:6000] for t in texts], 'api-text'

    ctxs = []
    for s in sources:
        if not s.get('doc'):
            continue
        stem = CC.stem_from_url(s['doc']) if '/' in str(s['doc']) else str(s['doc']).rsplit('.', 1)[0]
        fp = CC.resolve_file(stem, maps)
        if not fp:
            continue
        if fp not in page_cache:
            page_cache[fp] = CC.load_pages(fp)
        pages = page_cache[fp]
        if s.get('page') is not None:
            try:
                n = int(str(s['page']).strip())
            except (TypeError, ValueError):
                n = None
            if n is not None:
                txt = pages.get(n) or (pages.get(min(pages, key=lambda p: abs(p - n))) if pages else '')
                if txt:
                    ctxs.append(f'[{fp.name} p.{n}] {txt}'[:6000])
                    continue
        for n in sorted(pages)[:2]:                    # doc cited without a page
            if pages[n]:
                ctxs.append(f'[{fp.name} p.{n}] {pages[n]}'[:6000])
    if ctxs:
        return ctxs, 'api-refs'

    ctxs, _, _ = CC.cited_contexts_for(answer, maps, page_cache)
    return ctxs, 'cited' if ctxs else 'none'


def load_queries(only_tc=None):
    if not GOLDEN_CSV.exists():
        raise SystemExit(f'Golden dataset not found: {GOLDEN_CSV}')
    rows = list(csv.DictReader(open(GOLDEN_CSV, encoding='utf-8')))
    if only_tc:
        rows = [r for r in rows if r['tc_no'] in only_tc]
        if not rows:
            raise SystemExit(f'No such tc_no in {GOLDEN_CSV.name}: {only_tc}')
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tc', nargs='*', help='only these TC numbers (e.g. --tc TC-Q5 TC-Q9)')
    ap.add_argument('--reparse', action='store_true', help='re-parse cached responses, no API calls')
    ap.add_argument('--workers', type=int, default=int(os.getenv('CHATBOT_WORKERS', '3')))
    args = ap.parse_args()

    RAW_DIR.mkdir(exist_ok=True)
    rows = load_queries(args.tc)
    print(f'{len(rows)} queries | answer kind = {ANSWER_KIND} | '
          f'{"fresh session each" if FRESH_SESSION else "SHARED session"} | '
          f'{"reparse (no API calls)" if args.reparse else f"{args.workers} workers"}')

    # --- collect raw responses (cached) ------------------------------------
    raw_by_tc, failed = {}, []

    def fetch(row):
        tc = row['tc_no']
        cache = RAW_DIR / f'{tc}.json'
        if cache.exists():
            return tc, json.loads(cache.read_text(encoding='utf-8')), True
        raw = ask(row['question'], tc)
        cache.write_text(json.dumps(raw, ensure_ascii=False, indent=2), encoding='utf-8')
        return tc, raw, False

    if args.reparse:
        for row in rows:
            cache = RAW_DIR / f"{row['tc_no']}.json"
            if cache.exists():
                raw_by_tc[row['tc_no']] = json.loads(cache.read_text(encoding='utf-8'))
            else:
                failed.append(f"{row['tc_no']}: no cached response")
    else:
        with ThreadPoolExecutor(max_workers=max(1, args.workers)) as ex:
            futs = {ex.submit(fetch, r): r['tc_no'] for r in rows}
            for fut in as_completed(futs):
                tc = futs[fut]
                try:
                    tc, raw, cached = fut.result()
                    raw_by_tc[tc] = raw
                    print(f'  {"cached" if cached else "asked "} {tc}')
                except Exception as e:
                    failed.append(f'{tc}: {e}')
                    print(f'  FAILED {tc}: {e}')

    # --- parse + resolve contexts ------------------------------------------
    maps, page_cache = CC.corpus_stem_map(), {}
    out, mode_counts = [], {}
    for row in rows:
        tc = row['tc_no']
        raw = raw_by_tc.get(tc)
        if raw is None:
            continue
        try:
            answer = extract_answer(raw)
        except ValueError as e:
            failed.append(f'{tc}: {e}')
            print(f'  PARSE FAILED {tc}: {e}')
            continue
        sources = extract_sources(raw)
        ctxs, mode = resolve_contexts(answer, sources, maps, page_cache)
        mode_counts[mode] = mode_counts.get(mode, 0) + 1
        out.append({
            'version': '3.3',
            'tc_no': tc,
            'question': row['question'],
            'ground_truth': row['ground_truth'],
            'answer': answer,
            'contexts': json.dumps(ctxs, ensure_ascii=False),
            'context_mode': mode,
        })

    if not out:
        raise SystemExit('No rows produced - nothing to score.')

    fields = ['version', 'tc_no', 'question', 'ground_truth', 'answer', 'contexts', 'context_mode']
    with open(C.WITH_CTX_CSV, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(out)

    print(f'\nWrote {len(out)} rows -> {C.WITH_CTX_CSV}')
    for mode, n in sorted(mode_counts.items()):
        print(f'  context source: {mode:<10} {n}')
    n_empty = sum(1 for r in out if r['contexts'] == '[]')
    if n_empty:
        print(f'  WARNING: {n_empty} rows have NO contexts - faithfulness/context_* '
              f'will be meaningless for them')
    if failed:
        print(f'\n{len(failed)} failure(s):')
        for f_ in failed:
            print('  -', f_)
    print('\nNext:  RAGAS_MODE=full python run_ragas.py')


if __name__ == '__main__':
    main()
