# -*- coding: utf-8 -*-
"""
Build a pipeline input from a Langfuse trace export.

Step 0 normally calls the live chatbot (scripts/tools/fetch_chatbot_responses.py). When a run has
already been done elsewhere and handed over as a Langfuse export, this produces the same
input/<version>/ directory from that export instead, so Steps 1-5 are unchanged.

The trace export carries the bot's REAL retrieved chunks in `sources`, so contexts are its
actual retrieval - exactly as in a live fetch. Context strings are built by the fetcher's own
resources_to_contexts(), so the two routes cannot drift apart.

An export may hold one answer per question or two (brief and detailed as separate API calls,
tagged in trace_metadata). Both are paired into a single evaluation row, matching the shape the
live fetcher's two-call replay produces. Brief and detailed are separate calls, so each has its
own retrieval; `contexts` belongs to the SCORED answer and the brief call's retrieval is kept
alongside as `brief_contexts` whenever the two differ.

Questions are matched to tc_no against the canonical ground truth by question text. Nothing is
imported that does not match: a paraphrased question would silently score against the wrong
reference.

    python scripts/tools/import_langfuse_traces.py --traces "dev inputs/Rohit/.../<run dir>" \
        --input-version rohit-v1 --label "Rohit 28 Sep"
"""
import re
import sys
import collections
import json
import argparse
import statistics
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "config.py").exists())))
import config
from scripts.tools.fetch_chatbot_responses import resources_to_contexts
# The export carries `confidence` but not the API's own low_confidence flag. In the live v1
# capture, confidence 0.4 came back flagged and 0.85/0.90 did not, so the real threshold lies
# somewhere in between. We derive at 0.5 and record that it is derived - any value in the
# 0.5-0.85 band is an assumption, not something the export told us.
LOW_CONF_DERIVED_AT = 0.5
LOW_CONF_UNVERIFIED = (0.5, 0.85)

# A trace's full `observations` are the bulk of an export - 180 MB for 42 traces - and nothing
# downstream reads them. They are dropped as the file streams past so a large export does not
# have to fit in memory.
DROP_KEYS = ("observations",)


def norm(s):
    return re.sub(r"\W+", "", str(s or "").lower())


def iter_records(path: Path, chunk=8_000_000):
    """Yield the top-level objects of a large JSON array without loading the whole file."""
    dec = json.JSONDecoder()
    buf, pos = "", 0
    with open(path, encoding="utf-8") as f:
        while True:
            while True:
                start = buf.find("{", pos)
                if start == -1:
                    break
                try:
                    rec, end = dec.raw_decode(buf, start)
                except json.JSONDecodeError:
                    break               # object is not complete yet - read more
                for k in DROP_KEYS:
                    rec.pop(k, None)
                yield rec
                buf, pos = buf[end:], 0
            more = f.read(chunk)
            if not more:
                return
            buf += more


def load_traces(path: Path):
    """Accept a run directory or a single json file. langfuse_traces.json is preferred -
    responses_full.json in the same directory carries no `sources`, so it has no contexts."""
    if path.is_dir():
        for name in ("langfuse_traces.json", "responses_full.json"):
            f = path / name
            if f.exists():
                return list(iter_records(f)), f
        raise SystemExit(f"  No langfuse_traces.json or responses_full.json in {path}")
    return list(iter_records(path)), path


# What the export has called the long answer, run to run: "detailed" (23 and 24 Sep) and
# "comprehensive" (25 Sep). The label is the developers' to change, so match on a set rather than
# on one spelling - and keep the raw label, because a change of name has twice accompanied a change
# of behaviour.
BRIEF_LABELS = {"brief", "short", "concise"}
DETAILED_LABELS = {"detailed", "comprehensive", "full", "long", "expanded"}


def record_kind(t: dict, fallback: str) -> tuple[str, str]:
    """(kind, how it was determined). The export states it three ways; we trust them in order."""
    md = t.get("trace_metadata") or {}
    mode = str(md.get("answer_mode") or "").lower().strip()
    if mode in BRIEF_LABELS:
        return "brief", f"answer_mode={mode}"
    if mode in DETAILED_LABELS:
        return "detailed", f"answer_mode={mode}"
    if mode:
        raise SystemExit(
            f"  Unrecognised answer_mode {mode!r} on {t.get('question_id')}. Add it to "
            f"BRIEF_LABELS or DETAILED_LABELS in this script rather than letting it fall through "
            f"to a guess - the mode decides which side of the judge's comparison this answer is.")
    if isinstance(md.get("detailed"), bool):
        return ("detailed" if md["detailed"] else "brief"), f"detailed={md['detailed']}"
    qid = str(t.get("question_id") or "")
    if qid.endswith("_brief"):
        return "brief", "question_id suffix"
    if qid.endswith("_detailed"):
        return "detailed", "question_id suffix"
    return fallback, "FALLBACK - the export said nothing"


