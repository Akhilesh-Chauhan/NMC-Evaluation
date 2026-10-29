# -*- coding: utf-8 -*-
"""
Language variants of existing ground-truth entries (tier J, from v3.7, 29 Oct 2026):

  hi        the question and the scored reference translated into Hindi; same citations, same
            expected behaviour; the English supporting_detail carried unchanged (judge background).
            Captured with the chatbot's Hindi response toggle, scored against the Hindi reference.
  hinglish  the question rewritten the way a user types Hindi in Roman script mixed with English;
            the English reference unchanged. Captured with the English toggle, scored against English.

Two steps, as with build_ground_truth.py - a DRAFT that is read through, then a PROMOTE:

    python scripts/ground_truth/add_language_variants.py --from TC-Q13 TC-Q26 ... --out <draft.json>
    python scripts/ground_truth/add_language_variants.py --promote <draft.json>

The draft step translates with the judge model (config.get_bedrock_chat) and checks each Hindi
translation mechanically: every number, date figure, amount and clause number in the English must
appear in the Hindi, and nothing numeric may appear that the English lacks. A draft with any
finding is refused at promote. Promote appends the rows, rewrites the CSV and runs the validator;
the CHANGELOG entry and the freeze are done by hand, as for every version.
"""
import re
import sys
import json
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "config.py").exists())))
import config as C
from scripts.common import token_usage as TU
from scripts.ground_truth import validate_ground_truth as V

DEVANAGARI = re.compile(r"[ऀ-ॿ]")
NUMBER = re.compile(r"\d[\d,./-]*\d|\d")     # 3,54,000  13.7.2023  2024-25  6(1) -> 6, 1
CSV_FIELDS = ["tc_no", "tier", "expected_behaviour", "question", "ground_truth", "source_pages",
              "client_sl", "supporting_detail", "language", "derived_from",
              "conversation", "turn", "question_standalone"]

HINDI_RULES = """Rules:
1. Formal Hindi in Devanagari, of the register used in Government of India notifications. Say exactly what the English says: nothing added, nothing dropped, nothing reordered, no commentary.
2. Keep every number, date, amount, percentage, clause / section / regulation / rule number and file number exactly as written in the English, in Arabic numerals (write a date as "13 जुलाई 2023").
3. Keep the official English name of every Act, Regulation, Rule, Guideline, Notice, Circular, Board, Division, portal, form, email address and URL exactly as it appears in the English - the BRD requires official terms and proper nouns to be retained. A short Hindi gloss in brackets after the first mention is fine. Keep acronyms (NMC, NExT, EMRB, LoP, RTI, FMG) as they are.
4. Keep the paragraphs and bullets in the same order.
5. Output only the Hindi text, with no preamble and no notes."""

HINDI_REFERENCE_PROMPT = """You are translating a corpus-verified reference answer, used to score the National Medical Commission (NMC) chatbot, into Hindi. Hindi-speaking users will ask the same question and the chatbot's Hindi answer will be scored against your translation, so it must be faithful in every particular.

{rules}

ENGLISH REFERENCE ANSWER:
{text}

HINDI TRANSLATION:"""

HINDI_QUESTION_PROMPT = """Translate this question as a user of the National Medical Commission (NMC) chatbot would ask it in Hindi.

{rules}

ENGLISH QUESTION: {text}

HINDI QUESTION:"""

HINGLISH_QUESTION_PROMPT = """Rewrite this question the way an Indian user would type it into a chatbot in Hinglish: Hindi words in Roman script mixed naturally with English, as people text. Keep acronyms, the names of Acts, Regulations and bodies, and technical terms in English (NMC, NExT, LoP, RTI, FMG, eligibility certificate, stipend, grievance). Ask the same thing, no more and no less. One question; output only the question, with no quotation marks and no notes.

ENGLISH QUESTION: {text}

HINGLISH QUESTION:"""


def llm_text(llm, prompt: str, meter: TU.Meter) -> str:
    from langchain_core.messages import HumanMessage
    resp = llm.invoke([HumanMessage(content=prompt)])
    meter.add(resp)
    return resp.text().strip()   # text blocks only - thinking models return a list


def number_check(english: str, hindi: str):
    """(numbers the Hindi lost from the English, numbers the Hindi has that the English lacks)."""
    e, h = set(NUMBER.findall(english)), set(NUMBER.findall(hindi))
    return sorted(e - h), sorted(h - e)


def _self_check():
    assert number_check("Rs 3,54,000 by 13.7.2023 under Section 6(1), AY 2024-25",
                        "₹3,54,000 को 13.7.2023 तक धारा 6(1) के अधीन, AY 2024-25") == ([], [])
    assert number_check("fee of Rs 5,000 within 30 days", "शुल्क ₹5000, 30 दिन में") == (["5,000"], ["5000"])


