"""Step 0: Ask the live NMC chatbot every approved query and build chatbot_responses.json.

Sends each ground-truth question to the chatbot's RAG streaming API, captures the answer plus
the chunks the bot actually retrieved, and writes the input the rest of the pipeline consumes:

    input/<INPUT_VERSION>/chatbot_responses.json
    input/<INPUT_VERSION>/metadata.json
    input/<INPUT_VERSION>/raw/<tc_no>.json      (cached raw events)

The API returns its retrieved chunks in a `resources` event with the full chunk text, so
contexts are the bot's REAL retrieval - they no longer have to be reverse-engineered from the
citations in the answer text.

    python scripts/tools/fetch_chatbot_responses.py                 # ask every question
    python scripts/tools/fetch_chatbot_responses.py --tc TC-Q5      # re-ask one
    python scripts/tools/fetch_chatbot_responses.py --kind brief    # score the brief answer instead
    python scripts/tools/fetch_chatbot_responses.py --reparse       # rebuild from cache, no API calls
    python scripts/tools/fetch_chatbot_responses.py --workers 1     # serialise if rate-limited

--- API shape (discovered from the production curl) --------------------------------------
POST {CHATBOT_API_URL}   headers: x-api-key, content-type, origin, referer
body: {"query": ..., "max_results": N, "language": "en"|"hi" (the UI's response-language
      toggle, taken from each ground-truth row's `language`), "messages": [...]}
A tier-K conversation (rows sharing `conversation`, ordered by `turn`) is one chat window: each
turn is sent with the whole thread so far and no detailed call is made (see one_window).
response: text/event-stream, one `data: {json}` per line, with types:
    content              answer text chunk  -> concatenated in order
    resources            retrieved chunks   -> contexts + citations
    metadata             confidence, validation_issues, iterations, strategies_used
    suggested_follow_up  UI follow-ups, incl. detail_question for "Get detailed answer"
    agent_thought/heartbeat/mode/started/agent_started   (progress noise)
    done                 stream finished

"Get Detailed Answer" is a SECOND call that replays the brief answer and re-asks the question
with a DETAIL_PREFIX, exactly as the web UI does - so detailed mode costs two calls per query.

UAT (26 Oct 2026, curl from Vikas): https://chatbot-uat-api.nmc.org.in/nmc-service/v1/rag/stream,
origin https://chatbot-uat.nmc.org.in, empty x-api-key. Its `suggested_follow_up` event carries
the UI's own `detail_question`, which the second call now uses verbatim.
"""

import sys
import re
import json
import time
import random
import argparse
from pathlib import Path
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "config.py").exists())))
import config

# The web UI's "Get Detailed Answer" prefix - must match the live client exactly.
DETAIL_PREFIX = "Provide comprehensive explanation with all specific provisions: "

# Stream events that carry no payload we keep.
NOISE_TYPES = {"agent_thought", "heartbeat", "mode", "started", "agent_started"}


# ===========================================================================
# ADAPTER - everything that depends on the chatbot API lives here.
# ===========================================================================

def api_headers() -> dict:
    """Headers from the curl. The API key comes from .env, never hard-coded."""
    headers = {
        "accept": "*/*",
        "content-type": "application/json",
        "origin": config.CHATBOT_ORIGIN,
        "referer": config.CHATBOT_REFERER,
        "user-agent": "Mozilla/5.0 (X11; Linux x86_64) NMC-RAGAS-eval",
    }
    # the UAT UI sends the header empty ('x-api-key;' in its curl), so send it even when unset
    headers["x-api-key"] = config.CHATBOT_API_KEY
    if config.CHATBOT_EXTRA_HEADERS:
        headers.update(json.loads(config.CHATBOT_EXTRA_HEADERS))
    return headers


# The UI's "Response language" control beside the input is this `language` field: codes hi, en, as,
# bn, ... (chatbot-uat.nmc.org.in page bundle, 29 Oct 2026). A ground-truth row carries the language
# it is asked in; Hinglish rows are asked with the English toggle and scored against the English reference.
API_LANGUAGE = {"hi": "hi"}


