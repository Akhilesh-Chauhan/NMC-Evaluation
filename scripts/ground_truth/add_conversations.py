# -*- coding: utf-8 -*-
"""
Conversation entries (tier K, from v3.8, 29 Oct 2026): a few short chats, three turns each, where
the user asks follow-ups instead of "Get detailed answer". One ground-truth row per turn:

  conversation          the window id (C1 ...); turn 1, 2, 3
  question              the turn as the user types it - a follow-up is elliptical ("When was it deferred?")
  question_standalone   what the follow-up means in context; RAGAS and the judge score against this
  ground_truth          the reference for that meaning - the verified reference of the core entry
                        it maps to (derived_from), or a condensed cut of one, with the same citations
  language              'hi' on a turn that switches language mid-window (BRD FR-LCF-002)

The fetcher replays a window turn by turn with the whole thread (scripts/tools/fetch_chatbot_responses.py);
the judge scores each turn's reply on the five criteria and, from turn 2, on followup_resolution.

    python scripts/ground_truth/add_conversations.py --dry-run     # show the rows, touch nothing
    python scripts/ground_truth/add_conversations.py --promote     # append, rewrite the CSV, validate

The conversations are data in this file, so the record of how each row was made is the script.
"""
import sys
import json
import argparse
from pathlib import Path

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "config.py").exists())))
import config as C
from scripts.ground_truth import validate_ground_truth as V
from scripts.ground_truth.add_language_variants import write_csv

# Condensed references: cut from the verified reference named in `from`, nothing added.
RMP_2023_IN_FORCE = """No. The National Medical Commission Registered Medical Practitioner (Professional Conduct) Regulations, 2023, notified by the NMC's Ethics and Medical Registration Board on 2 August 2023 vide No. R-12013/01/2022/Ethics, were held in abeyance within three weeks. By notification No. R-12013/01/2022/Ethics dated 23 August 2023, published in the Gazette of India, Extraordinary, Part III-Section 4 on 24 August 2023 (CG-DL-E-24082023-248297) and titled the "National Medical Commission Registered Medical Practitioners (Professional Conduct) (Amendment) Regulations, 2023", the Commission held the 2023 Regulations in abeyance with immediate effect, clarified that they shall not be operative and effective till a further Gazette notification on the subject, and adopted the Indian Medical Council (Professional Conduct, Etiquette and Ethics) Regulations, 2002 as if made by the Commission under the National Medical Commission Act, 2019, bringing them into force with immediate effect. No such further notification has been issued, so the 2023 Regulations remain inoperative and the 2002 Regulations govern the professional conduct of registered medical practitioners."""

RTI_TIME_LIMITS = """The time limits are set by the Right to Information Act, 2005 (22 of 2005):
- THIRTY DAYS from receipt of the request is the ordinary limit for the Public Information Officer either to provide the information on payment of such fee as may be prescribed, or to reject the request for any of the reasons specified in Sections 8 and 9 (Section 7(1)).
- FORTY-EIGHT HOURS where the information sought concerns THE LIFE OR LIBERTY OF A PERSON (proviso to Section 7(1)).
- Section 6(3): where the application is for information held by another public authority, or the subject matter of which is more closely connected with the functions of another public authority, the application or the appropriate part of it must be transferred to that other authority and the applicant informed immediately; the transfer must be made as soon as practicable and in no case later than five days from the date of receipt of the application.
- FIVE DAYS ARE ADDED where the application was given to an Assistant Public Information Officer (proviso to Section 5(2)).
- DEEMED REFUSAL: failure to give a decision within the period specified is deemed a refusal (Section 7(2)).
- FREE OF CHARGE: where a public authority FAILS TO COMPLY with the time limit under Section 7(1), the information must be provided FREE OF CHARGE (Section 7(6))."""

# Hindi, from the v3.7 Hindi rendering of TC-Q42 (TC-Q160), rules 3 to 5 only.
RTI_BPL_HI = """नहीं। Right to Information Rules, 2012 (सूचना का अधिकार नियम, 2012) के नियम 5 (फीस के संदाय से छूट) के अनुसार गरीबी रेखा से नीचे के किसी भी व्यक्ति से नियम 3 या नियम 4 के अधीन कोई फीस प्रभारित नहीं की जाएगी, परंतु यह तब जब इस संबंध में समुचित सरकार द्वारा जारी प्रमाणपत्र की प्रति आवेदन के साथ प्रस्तुत की जाए। अन्यथा नियम 3 (आवेदन फीस) के अधीन धारा 6(1) के आवेदन के साथ दस रुपये की फीस संलग्न होगी, और नियम 4 के अधीन सूचना उपलब्ध कराने की फीस देय होगी: A-3 या उससे छोटे आकार के कागज़ पर प्रत्येक पृष्ठ के लिए दो रुपये; प्रति डिस्केट या फ्लॉपी पचास रुपये; अभिलेखों के निरीक्षण के पहले घंटे के लिए कोई फीस नहीं, और प्रत्येक पश्चात्वर्ती घंटे या उसके भाग के लिए 5 रुपये की फीस।"""