def src_key(sources):
    return {(s.get("file_name"), str(s.get("page_range"))) for s in sources or []}


def build(traces, gt, label, fallback_kind):
    by_q = {norm(g["question"]): g for g in gt}
    grouped, unmatched = {}, []

    how = []
    for t in traces:
        g = by_q.get(norm(t.get("question")))
        if not g:
            unmatched.append((t.get("question_id"), t.get("question")))
            continue
        kind, why = record_kind(t, fallback_kind)
        how.append((t.get("question_id"), kind, why))
        grouped.setdefault(g["tc_no"], {"gt": g})[kind] = t

    rows, no_ctx, diverged = [], [], []
    for tc, bundle in grouped.items():
        g = bundle["gt"]
        det, brf = bundle.get("detailed"), bundle.get("brief")
        scored_kind = "detailed" if det else "brief"
        scored = det or brf
        contexts, citations = resources_to_contexts(scored.get("sources") or [])
        if not contexts:
            no_ctx.append(tc)
        conf = scored.get("confidence")
        row = {
            "tc_no": tc,
            "question": g["question"],
            "ground_truth": g["ground_truth"],
            "answer": scored.get("generated_answer") or "",
            "contexts": contexts,
            "citations": citations,
            "brief_answer": (brf.get("generated_answer") or "") if brf else None,
            "answer_kind": scored_kind,
            "confidence": conf,
            "low_confidence": (conf < LOW_CONF_DERIVED_AT) if conf is not None else None,
            "low_confidence_derived": True,
            "validation_issues": [],
            "retrieval_attempts": None,
            "strategies_used": [],
            "run_name": label,
            "trace_id": scored.get("trace_id"),
            "langfuse_url": scored.get("langfuse_url"),
            "latency_sec": scored.get("latency_sec"),
        }
        # Brief and detailed are separate calls with separate retrieval. `contexts` belongs to
        # the scored answer; where the brief call retrieved something different, keep it so the
        # difference is on the record rather than lost.
        if brf and det:
            row["brief_confidence"] = brf.get("confidence")
            row["brief_trace_id"] = brf.get("trace_id")
            row["brief_langfuse_url"] = brf.get("langfuse_url")
            row["brief_latency_sec"] = brf.get("latency_sec")
            sb, sd = src_key(brf.get("sources")), src_key(det.get("sources"))
            if sb != sd:
                bctx, bcit = resources_to_contexts(brf.get("sources") or [])
                row["brief_contexts"], row["brief_citations"] = bctx, bcit
                diverged.append({"tc_no": tc, "brief_sources": len(sb),
                                 "detailed_sources": len(sd), "overlap": len(sb & sd)})
        rows.append(row)

    rows.sort(key=lambda r: int(r["tc_no"].split("Q")[1]))
    diverged.sort(key=lambda d: d["overlap"] / max(1, max(d["brief_sources"], d["detailed_sources"])))
    return rows, unmatched, no_ctx, diverged, how


def spread(values):
    return ({"min": min(values), "median": statistics.median(values), "max": max(values)}
            if values else {})