# What the UI stores as the assistant message - and resends in the thread - is not the raw stream:
# blank lines before a line starting with a digit or hyphen are collapsed, and spaces inside markdown
# link URLs become %20 (page bundle, 29 Oct 2026: ez(n.replace(/\r?\n(?:\s*\r?\n)+\s*(?=[\d-])/g,"\n"))).
_UI_BLANKS_BEFORE_LIST = re.compile(r"\r?\n(?:\s*\r?\n)+\s*(?=[\d-])")
_UI_LINK = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")


def as_ui_thread_text(answer: str) -> str:
    """The assistant text exactly as the UI would carry it into the next call of the same window."""
    t = _UI_BLANKS_BEFORE_LIST.sub("\n", answer)
    return _UI_LINK.sub(lambda m: "[%s](%s)" % (m.group(1), re.sub(r"\s+", "%20", m.group(2))), t)


def build_payload(question: str, history: list[dict] | None = None, language: str | None = None) -> dict:
    """Request body. `history` carries the brief turn when asking for the detailed answer."""
    question = question.strip()   # the UI trims the input
    messages = list(history or []) + [{"role": "user", "content": question}]
    return {
        "query": question,
        "max_results": config.CHATBOT_MAX_RESULTS,
        "language": language or config.CHATBOT_LANGUAGE,
        "messages": messages,
    }


def parse_stream(resp) -> dict:
    """Consume the SSE stream into {answer, resources, metadata, follow_up, n_events}."""
    answer_parts, resources, metadata, follow_up = [], [], {}, None
    n_events = 0
    for raw_line in resp.iter_lines(decode_unicode=True):
        if not raw_line or not raw_line.startswith("data:"):
            continue
        body = raw_line[5:].strip()
        if not body:
            continue
        try:
            ev = json.loads(body)
        except json.JSONDecodeError:
            continue
        n_events += 1
        etype, content = ev.get("type"), ev.get("content")
        if etype == "content" and isinstance(content, str) and content != "None":   # the UI drops "None" chunks
            answer_parts.append(content)
        elif etype == "resources" and isinstance(content, list):
            resources = content
        elif etype == "metadata" and isinstance(content, dict):
            metadata = content
        elif etype == "suggested_follow_up":
            # UAT puts detail_label / detail_question / questions on the event itself, not in content
            follow_up = {k: v for k, v in ev.items() if k != "type"}
        elif etype == "done":
            break
        elif etype in NOISE_TYPES:
            continue
    return {
        "answer": "".join(answer_parts).strip(),
        "resources": resources,
        "metadata": metadata,
        "suggested_follow_up": follow_up,
        "n_events": n_events,
    }


def call_api(question: str, history: list[dict] | None = None, language: str | None = None) -> dict:
    """One streaming call, with retries and exponential back-off."""
    if not config.CHATBOT_API_URL:
        raise SystemExit("CHATBOT_API_URL is not set - add it to .env")
    payload = build_payload(question, history, language)
    last = None
    for attempt in range(config.CHATBOT_MAX_RETRIES):
        try:
            with requests.post(config.CHATBOT_API_URL, headers=api_headers(), json=payload,
                               timeout=config.CHATBOT_TIMEOUT, stream=True) as r:
                if r.status_code in (429, 500, 502, 503, 504):
                    raise RuntimeError(f"HTTP {r.status_code}")
                r.raise_for_status()
                out = parse_stream(r)
            if not out["answer"]:
                raise RuntimeError(f"stream produced no answer text ({out['n_events']} events)")
            return out
        except Exception as e:
            last = e
            if attempt < config.CHATBOT_MAX_RETRIES - 1:
                time.sleep(min(30, 2 ** attempt) + random.random())
    raise RuntimeError(f"API failed after {config.CHATBOT_MAX_RETRIES} attempts: {last}")