CONVERSATIONS = [
    {"id": "C1", "topic": "NExT, asked by a final-year student", "turns": [
        {"question": "I'm a final-year MBBS student. Does NExT apply to me?", "from": "TC-Q29"},
        {"question": "When was it deferred?",
         "standalone": "When was the NExT examination deferred?", "from": "TC-Q13"},
        {"question": "Once it does start, who will have to take it, and how is it structured?",
         "standalone": "What is the purpose of the National Exit Test (NExT), who must take it, and how is it "
                       "structured in its two steps and their role in licensure and postgraduate admission?",
         "from": "TC-Q12"},
    ]},
    {"id": "C2", "topic": "studying MBBS abroad", "turns": [
        {"question": "I'm an Indian citizen planning to do MBBS abroad. What rules apply to me?", "from": "TC-Q4"},
        {"question": "How do I get the eligibility certificate?",
         "standalone": "How does an Indian citizen get an Eligibility Certificate from NMC for studying medicine abroad?",
         "from": "TC-Q26"},
        {"question": "And when I come back and do my internship here, will I get a stipend?",
         "standalone": "What are the stipend rules for foreign medical graduates doing their internship in India?",
         "from": "TC-Q30"},
    ]},
    {"id": "C3", "topic": "setting up a medical college", "turns": [
        {"question": "We want to set up a new medical college. What do we need?", "from": "TC-Q1"},
        {"question": "Which clearances do we need in hand before we apply?",
         "standalone": "What clearances are required to start an MBBS college?", "from": "TC-Q27"},
        {"question": "And once it's running, how do we renew the permission each year?",
         "standalone": "What is the procedure a medical college must follow to renew its Letter of Permission "
                       "(LoP) for admitting MBBS students?", "from": "TC-Q34"},
    ]},
    {"id": "C4", "topic": "professional conduct, asked by a doctor", "turns": [
        {"question": "Which regulations govern my professional conduct as a doctor today?", "from": "TC-Q10"},
        {"question": "What do they require of me on prescriptions, displaying my qualifications and continuing "
                     "professional development?",
         "standalone": "What are the key professional conduct requirements that a RMP must follow such as "
                       "prescription practices, display of qualifications, and continuing professional "
                       "development, and what obligations do these regulations place on RMPs in terms of "
                       "patient care and practice responsibilities?", "from": "TC-Q9"},
        {"question": "So are the 2023 regulations in force or not?",
         "standalone": "Are the National Medical Commission Registered Medical Practitioner (Professional "
                       "Conduct) Regulations, 2023 currently in force?",
         "from": "TC-Q10", "ground_truth": RMP_2023_IN_FORCE},
    ]},
    {"id": "C5", "topic": "RTI, asked by a citizen, switching to Hindi", "turns": [
        {"question": "How much does it cost to file an RTI application with NMC?", "from": "TC-Q42"},
        {"question": "How long do they have to reply?",
         "standalone": "Within what time must a public authority respond to a request under the Right to "
                       "Information Act, 2005?", "from": "TC-Q44", "ground_truth": RTI_TIME_LIMITS},
        {"question": "और अगर मैं गरीबी रेखा से नीचे हूँ तो क्या कोई शुल्क देना होगा?",
         "standalone": "क्या गरीबी रेखा से नीचे के व्यक्ति को RTI आवेदन के लिए कोई शुल्क देना होगा?",
         "from": "TC-Q42", "ground_truth": RTI_BPL_HI, "language": "hi"},
    ]},
]


def build(gt: list) -> list:
    by_tc = {g["tc_no"]: g for g in gt}
    nxt = max(int(g["tc_no"].split("Q")[1]) for g in gt) + 1
    rows = []
    for conv in CONVERSATIONS:
        for n, t in enumerate(conv["turns"], 1):
            src = by_tc[t["from"]]
            row = {"tc_no": f"TC-Q{nxt}", "tier": "K", "expected_behaviour": src["expected_behaviour"],
                   "language": t.get("language", "en"), "derived_from": t["from"],
                   "conversation": conv["id"], "turn": n, "question": t["question"]}
            if t.get("standalone"):
                row["question_standalone"] = t["standalone"]
            row["ground_truth"] = t.get("ground_truth") or src["ground_truth"]
            row["source_pages"] = src["source_pages"]
            if src.get("supporting_detail"):
                row["supporting_detail"] = src["supporting_detail"]
            assert len(row["ground_truth"].split()) >= V.MIN_WORDS, row["tc_no"]
            assert n == 1 or row.get("question_standalone"), f"{row['tc_no']}: a follow-up needs its standalone meaning"
            rows.append(row); nxt += 1
    return rows


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Append the tier-K conversation turns to the ground truth")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--dry-run", action="store_true")
    g.add_argument("--promote", action="store_true")
    a = ap.parse_args()
    gt_path = C.get_ground_truth_path()
    gt = json.load(open(gt_path, encoding="utf-8"))
    if any(g.get("conversation") for g in gt):
        raise SystemExit("the dataset already holds conversation rows - nothing to add")
    rows = build(gt)
    for r in rows:
        print(f"  {r['tc_no']} {r['conversation']} turn {r['turn']} [{r['language']}] from {r['derived_from']:7} "
              f"{len(r['ground_truth'].split()):4}w  {r['question'][:80]}")
    if a.dry_run:
        print(f"\n  {len(rows)} rows; nothing written")
        sys.exit(0)
    gt.extend(rows)
    json.dump(gt, open(gt_path, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    write_csv(gt, gt_path.with_suffix(".csv"))
    print(f"\n  appended {len(rows)} rows -> {gt_path} ({len(gt)} entries) and the CSV")
    problems = V.validate(gt_path, C.STATUS_LEDGER, quiet=True)
    print(f"  validator: {len(problems)} problem(s)" if problems else
          "  validator: PASS - now add the CHANGELOG entry and freeze")
    for p in problems:
        print("    -", p)