def main():
    ap = argparse.ArgumentParser(description="Build a pipeline input from a Langfuse export")
    ap.add_argument("--traces", required=True, help="run directory or langfuse_traces.json")
    ap.add_argument("--input-version", required=True,
                    help="e.g. rohit-v1 - writes input/<version>/")
    ap.add_argument("--gt-version", default=None, help="ground truth to match against")
    ap.add_argument("--label", default=None, help="run_name recorded on every row")
    ap.add_argument("--kind", choices=["auto", "brief", "detailed"], default="auto",
                    help="auto (default) reads the answer mode off each trace; brief/detailed "
                         "force it for an export that does not say")
    ap.add_argument("--force", action="store_true", help="overwrite an existing input version")
    a = ap.parse_args()

    ver = a.gt_version or config.GROUND_TRUTH_VERSION
    gt_path = config.PROJECT_ROOT / "input" / "ground_truth" / ver / "ground_truth_dataset.json"
    if not gt_path.exists():
        raise SystemExit(f"  No ground truth at {gt_path}")
    gt = json.load(open(gt_path, encoding="utf-8"))

    traces, src = load_traces(Path(a.traces))
    label = a.label or Path(a.traces).name
    fallback = "brief" if a.kind == "auto" else a.kind
    rows, unmatched, no_ctx, diverged, how = build(traces, gt, label, fallback)
    if not rows:
        raise SystemExit("  No trace matched a ground-truth question - nothing to write")

    out_dir = config.PROJECT_ROOT / "input" / a.input_version
    if out_dir.exists() and not a.force:
        raise SystemExit(f"  {out_dir} already exists - pass --force to overwrite")
    (out_dir / "raw").mkdir(parents=True, exist_ok=True)

    json.dump(rows, open(out_dir / "chatbot_responses.json", "w"),
              ensure_ascii=False, indent=2)
    for r in rows:      # per-question cache, mirroring the live fetcher
        json.dump(r, open(out_dir / "raw" / f"{r['tc_no']}.json", "w"),
                  ensure_ascii=False, indent=2)

    n_ctx = [len(r["contexts"]) for r in rows]
    n_chars = [sum(len(c) for c in r["contexts"]) for r in rows]
    ans = [len(r["answer"]) for r in rows]
    brief = [len(r["brief_answer"]) for r in rows if r.get("brief_answer")]
    conf = [r["confidence"] for r in rows if r["confidence"] is not None]
    paired = [r["tc_no"] for r in rows if r.get("brief_answer") and r["answer_kind"] == "detailed"]
    kinds = sorted({r["answer_kind"] for r in rows})

    meta = {
        "source_export": str(src),
        "imported": datetime.now().isoformat(timespec="seconds"),
        "run_label": label,
        "answer_kind": "brief+detailed" if paired else (kinds[0] if kinds else None),
        "scored_answer_kind": kinds,
        "paired_brief_and_detailed": len(paired),
        "matched_against_ground_truth": ver,
        "questions": len(rows),
        "traces_read": len(traces),
        "unmatched": [{"question_id": q, "question": t} for q, t in unmatched],
        "rows_with_no_contexts": no_ctx,
        "contexts_per_question": {k: int(v) for k, v in spread(n_ctx).items()},
        "context_chars_per_question": {k: int(v) for k, v in spread(n_chars).items()},
        "answer_chars": {k: int(v) for k, v in spread(ans).items()},
        "brief_answer_chars": {k: int(v) for k, v in spread(brief).items()},
        "confidence": spread(conf),
        "retrieval_divergence": {
            "note": ("brief and detailed are separate API calls, so each has its own retrieval. "
                     "`contexts` is the SCORED (detailed) call's retrieval; where the brief call "
                     "retrieved differently its chunks are kept on the row as `brief_contexts`."),
            "questions_with_different_retrieval": len(diverged),
            "detail": diverged,
        } if diverged else {},
        "answer_mode_labels": dict(sorted(collections.Counter(w for _, _, w in how).items())),
        "traces_whose_mode_was_inferred": [q for q, _, w in how
                                           if w in ("question_id suffix",) or w.startswith("FALLBACK")],
        "experiment_tags": dict(sorted(collections.Counter(
            (t.get("trace_metadata") or {}).get("experiment") or "(none)" for t in traces).items())),
        "retrieval_settings": dict(sorted(collections.Counter(
            f"strategy={(t.get('trace_metadata') or {}).get('strategy')}, "
            f"max_results={(t.get('trace_metadata') or {}).get('max_results')}"
            for t in traces).items())),
        "low_confidence_note": (
            f"DERIVED at confidence < {LOW_CONF_DERIVED_AT}; the export does not carry the API's own "
            f"flag. Values in {LOW_CONF_UNVERIFIED} are an assumption - in the live v1 capture 0.4 was "
            f"flagged and 0.85/0.90 were not."),
    }
    json.dump(meta, open(out_dir / "metadata.json", "w"), ensure_ascii=False, indent=2)

    print(f"\n  Imported {len(rows)} question(s) from {len(traces)} trace(s) -> input/{a.input_version}/")
    print(f"    answer kind        : {meta['answer_kind']}"
          + (f"  ({len(paired)} questions carry both)" if paired else ""))
    print(f"    matched against    : ground truth {ver}")
    print(f"    contexts/question  : min {min(n_ctx)}, median {int(statistics.median(n_ctx))}, max {max(n_ctx)}")
    print(f"    context chars      : min {min(n_chars)}, median {int(statistics.median(n_chars))}, max {max(n_chars)}")
    print(f"    answer chars       : min {min(ans)}, median {int(statistics.median(ans))}, max {max(ans)}")
    if brief:
        print(f"    brief answer chars : min {min(brief)}, median {int(statistics.median(brief))}, max {max(brief)}")
    if conf:
        print(f"    confidence         : min {min(conf)}, median {statistics.median(conf)}, max {max(conf)}")
    print(f"    coverage           : {len(rows)} of {len(gt)} ground-truth questions")
    if unmatched:
        print(f"\n    {len(unmatched)} trace(s) did NOT match any ground-truth question and were skipped:")
        for q, t in unmatched[:10]:
            print(f"      - {q}: {str(t)[:88]}")
    if diverged:
        print(f"\n    {len(diverged)} question(s) retrieved DIFFERENT chunks for brief vs detailed "
              f"- kept as brief_contexts:")
        for d in diverged[:10]:
            print(f"      - {d['tc_no']}: brief {d['brief_sources']}, detailed "
                  f"{d['detailed_sources']}, {d['overlap']} in common")
    if no_ctx:
        print(f"\n    WARNING: {len(no_ctx)} row(s) have NO contexts - faithfulness and the "
              f"context metrics are meaningless for them: {no_ctx}")
    print()


if __name__ == "__main__":
    main()
