# -*- coding: utf-8 -*-
"""
Integrity gate for a ground-truth dataset, its register, and the regulatory status ledger.

Every check here exists because something got past an earlier, weaker one:

  * citations that resolve to a real file but a page that does not exist in it
  * citations like "X p.1; p.2", where the second half has no filename - these
    silently resolved to nothing rather than raising
  * corpus files whose page markers no parser recognised, so load_pages() returned
    an empty dict and every page lookup against them passed vacuously
  * two corpus files whose stems differ only by case
  * meta-language leaking into a reference answer ("the chatbot should...")
  * a CSV copy that was 19 rows behind the JSON the pipeline actually scores against
  * a register entry still saying an instrument "does not exist" after it was found
  * a scored reference many times longer than the ask, which lowers answer_correctness
    and context_recall by its length alone

Run:  python scripts/ground_truth/validate_ground_truth.py [--gt-version v3] [--manifest] [--quiet]
Exit code is non-zero if anything fails, so it can gate a pipeline run.
"""
import re
import sys
import csv
import json
import argparse
import collections
from pathlib import Path

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "config.py").exists())))
import config as C
from scripts.common import cited_contexts as CC
# A citation is "<stem> p.<n>". The stem must be non-empty - "(.*?)" alone matches
# the empty string, which is how " p.2" once passed as a valid citation.
CITE_RE = re.compile(r'^(\S.*?)\s+p\.(\d+)$')

# Meta-phrases that betray an answer written about the evaluation rather than about the law.
# Matched on WORD BOUNDARIES: a plain substring test fires on "such as an ailment", "as an aid"
# and "as an aim", none of which is the phrase being guarded against.
BANNED = ["the chatbot", "the client", "qa remark", "gold standard", "gold reference",
          "expected basis", "based on the source documents", "as an ai"]
BANNED_RE = [(b, re.compile(r'\b' + re.escape(b) + r'\b', re.I)) for b in BANNED]
MIN_WORDS = 60
# Ceiling on the SCORED reference. The bot's answers run ~220 words; a reference many times that
# drives answer_correctness and context_recall down by its length alone. Research beyond the ask
# goes in `supporting_detail`, which the judge sees and RAGAS does not.
#
# v3.5 sized every core to the question (and, where the NMC officials supplied a substantive
# expected answer, to that answer's scope): the longest core is now under 800 words.
MAX_SCORED_WORDS = 800

REGISTER_KINDS = {"excluded", "conflict", "confirmed_real", "partly_confirmed", "withdrawn"}
REGISTER_KINDS_NEEDING_RESOLUTION = {"confirmed_real", "partly_confirmed", "withdrawn"}
CSV_FIELDS = ("question", "ground_truth", "source_pages", "supporting_detail", "tier", "expected_behaviour")