def ask(question: str, kind: str, language: str | None = None) -> dict:
    """Ask one question. 'brief' = one call; 'detailed' = brief, then the follow-up call.
    `language` is the API code the response is asked in - the UI's language toggle."""
    language = language or config.CHATBOT_LANGUAGE
    brief = call_api(question, language=language)
    if kind != "detailed":
        return {"kind": "brief", "brief": brief, "detailed": None, "language": language}

    history = [
        {"role": "user", "content": question.strip()},
        {"role": "assistant", "content": as_ui_thread_text(brief["answer"])},
    ]
    fu = brief.get("suggested_follow_up")
    detail_q = (fu.get("detail_question") if isinstance(fu, dict) else None) or DETAIL_PREFIX + question
    detailed = call_api(detail_q, history, language)
    return {"kind": "detailed", "brief": brief, "detailed": detailed, "detail_question": detail_q,
            "language": language}


def _page_label(page_range) -> str:
    """'p.2' / 'p.2,5,9' / 'p.3-66' - compact enough to sit in front of a chunk."""
    if not isinstance(page_range, list) or not page_range:
        return ""
    pages = [p for p in page_range if isinstance(p, int)]
    if not pages:
        return ""
    if len(pages) <= 3:
        return "p." + ",".join(str(p) for p in pages)
    return f"p.{min(pages)}-{max(pages)}"


def resources_to_contexts(resources: list[dict]) -> tuple[list[str], list[str]]:
    """Retrieved chunks -> (contexts for RAGAS, human-readable citation labels).

    Each chunk is prefixed with its document + page so a low faithfulness score can be traced
    back to the exact source without opening the raw cache.
    """
    contexts, citations = [], []
    for r in resources:
        if not isinstance(r, dict):
            continue
        text = r.get("content") or r.get("content_preview") or ""
        if not str(text).strip():
            continue
        name = (r.get("file_name")
                or str(r.get("source_url", "")).rsplit("/", 1)[-1]
                or "source")
        pages = _page_label(r.get("page_range"))
        head = f"[{name}{' ' + pages if pages else ''}]"
        contexts.append(f"{head} {str(text).strip()}"[:6000])
        label = f"{name} · {pages}" if pages else name
        section = r.get("section_title")
        if section:
            # section titles can carry newlines; keep the label on one line
            label = f"{label} · {' '.join(str(section).split())[:80]}"
        citations.append(" ".join(label.split()))
    return contexts, list(dict.fromkeys(citations))

# ========================= end of adapter ==================================


def load_ground_truth() -> list[dict]:
    gt_path = config.get_ground_truth_path()
    if not gt_path.exists():
        raise SystemExit(f"Ground truth not found: {gt_path}")
    return json.load(open(gt_path, encoding="utf-8"))


def build_row(item: dict, raw: dict, kind: str) -> dict:
    """One cached API result -> one evaluation row."""
    scored = raw["detailed"] if kind == "detailed" and raw.get("detailed") else raw["brief"]
    contexts, citations = resources_to_contexts(scored.get("resources") or [])
    md = scored.get("metadata") or {}
    row = {
        "tc_no": item["tc_no"],
        "question": item["question"],
        "ground_truth": item["ground_truth"],
        "answer": scored["answer"],
        "contexts": contexts,
        "citations": citations,
        "brief_answer": raw["brief"]["answer"],
        "answer_kind": kind,
        "confidence": md.get("confidence"),
        "low_confidence": md.get("low_confidence"),
        "validation_issues": md.get("validation_issues") or [],
        "retrieval_attempts": md.get("retrieval_attempts"),
        "strategies_used": md.get("strategies_used") or [],
        "run_name": config.CHATBOT_VERSION,
        "language": item.get("language") or "en",                        # the question's language
        "api_language": raw.get("language", config.CHATBOT_LANGUAGE),    # the toggle it was asked with
    }
    if raw.get("conversation"):   # one turn of a chat window: the thread it was asked in
        row["conversation"], row["turn"] = item.get("conversation"), item.get("turn")
        row["history"] = raw.get("history") or []
    # Same rule as import_langfuse_traces.py: the brief call retrieves on its own, so keep its
    # chunks for the judge whenever they differ from the scored call's.
    if scored is not raw["brief"]:
        row["brief_confidence"] = (raw["brief"].get("metadata") or {}).get("confidence")
        bctx, bcit = resources_to_contexts(raw["brief"].get("resources") or [])
        if bctx != contexts:
            row["brief_contexts"], row["brief_citations"] = bctx, bcit
    return row