def make_variant(src: dict, lang: str, tc_no: str, llm, meter: TU.Meter) -> dict:
    row = {"tc_no": tc_no, "tier": "J", "expected_behaviour": src["expected_behaviour"],
           "language": lang, "derived_from": src["tc_no"]}
    findings = []
    if lang == "hi":
        q = llm_text(llm, HINDI_QUESTION_PROMPT.format(rules=HINDI_RULES, text=src["question"]), meter)
        a = llm_text(llm, HINDI_REFERENCE_PROMPT.format(rules=HINDI_RULES, text=src["ground_truth"]), meter)
        lost, extra = number_check(src["ground_truth"], a)
        if lost:
            findings.append(f"numbers missing from the Hindi: {lost}")
        if extra:
            findings.append(f"numbers in the Hindi that the English lacks: {extra}")
        if not (DEVANAGARI.search(q) and DEVANAGARI.search(a)):
            findings.append("not in Devanagari")
        if len(a.split()) > V.MAX_SCORED_WORDS:
            findings.append(f"reference is {len(a.split())} words (over {V.MAX_SCORED_WORDS})")
    else:
        q = llm_text(llm, HINGLISH_QUESTION_PROMPT.format(text=src["question"]), meter).strip('"')
        a = src["ground_truth"]
        if DEVANAGARI.search(q):
            findings.append("Hinglish question contains Devanagari")
        if re.sub(r"\W+", "", q.lower()) == re.sub(r"\W+", "", src["question"].lower()):
            findings.append("Hinglish question is identical to the English")
    row.update(question=q, ground_truth=a, source_pages=src["source_pages"])
    for carried in ("supporting_detail", "client_sl"):
        if src.get(carried):
            row[carried] = src[carried]
    row["_findings"] = findings
    return row


def draft(sources: list, languages: list, out: Path, workers: int):
    _self_check()
    if out.name == "ground_truth_dataset.json":
        raise SystemExit("Refusing to write a draft over the dataset - give --out another name")
    gt = json.load(open(C.get_ground_truth_path(), encoding="utf-8"))
    by_tc = {g["tc_no"]: g for g in gt}
    missing = [t for t in sources if t not in by_tc]
    if missing:
        raise SystemExit(f"not in the ground truth: {missing}")
    nxt = max(int(g["tc_no"].split("Q")[1]) for g in gt) + 1
    jobs = [(by_tc[t], lang) for lang in languages for t in sources]     # language-major numbering
    llm, meter = C.get_bedrock_chat(), TU.Meter()
    print(f"  {len(jobs)} variants from {len(sources)} entries, languages {languages}, "
          f"numbered from TC-Q{nxt}, model {C.BEDROCK_JUDGE_MODEL_ID}")
    with ThreadPoolExecutor(max_workers=workers) as ex:
        rows = list(ex.map(lambda j: make_variant(j[1][0], j[1][1], f"TC-Q{nxt + j[0]}", llm, meter),
                           enumerate(jobs)))
    out.parent.mkdir(parents=True, exist_ok=True)
    json.dump(rows, open(out, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    for r in rows:
        print(f"    {r['tc_no']:8} {r['language']:8} from {r['derived_from']:7} "
              f"{len(r['ground_truth'].split()):4}w  {'OK' if not r['_findings'] else '; '.join(r['_findings'])}")
        print(f"             Q: {r['question'][:110]}")
    print(f"\n  draft -> {out}\n  read it through, then: --promote {out}")
    print("\n".join(TU.summary_lines({"by_step": {"translate": meter.as_dict()}, "total": meter.as_dict(),
                                      "not_counted": "nothing else"})))


def write_csv(gt: list, path: Path):
    import csv
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        w.writeheader()
        for g in gt:
            w.writerow({k: g.get(k, "") for k in CSV_FIELDS})


def promote(draft_path: Path):
    rows = json.load(open(draft_path, encoding="utf-8"))
    bad = [(r["tc_no"], r["_findings"]) for r in rows if r.get("_findings")]
    if bad:
        raise SystemExit("refusing to promote - fix these in the draft first:\n  " +
                         "\n  ".join(f"{t}: {f}" for t, f in bad))
    gt_path = C.get_ground_truth_path()
    gt = json.load(open(gt_path, encoding="utf-8"))
    have = {g["tc_no"] for g in gt}
    dup = [r["tc_no"] for r in rows if r["tc_no"] in have]
    if dup:
        raise SystemExit(f"already in the dataset: {dup}")
    for r in rows:
        r.pop("_findings", None)
        gt.append(r)
    json.dump(gt, open(gt_path, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    write_csv(gt, gt_path.with_suffix(".csv"))
    print(f"  appended {len(rows)} rows -> {gt_path} ({len(gt)} entries) and the CSV")
    problems = V.validate(gt_path, C.STATUS_LEDGER, quiet=True)
    if problems:
        print(f"  validator: {len(problems)} problem(s)")
        for p in problems:
            print("    -", p)
    else:
        print("  validator: PASS - now add the CHANGELOG entry and freeze "
              "(scripts/ground_truth/freeze_ground_truth.py --label vX.Y)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Hindi / Hinglish variants of ground-truth entries")
    ap.add_argument("--from", dest="sources", nargs="+", metavar="TC", help="entries to make variants of")
    ap.add_argument("--languages", nargs="+", default=["hi", "hinglish"], choices=["hi", "hinglish"])
    ap.add_argument("--out", type=Path, help="where to write the draft")
    ap.add_argument("--promote", type=Path, metavar="DRAFT", help="append a reviewed draft to the dataset")
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    if a.promote:
        promote(a.promote)
    elif a.sources and a.out:
        draft(a.sources, a.languages, a.out, a.workers)
    else:
        ap.error("either --from ... --out <draft.json>, or --promote <draft.json>")