def iter_citations(obj):
    """Yield every 'citation' string anywhere in a nested structure."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "citation" and isinstance(v, str):
                yield v
            else:
                yield from iter_citations(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from iter_citations(v)


def check_citation(cite, maps, page_cache):
    """Return an error string, or None if the citation is sound."""
    m = CITE_RE.match(cite.strip())
    if not m:
        return "unparseable (expected '<stem> p.<n>')"
    stem, page = m.group(1).strip(), int(m.group(2))
    fp = CC.resolve_file(stem, maps)
    if fp is None:
        return "no corpus file matches the stem"
    if fp not in page_cache:
        page_cache[fp] = CC.load_pages(fp)
    pages = page_cache[fp]
    if not pages:
        return f"{fp.name} parsed to ZERO pages - unrecognised page-marker style"
    if page not in pages:
        return f"page {page} absent from {fp.name} (has {min(pages)}..{max(pages)})"
    return None


def cited_files(gt, maps):
    """Every corpus file the dataset cites, resolved."""
    files = set()
    for g in gt:
        for cite in g.get("source_pages", "").split(";"):
            m = CITE_RE.match(cite.strip())
            if m:
                fp = CC.resolve_file(m.group(1).strip(), maps)
                if fp is not None:
                    files.add(fp)
    return files


def validate(gt_path, ledger_path, quiet=False, manifest=False):
    maps, page_cache, problems = CC.corpus_stem_map(), {}, []
    gt_dir = Path(gt_path).parent

    # --- corpus sanity -------------------------------------------------------
    stems = collections.defaultdict(list)
    for fp in C.CORPUS_DIR.glob(C.CORPUS_GLOB):
        stems[fp.stem].append(fp)
    for stem, fps in stems.items():
        if len(fps) > 1:
            problems.append(f"corpus: {len(fps)} files share the stem '{stem}' - "
                            "citation resolution is ambiguous")

    # --- ground truth --------------------------------------------------------
    gt = json.load(open(gt_path, encoding="utf-8"))
    seen_tc, seen_q, n_cites = set(), {}, 0
    for g in gt:
        tc = g.get("tc_no", "(missing tc_no)")
        if tc in seen_tc:
            problems.append(f"{tc}: duplicate tc_no")
        seen_tc.add(tc)
        for field in ("question", "ground_truth", "source_pages"):
            if not g.get(field, "").strip():
                problems.append(f"{tc}: empty {field}")
        if g.get("tier") not in C.GT_TIERS:
            problems.append(f"{tc}: tier {g.get('tier')!r} is not one of {'/'.join(C.GT_TIERS)}")
        if g.get("expected_behaviour") not in C.EXPECTED_BEHAVIOURS:
            problems.append(f"{tc}: expected_behaviour {g.get('expected_behaviour')!r} is not one of "
                            f"{'/'.join(C.EXPECTED_BEHAVIOURS)}")
        key = re.sub(r"\W+", "", g.get("question", "").lower())
        if key and key in seen_q:
            problems.append(f"{tc}: question duplicates {seen_q[key]}")
        seen_q[key] = tc
        answer = g.get("ground_truth", "")
        if len(answer.split()) < MIN_WORDS:
            problems.append(f"{tc}: reference is only {len(answer.split())} words")
        detail = g.get("supporting_detail", "")
        if detail and len(detail.split()) < MIN_WORDS:
            problems.append(f"{tc}: supporting_detail is only {len(detail.split())} words - "
                            f"fold it back into the reference or drop it")
        # The invariant of a split: supporting_detail carries the COMPLETE pre-split reference,
        # so a condensed core can never drop a verified statement. A supporting_detail shorter
        # than the core it accompanies means the split lost something.
        if detail and len(detail.split()) < len(answer.split()):
            problems.append(f"{tc}: supporting_detail ({len(detail.split())}w) is shorter than the "
                            f"reference ({len(answer.split())}w) - the split has lost content")
        # The scored reference is sized to the ask. answer_correctness and context_recall both
        # fall as it lengthens, so a reference far longer than any answer the bot can give scores
        # the reference's length, not the bot. Surplus research belongs in supporting_detail.
        if len(answer.split()) > MAX_SCORED_WORDS:
            problems.append(f"{tc}: reference is {len(answer.split())} words (over "
                            f"{MAX_SCORED_WORDS}) - move the surplus to supporting_detail")
        for b, rx in BANNED_RE:
            for where, txt in (("reference", answer), ("supporting_detail", detail)):
                if rx.search(txt):
                    problems.append(f"{tc}: banned meta-phrase '{b}' in {where}")
        for cite in g.get("source_pages", "").split(";"):
            if not cite.strip():
                continue
            n_cites += 1
            err = check_citation(cite, maps, page_cache)
            if err:
                problems.append(f"{tc}: '{cite.strip()}' - {err}")

    # --- CSV copy must match the JSON the pipeline scores against -------------
    csv_path = gt_dir / "ground_truth_dataset.csv"
    if csv_path.exists():
        with open(csv_path, encoding="utf-8", newline="") as f:
            rows = {r["tc_no"]: r for r in csv.DictReader(f)}
        missing_cols = [c for c in CSV_FIELDS if rows and c not in next(iter(rows.values()))]
        if missing_cols:
            problems.append(f"csv: missing column(s) {missing_cols}")
        if set(rows) != seen_tc:
            problems.append(f"csv: tc_no set differs from the JSON "
                            f"({len(set(rows) - seen_tc)} extra, {len(seen_tc - set(rows))} missing)")
        else:
            for g in gt:
                r = rows[g["tc_no"]]
                for fld in CSV_FIELDS:
                    if fld in r and (g.get(fld, "") or "") != (r.get(fld, "") or ""):
                        problems.append(f"csv: {g['tc_no']} differs from the JSON on {fld}")
    else:
        problems.append("csv: ground_truth_dataset.csv is missing")

    # --- client-claims register ----------------------------------------------
    reg_path = gt_dir / "client_claims_recheck_register.json"
    n_reg = 0
    if reg_path.exists():
        reg = json.load(open(reg_path, encoding="utf-8"))
        for e in reg.get("entries", []):
            n_reg += 1
            kind = e.get("kind")
            if kind not in REGISTER_KINDS:
                problems.append(f"register: {e.get('tc_no')} entry has kind {kind!r}, expected one of "
                                f"{'/'.join(sorted(REGISTER_KINDS))}")
            if kind in REGISTER_KINDS_NEEDING_RESOLUTION and not str(e.get("resolution", "")).strip():
                problems.append(f"register: {e.get('tc_no')} entry of kind {kind} has no 'resolution'")
            if e.get("tc_no") not in seen_tc:
                problems.append(f"register: entry refers to unknown {e.get('tc_no')}")

    # --- status ledger -------------------------------------------------------
    n_ledger = 0
    ledger = json.load(open(ledger_path, encoding="utf-8"))
    for cite_str in iter_citations(ledger):
        for cite in cite_str.split(";"):
            if not cite.strip():
                continue
            n_ledger += 1
            err = check_citation(cite, maps, page_cache)
            if err:
                problems.append(f"ledger: '{cite.strip()}' - {err}")

    # --- manifest: the frozen state, if asked --------------------------------
    if manifest:
        man_path = gt_dir / "MANIFEST.json"
        if not man_path.exists():
            problems.append("manifest: MANIFEST.json is missing - run scripts/ground_truth/freeze_ground_truth.py")
        else:
            man = json.load(open(man_path, encoding="utf-8"))
            for rel, want in man.get("files", {}).items():
                have = C.sha256_of(C.PROJECT_ROOT / rel)
                if have != want:
                    problems.append(f"manifest: {rel} has changed since the freeze")
            for rel, want in man.get("cited_corpus_files", {}).items():
                have = C.sha256_of(C.PROJECT_ROOT / rel)
                if have != want.get("sha256"):
                    problems.append(f"manifest: cited corpus file {rel} has changed since the freeze")

    if not quiet:
        print(f"  corpus       : {sum(len(v) for v in stems.values())} files, "
              f"{len(stems)} distinct stems")
        n_detail = sum(1 for g in gt if g.get("supporting_detail", "").strip())
        tiers = collections.Counter(g.get("tier") for g in gt)
        behs = collections.Counter(g.get("expected_behaviour") for g in gt)
        print(f"  ground truth : {len(gt)} entries, "
              f"{sum(len(g.get('ground_truth','').split()) for g in gt):,} scored words, "
              f"{n_cites} citations, longest core "
              f"{max(len(g.get('ground_truth','').split()) for g in gt)}w")
        print(f"  tiers        : " + ", ".join(f"{k} {v}" for k, v in sorted(tiers.items(), key=lambda kv: str(kv[0]))))
        print(f"  behaviour    : " + ", ".join(f"{k} {v}" for k, v in behs.items()))
        print(f"  supporting   : {n_detail} entries carry supporting_detail, "
              f"{sum(len(g.get('supporting_detail','').split()) for g in gt):,} words "
              f"(judge only - not scored by RAGAS)")
        print(f"  register     : {n_reg} entries")
        print(f"  status ledger: "
              f"{sum(len(v) for v in ledger.values() if isinstance(v, list))} facts, "
              f"{n_ledger} citations")
        if manifest:
            print(f"  manifest     : checked against MANIFEST.json")
    return problems


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Validate ground truth, register and status ledger")
    ap.add_argument("--gt-version", default=None, help="default: config.GROUND_TRUTH_VERSION")
    ap.add_argument("--gt-path", default=None, help="explicit dataset path (overrides version)")
    ap.add_argument("--manifest", action="store_true",
                    help="also verify every hash in MANIFEST.json (the frozen state)")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()

    if a.gt_path:
        gt_path = Path(a.gt_path)
    else:
        ver = a.gt_version or C.GROUND_TRUTH_VERSION
        gt_path = C.PROJECT_ROOT / "input" / "ground_truth" / ver / "ground_truth_dataset.json"
    if not gt_path.exists():
        sys.exit(f"  ERROR: no dataset at {gt_path}")

    print(f"\n  Validating {gt_path.parent.name}")
    issues = validate(gt_path, C.STATUS_LEDGER, quiet=a.quiet, manifest=a.manifest)
    if issues:
        print(f"\n  {len(issues)} PROBLEM(S):")
        for p in issues[:40]:
            print(f"    - {p}")
        if len(issues) > 40:
            print(f"    ... and {len(issues) - 40} more")
        sys.exit(1)
    print("\n  PASS - no problems found\n")