def fetch(only_tc=None, reparse=False, workers=None, kind=None):
    kind = kind or config.CHATBOT_ANSWER_KIND
    workers = workers or config.CHATBOT_WORKERS
    gt = load_ground_truth()
    if only_tc:
        wanted = set(only_tc)
        windows = {g["conversation"] for g in gt if g["tc_no"] in wanted and g.get("conversation")}
        # a chat window is replayed whole: asking for one turn asks for every turn of its window
        gt = [g for g in gt if g["tc_no"] in wanted or (g.get("conversation") in windows)]
        if not gt:
            raise SystemExit(f"No such tc_no in the ground truth: {only_tc}")

    out_dir = config.INPUT_DIR
    raw_dir = out_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)

    print(f"  Questions:   {len(gt)}")
    print(f"  API:         {config.CHATBOT_API_URL or '(not set)'}")
    print(f"  Answer kind: {kind}" + ("  (2 calls/question)" if kind == "detailed" else ""))
    print(f"  Mode:        {'rebuild from cache' if reparse else f'{workers} workers'}")

    raw_by_tc, failures = {}, []

    def one(item):
        tc = item["tc_no"]
        lang = API_LANGUAGE.get(item.get("language") or "en", config.CHATBOT_LANGUAGE)
        cache = raw_dir / f"{tc}.json"
        if cache.exists():
            cached = json.loads(cache.read_text(encoding="utf-8"))
            if cached.get("kind") == kind and cached.get("language", config.CHATBOT_LANGUAGE) == lang:
                return tc, cached, True
        raw = ask(item["question"], kind, lang)
        cache.write_text(json.dumps(raw, ensure_ascii=False, indent=2), encoding="utf-8")
        return tc, raw, False

    def one_window(turns):
        """One chat window (tier K): the turns in order, each call carrying the whole thread so far,
        exactly as the UI sends it. No "Get detailed answer" call - the user asks follow-ups instead.
        Reused from cache only when every turn of the window is cached: re-asking one turn changes
        the thread the later turns were asked in."""
        caches = [raw_dir / f"{g['tc_no']}.json" for g in turns]
        if all(c.exists() for c in caches):
            cached = [json.loads(c.read_text(encoding="utf-8")) for c in caches]
            if all(r.get("conversation") for r in cached):
                return [(g["tc_no"], r, True) for g, r in zip(turns, cached)]
        history, out = [], []
        for g in turns:
            lang = API_LANGUAGE.get(g.get("language") or "en", config.CHATBOT_LANGUAGE)
            resp = call_api(g["question"], history, lang)
            raw = {"kind": "brief", "brief": resp, "detailed": None, "language": lang,
                   "conversation": g["conversation"], "turn": g.get("turn"), "history": list(history)}
            (raw_dir / f"{g['tc_no']}.json").write_text(json.dumps(raw, ensure_ascii=False, indent=2), encoding="utf-8")
            history += [{"role": "user", "content": g["question"].strip()},
                        {"role": "assistant", "content": as_ui_thread_text(resp["answer"])}]
            out.append((g["tc_no"], raw, False))
        return out

    if reparse:
        for item in gt:
            cache = raw_dir / f"{item['tc_no']}.json"
            if cache.exists():
                raw_by_tc[item["tc_no"]] = json.loads(cache.read_text(encoding="utf-8"))
            else:
                failures.append(f"{item['tc_no']}: no cached response")
    else:
        singles = [g for g in gt if not g.get("conversation")]
        windows = {}
        for g in gt:
            if g.get("conversation"):
                windows.setdefault(g["conversation"], []).append(g)
        with ThreadPoolExecutor(max_workers=workers) as ex:
            futs = {ex.submit(one, g): g["tc_no"] for g in singles}
            futs.update({ex.submit(one_window, sorted(turns, key=lambda g: int(g.get("turn") or 0))): cid
                         for cid, turns in windows.items()})
            for fut in as_completed(futs):
                key = futs[fut]
                try:
                    got = fut.result()
                    for tc, raw, cached in (got if isinstance(got, list) else [got]):
                        raw_by_tc[tc] = raw
                        n_res = len((raw.get("detailed") or raw["brief"]).get("resources") or [])
                        turn = f" (window {raw['conversation']} turn {raw.get('turn')})" if raw.get("conversation") else ""
                        print(f"    {'cached' if cached else 'asked '}  {tc:8} {n_res:3} resources{turn}")
                except Exception as e:
                    failures.append(f"{key}: {e}")
                    print(f"    FAILED  {key}: {e}")

    rows = []
    for item in gt:
        raw = raw_by_tc.get(item["tc_no"])
        if raw is None:
            continue
        try:
            rows.append(build_row(item, raw, raw.get("kind", kind)))
        except Exception as e:
            failures.append(f"{item['tc_no']}: build - {e}")

    if not rows:
        raise SystemExit("No responses captured - nothing to write.")

    out_path = out_dir / "chatbot_responses.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(rows, f, indent=2, ensure_ascii=False)

    n_ctx = [len(r["contexts"]) for r in rows]
    n_chars = [sum(len(c) for c in r["contexts"]) for r in rows]
    zero_ctx = [r["tc_no"] for r in rows if not r["contexts"]]
    flagged = [r["tc_no"] for r in rows if r.get("low_confidence")]
    meta = {
        "created": datetime.now().isoformat(),
        "input_version": config.INPUT_VERSION,
        "ground_truth_version": config.GROUND_TRUTH_VERSION,
        "chatbot_version": config.CHATBOT_VERSION,
        "tester": config.TESTER_NAME,
        "api_url": config.CHATBOT_API_URL,
        "answer_kind": kind,
        "max_results": config.CHATBOT_MAX_RESULTS,
        "questions": len(rows),
        "api_languages": {l: sum(r.get("api_language") == l for r in rows)
                          for l in sorted({r.get("api_language") for r in rows}, key=str)},
        "conversation_windows": len({r["conversation"] for r in rows if r.get("conversation")}),
        "contexts_per_question": {
            "min": min(n_ctx), "max": max(n_ctx), "mean": round(sum(n_ctx) / len(n_ctx), 1)},
        "context_chars_per_question": {
            "min": min(n_chars), "max": max(n_chars), "mean": round(sum(n_chars) / len(n_chars))},
        "answer_chars": {
            "min": min(len(r["answer"]) for r in rows),
            "max": max(len(r["answer"]) for r in rows),
            "mean": round(sum(len(r["answer"]) for r in rows) / len(rows))},
        "zero_context_rows": zero_ctx,
        "low_confidence_rows": flagged,
        "failures": failures,
    }
    with open(out_dir / "metadata.json", "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, ensure_ascii=False)

    print(f"\n  Wrote {len(rows)} responses -> {out_path}")
    print(f"    contexts/question:  min {min(n_ctx)}, max {max(n_ctx)}, "
          f"mean {sum(n_ctx)/len(n_ctx):.1f}")
    print(f"    context chars/q:    mean {sum(n_chars)//len(n_chars):,}, max {max(n_chars):,}")
    if zero_ctx:
        print(f"    WARNING: {len(zero_ctx)} rows have NO contexts - faithfulness and the "
              f"context metrics are meaningless there: {zero_ctx}")
    if flagged:
        print(f"    NOTE: bot self-reported low confidence on {len(flagged)}: {flagged}")
    if failures:
        print(f"\n  {len(failures)} failure(s):")
        for f_ in failures:
            print("   -", f_)
    print(f"\n  Next:  python main.py")
    return out_path


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Fetch NMC chatbot responses for evaluation")
    ap.add_argument("--tc", nargs="*", help="only these TC numbers (e.g. --tc TC-Q5 TC-Q9)")
    ap.add_argument("--kind", choices=["brief", "detailed"], default=None)
    ap.add_argument("--reparse", action="store_true", help="rebuild from cache, no API calls")
    ap.add_argument("--workers", type=int, default=None)
    args = ap.parse_args()

    print("=" * 60)
    print("STEP 0: Fetch Chatbot Responses")
    print("=" * 60)
    fetch(only_tc=args.tc, reparse=args.reparse, workers=args.workers, kind=args.kind)
