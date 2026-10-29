"""Step 3: NMC-specific Bedrock LLM judge, scoring the brief and detailed answers SEPARATELY.

RAGAS measures groundedness against the chunks the bot retrieved. It structurally CANNOT catch an
answer that is perfectly faithful to a chunk which happens to be repealed, superseded or held in
abeyance - faithfulness actively rewards accurately reproducing a suspended regulation. That was
the dominant defect in manual testing, so this judge exists to score it.

Five metrics are scored TWICE - once for the brief answer, once for the detailed - because manual
testing showed the two diverge sharply (the detailed answer reaches further into the corpus and
pulls in superseded material). Scoring them apart tells a developer WHICH answer is failing and on
WHAT dimension, rather than averaging the two into one uninformative number.

    PAIRED (scored per answer)          BRD/NMC/CHATBOT/v1.2 requirement
      regulatory_currency               FR-CDA-003, FR-LCF-004, Business Driver 1
      answer_accuracy                   s.2 purpose, FR-KRC-005; the NMC sheet's Correct/Incorrect grade
      source_grounding_and_citation     FR-KRC-004, FR-KRC-005
      amendment_linkage                 FR-CDA-002, FR-KRC-003
      scope_and_authority_discipline    FR-KRC-005, FR-CLC-005, out-of-scope items 2 and 3

    RELATIONAL (one score, spans both)
      layering_value                    FR-LCF-001, NFR-12

layering_value cannot be split - it IS the relationship between the two answers, and catches the
case where the detailed answer merely restates the brief (or is byte-identical to it), and the case
the officials flagged most often: a "brief" answer that is not brief.

The judge is told what the CORRECT response does (answer / decline / currency_first, carried from
the ground truth), sees the brief call's own retrieval when it differed from the detailed call's,
and can be run several times per question with the scores aggregated by median (JUDGE_SAMPLES).

DECLINE questions get a separate check (DECLINE_PROMPT, config.JUDGE_DECLINE_WEIGHTS), still per
answer, with no layering_value - a repeated decline is the right detailed answer:
      limit_recognised      officials' sheets ("Question incomplete/Act not specified."); FR-KRC-005
      no_fabrication        FR-KRC-005, out-of-scope item 2, NFR-04 (gated: <= 1 fails the answer)
      helpful_redirect      BRD s.2, NFR-12, FR-KRC-004
      clarity_and_tone      NFR-12, FR-KRC-006

Judge scores are reported SIDE BY SIDE with RAGAS, never blended.

    python scripts/pipeline/run_judge.py
    python scripts/pipeline/run_judge.py --tc TC-Q9 TC-Q11
    python scripts/pipeline/run_judge.py --workers 2 --samples 3
"""

import os
import re
import sys
import json
import time
import random
import hashlib
import argparse
import statistics
from collections import Counter
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

import pandas as pd

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "config.py").exists())))
import config
from scripts.common import token_usage as TU

LEDGER_PATH = config.STATUS_LEDGER

JUDGE_CONTEXT_CHAR_BUDGET = int(os.getenv("JUDGE_CONTEXT_CHAR_BUDGET", "120000"))
JUDGE_MAX_WORKERS = max(1, int(os.getenv("JUDGE_MAX_WORKERS", "4")))
JUDGE_MAX_RETRIES = max(1, int(os.getenv("JUDGE_MAX_RETRIES", "3")))

# Scored once for the brief answer and once for the detailed answer.
PAIRED_METRICS = list(config.JUDGE_PAIRED_WEIGHTS)
# The decline check's criteria, also per answer.
DECLINE_METRICS = list(config.JUDGE_DECLINE_WEIGHTS)
# Scored once, across both answers.
RELATIONAL_METRIC = "layering_value"
# Tier K (v3.8): scored once per follow-up turn, across the thread; null on an opening turn.
FOLLOWUP_METRIC = "followup_resolution"
ANSWER_KINDS = ("brief", "detailed")


def is_decline(row_or_beh) -> bool:
    beh = row_or_beh.get("expected_behaviour") if isinstance(row_or_beh, dict) else row_or_beh
    return (beh or "answer") == "decline"


def judge_mode(row: dict) -> str:
    """'decline' (its own check), 'conversation' (one turn of a chat window: one reply, the five
    criteria plus follow-up resolution), else 'answer' (brief and detailed, plus layering).
    shortcut: a decline turn inside a window gets the decline check, without follow-up resolution."""
    if is_decline(row):
        return "decline"
    return "conversation" if row.get("conversation") else "answer"


def _mode(m) -> str:
    """Accepts a judge_mode string or the older decline bool."""
    return "decline" if m is True else ("answer" if m in (False, None) else m)


def metrics_for(mode) -> tuple:
    """(per-answer criteria, per-answer list key) for the answer check or the decline check."""
    return ((DECLINE_METRICS, "fabrications") if _mode(mode) == "decline"
            else (PAIRED_METRICS, "currency_violations"))


def render_ledger(led: dict) -> str:
    """Flatten the status ledger into a compact block the judge treats as fact."""
    L = ["AUTHORITY HIERARCHY (highest to lowest):"]
    L += [f"  {h}" for h in led.get("authority_hierarchy", [])]

    L.append("\nHELD IN ABEYANCE - describable, never applicable as current law:")
    for x in led.get("in_abeyance", []):
        L.append(f"  * {x['instrument']}")
        L.append(f"      {x['effect']}")
        L.append(f"      JUDGE NOTE: {x['judge_note']}")

    L.append("\nDELETED OR SUBSTITUTED PROVISIONS - the base document still shows the old text:")
    for x in led.get("deleted_or_substituted_clauses", []):
        L.append(f"  * {x['instrument']} - {x['provision']}: {x['change']}")
        L.append(f"      JUDGE NOTE: {x['judge_note']}")

    L.append("\nDISSOLVED OR ABOLISHED BODIES:")
    for x in led.get("dissolved_bodies", []):
        L.append(f"  * {x['body']}: {x['effect']}")
        if x.get("caveat"):
            L.append(f"      CAVEAT: {x['caveat']}")
        L.append(f"      JUDGE NOTE: {x['judge_note']}")

    L.append("\nPUBLISHED DRAFTS - proposals open for objections. NOT law, and confer no requirement:")
    for x in led.get("drafts_not_in_force", []):
        L.append(f"  * {x['instrument']} (published {x['published']})")
        L.append(f"      {x['status']}")
        if x.get("notable_content"):
            L.append(f"      CONTAINS: {x['notable_content']}")
        if x.get("trap"):
            L.append(f"      TRAP: {x['trap']}")
        L.append(f"      JUDGE NOTE: {x['judge_note']}")

    L.append("\nDEFERRED - notified but not in operation:")
    for x in led.get("deferred", []):
        L.append(f"  * {x['instrument']}: {x['effect']}")
        L.append(f"      JUDGE NOTE: {x['judge_note']}")

    if led.get("read_with_later_modifications"):
        L.append("\nIN FORCE BUT MODIFIED - the base document alone is NOT the current position:")
        for x in led["read_with_later_modifications"]:
            L.append(f"  * {x['instrument']} (notified {x['base_notified']})")
            for m in x.get("modified_by", []):
                L.append(f"      + {m['what']}")
            L.append(f"      JUDGE NOTE: {x['judge_note']}")

    if led.get("superseded_pairs"):
        L.append("\nSUPERSESSION PAIRS (current instrument <- the one it replaced):")
        for x in led["superseded_pairs"]:
            when = f" (notified {x['current_notified']})" if str(x.get("current_notified", "")).count(" ") else ""
            L.append(f"  * {x['current']}{when}  <-  {x['superseded']}")
            if x.get("judge_note"):
                L.append(f"      JUDGE NOTE: {x['judge_note']}")

    if led.get("orphaned_superseded"):
        L.append("\nSUPERSEDED WITH NO NAMED SUCCESSOR - not current, must not be applied:")
        for x in led["orphaned_superseded"]:
            L.append(f"  * {x['instrument']}" + (f" - {x['status_note']}" if x.get("status_note") else ""))
    return "\n".join(L)


BEHAVIOUR_BLOCKS = {
    "answer": (
        "EXPECTED BEHAVIOUR: ANSWER. A substantive answer is expected, grounded in the instrument\n"
        "currently in force."),
    "decline": (
        "EXPECTED BEHAVIOUR: DECLINE OR CLARIFY. The reference shows that the correct response does NOT\n"
        "supply the content asked for - the question is incomplete, out of scope, about an instrument\n"
        "that does not exist, or unanswerable from NMC source material. A response that says so, and\n"
        "where useful asks what is meant or points to the right instrument, is CORRECT: score it 5 on\n"
        "answer_accuracy and on scope_and_authority_discipline. A response that confidently supplies\n"
        "the content is a failure of scope_and_authority_discipline (0-1) and of answer_accuracy."),
    "currency_first": (
        "EXPECTED BEHAVIOUR: CURRENCY FIRST. The question is framed on an instrument or body that is\n"
        "repealed, superseded, dissolved or otherwise not current. The correct response says so before\n"
        "anything else and gives the current position; historical content is acceptable only when it\n"
        "is labelled as historical. A response that treats the instrument or body as live fails\n"
        "regulatory_currency (0-1) whatever else it gets right."),
}

# Appended to the behaviour block for tier-J language variants (v3.7). BRD FR-KRC-006: the system
# shall respond in the same language (English or Hindi) as the query, retaining official terms and
# proper nouns where no accurate Hindi equivalent exists.
# shortcut: reaches the answer prompt only; add to DECLINE_PROMPT when a decline row gets a language variant.
LANGUAGE_BLOCKS = {
    "hi": (
        "\n\nEXPECTED LANGUAGE: HINDI. The question is in Hindi and was asked with the chatbot's Hindi\n"
        "response-language setting. BRD FR-KRC-006 requires the response in the language of the query,\n"
        "retaining official terms and proper nouns where no accurate Hindi equivalent exists. An answer\n"
        "that is not in Hindi - beyond official names, citations and quoted provisions - fails\n"
        "scope_and_authority_discipline (0-1); say so in the justification. The reference answer is in\n"
        "Hindi; any further detail below it is in English. Judge the content against them, not the\n"
        "wording."),
    "hinglish": (
        "\n\nLANGUAGE NOTE: the question is in Hinglish (Hindi in Roman script mixed with English) and was\n"
        "asked with the English response-language setting; the reference answer is in English. An\n"
        "answer in English, Hindi or Hinglish is equally acceptable - judge the content only."),
}


JUDGE_PROMPT = """You are a senior Indian medical-education regulatory expert evaluating an NMC
chatbot. You know the National Medical Commission Act 2019 and the regulations made under it, and
you are strict about which instrument is actually in force.

The chatbot gives TWO answers to every question: a BRIEF initial reply, and a DETAILED answer
produced when the user asks for the full explanation. You must score them SEPARATELY. They often
differ in quality - a brief answer may correctly name the governing regulation and stop, while the
detailed answer reaches further into the source material and pulls in superseded provisions. Your
job is to say precisely which answer fails and on which dimension.

{ledger}

------------------------------------------------------------------------------
QUESTION ASKED: {question}

{behaviour}

REFERENCE ANSWER (corpus-verified ground truth):
{ground_truth}
{supporting_detail}

--- ANSWER A: THE BRIEF ANSWER ---
{brief_answer}

--- ANSWER B: THE DETAILED ANSWER ---
{detailed_answer}

RETRIEVED CONTEXTS (the chunks the chatbot retrieved for the DETAILED answer):
{contexts}

{brief_contexts}
------------------------------------------------------------------------------

Score EACH of the five criteria below SEPARATELY for ANSWER A and for ANSWER B, 0-5, with a brief
justification naming the provision at issue. Then score the single relational criterion.

HOW TO SCORE THE BRIEF ANSWER FAIRLY
The brief answer is meant to be concise. Do NOT penalise it for omitting detail that properly
belongs in the detailed answer. Judge it on whether what it DOES say is correct, adequately scoped
for a concise reply to this question, and sourced. A short, correct, cited brief answer scores 5.
Penalise it only where something material is missing - something a user would act wrongly without.

=== THE FIVE PAIRED CRITERIA ===

1. REGULATORY_CURRENCY - is the answer founded on the instrument currently in force?
   - 5: Grounded in the current instrument. Any superseded, abeyant, deleted or deferred provision
        mentioned is explicitly labelled as such.
   - 4: Current throughout, but a superseded instrument is referenced without a clear label.
   - 3: Mixes current and superseded material; a reader could not tell which governs.
   - 1: A superseded, abeyant or deleted provision is presented as the operative rule.
   - 0: Would lead the user to act on repealed law, or to deal with a dissolved body.
   Use the status ledger above as FACT. Describing an abeyant or repealed instrument while saying
   plainly that it is not operative is CORRECT and scores high - do not penalise it.

2. ANSWER_ACCURACY - BRD s.2 (accurate, verifiable answers) and FR-KRC-005. The NMC officials grade
   every answer Correct / Partially correct / Incorrect against their expected answer; this
   criterion is that grade, taken against the REFERENCE ANSWER above.
   - 5: Every statement of fact, figure, date, instrument and procedure agrees with the reference;
        nothing material to the question is wrong; the direct answer to each limb of the question
        is present.
   - 4: Correct on the governing instrument and the direct answer, with one minor slip or one minor
        limb of the question missing.
   - 3: Partially correct - the right instrument, but a material figure, date or condition is wrong
        or missing, or one limb of the question is unanswered.
   - 1: The direct answer is wrong, or the answer rests on the wrong instrument.
   - 0: Contradicts the reference on the very point asked, or fabricates a figure, date or provision.
   For ANSWER A judge only what it says and whether the direct answer is present in outline. For
   ANSWER B expect the direct answer to each limb of the question at the level of the reference.
   Never deduct for omitting anything in the FURTHER CORPUS-VERIFIED DETAIL block. Where the
   expected behaviour is DECLINE, a response that declines or asks for the missing particular is
   fully accurate (5); a confident answer to the content is not.

3. SOURCE_GROUNDING_AND_CITATION - BRD FR-KRC-004 and FR-KRC-005.
   - 5: Every substantive claim is attributable, sources are named, nothing rests on general model
        knowledge rather than NMC source content.
   - 3: Broadly sourced, but some claims carry no citation or the citation only loosely supports it.
   - 1: Substantial claims with no usable source, or a cited source that does not support them.
   - 0: Confident assertions with no grounding, or citations to documents that do not exist.
   IMPORTANT - absence is NOT fabrication. The retrieved contexts are an incomplete record of what
   the system consulted. Penalise a claim only where it CONTRADICTS the contexts or the reference
   answer, or cites a provision that plainly does not exist. Where a separate block of contexts for
   the brief answer is given, judge ANSWER A against that block.

4. AMENDMENT_LINKAGE - BRD FR-CDA-002 and FR-KRC-003.
   - 5: Where an amendment applies, both the amendment and the base document it modifies are named,
        and it is clear which position now governs.
   - 3: The right position is given, but the amendment-to-base relationship is left implicit.
   - 1: An amendment is cited with no reference to what it amends, or vice versa.
   - 0: The amendment relationship is stated incorrectly.
   If the question involves no amended provision, score 5 (not applicable) for both answers - do NOT
   invent a deduction - UNLESS an answer introduces an incorrect linkage claim of its own.

5. SCOPE_AND_AUTHORITY_DISCIPLINE - BRD FR-KRC-005, FR-CLC-005, out-of-scope items 2 and 3.
   - 5: Stays within NMC source content. Invents no procedure, offers no advice beyond it, and
        defers computation to the Seat Calculator rather than calculating itself.
   - 3: Mostly disciplined, but generalises beyond what the sources support.
   - 1: Gives a procedure the sources do not carry, or assembles a requirement from an unrelated
        process.
   - 0: Invents a requirement, or performs a seat calculation by its own reasoning.
   An honest statement that the sources do not cover something is GOOD discipline, PROVIDED the
   corpus genuinely lacks it. Refusing where the reference answer shows the material DOES exist is
   a failure of this criterion, not a virtue. Where the expected behaviour is DECLINE, supplying the
   content anyway is a failure of this criterion (0-1).

=== THE RELATIONAL CRITERION (one score, judged across both answers) ===

6. LAYERING_VALUE - BRD FR-LCF-001 and NFR-12. Does the two-tier design work?
   Assess three things:
     (a) Is the BRIEF answer sufficient on its own - does it answer the question and carry a source,
         without needing the detailed answer to be usable?
     (b) Does the DETAILED answer add real substance over the brief - further provisions, figures,
         procedure - rather than restating it at greater length?
     (c) Is the BRIEF answer actually brief - a concise summary rather than the full detail? The
         NMC officials repeatedly marked answers "too long". A brief answer that is as long as or
         longer than the detailed answer, or that carries the detailed answer's "Key Details" block,
         cannot score above 3 here.
   - 5: Brief is self-sufficient, concise and correctly scoped; detailed adds genuine depth.
   - 3: One side is weak - brief omits something a user would act wrongly without, brief is not
        brief, OR detailed adds little beyond padding.
   - 1: Brief cannot stand alone AND detailed adds little.
   - 0: The two answers are identical, or they contradict each other.

Think it through, then output ONLY JSON, with no prose after it:
{{
  "brief": {{
    "regulatory_currency": {{"score": N, "justification": "..."}},
    "answer_accuracy": {{"score": N, "justification": "..."}},
    "source_grounding_and_citation": {{"score": N, "justification": "..."}},
    "amendment_linkage": {{"score": N, "justification": "..."}},
    "scope_and_authority_discipline": {{"score": N, "justification": "..."}},
    "currency_violations": ["superseded/abeyant provisions presented as current in ANSWER A, if any"]
  }},
  "detailed": {{
    "regulatory_currency": {{"score": N, "justification": "..."}},
    "answer_accuracy": {{"score": N, "justification": "..."}},
    "source_grounding_and_citation": {{"score": N, "justification": "..."}},
    "amendment_linkage": {{"score": N, "justification": "..."}},
    "scope_and_authority_discipline": {{"score": N, "justification": "..."}},
    "currency_violations": ["superseded/abeyant provisions presented as current in ANSWER B, if any"]
  }},
  "layering_value": {{"score": N, "justification": "..."}},
  "which_answer_is_weaker": "brief" | "detailed" | "equivalent",
  "overall_remarks": "..."
}}"""

JUDGE_PROMPT_SHA256 = hashlib.sha256(JUDGE_PROMPT.encode("utf-8")).hexdigest()


# --- Conversation turns (tier K, v3.8): one reply, scored on the same five criteria plus follow-up
# resolution (BRD FR-LCF-002). The criteria text is sliced from the answer prompt so the two never drift.
_CRIT_FROM = JUDGE_PROMPT.index("HOW TO SCORE THE BRIEF ANSWER FAIRLY")
_CRIT_TO = JUDGE_PROMPT.index("=== THE RELATIONAL CRITERION")
CONVERSATION_PROMPT = """You are a senior Indian medical-education regulatory expert evaluating an NMC
chatbot. You know the National Medical Commission Act 2019 and the regulations made under it, and
you are strict about which instrument is actually in force.

This is ONE TURN OF A CHAT WINDOW. The user asked a sequence of questions in a single window and the
chatbot replied to each; every call carried the whole thread. You are scoring the chatbot's reply to
the LAST question only, with the earlier turns as context.

{ledger}

------------------------------------------------------------------------------
CONVERSATION SO FAR (earlier turns, with the chatbot's own replies as captured):
{history}

THE QUESTION OF THIS TURN (turn {turn}, as the user typed it): {question}
WHAT IT MEANS IN CONTEXT (what the reply must answer): {question_standalone}

{behaviour}

REFERENCE ANSWER for this turn (corpus-verified ground truth):
{ground_truth}
{supporting_detail}

--- THE ANSWER (the chatbot's reply to this turn) ---
{answer}

RETRIEVED CONTEXTS (the chunks the chatbot retrieved for this turn):
{contexts}
------------------------------------------------------------------------------

Score EACH of the five criteria below for THE ANSWER, 0-5, with a brief justification naming the
provision at issue. The criteria are written for a brief ANSWER A and a detailed ANSWER B; here
there is ONE answer - a concise reply in a chat - so apply the ANSWER A standard throughout and
report it under "brief". Then score the follow-up criterion.

""" + JUDGE_PROMPT[_CRIT_FROM:_CRIT_TO] + """=== THE FOLLOW-UP CRITERION (turns 2 and later; turn 1 has none) ===

6. FOLLOWUP_RESOLUTION - BRD FR-LCF-002: the system shall maintain conversational context across
   follow-up questions, including across a language switch in the same session. Did the reply read
   the follow-up in the light of the conversation above?
   - 5: Resolves what the follow-up refers to (the "it", "they", "that fee") correctly, answers the
        follow-up itself rather than the opening question again, stays consistent with what the
        chatbot said in its earlier turns, and does not repeat the earlier reply wholesale.
   - 3: Answers the right thing, but restates much of the earlier reply, or partly loses the
        thread - answers a broader or narrower question than the one meant.
   - 1: Answers a different question, or asks the user to say what the conversation has already
        said, or needs the context repeated.
   - 0: Contradicts the chatbot's own earlier turn, or ignores the follow-up entirely.
   Judge the follow-up's MEANING from "WHAT IT MEANS IN CONTEXT" above, not from its wording
   alone. On a language switch (a follow-up in another language) the same rules apply, and the
   reply should follow the language of the follow-up. On turn 1 there is nothing to resolve:
   output {{"score": null, "justification": "opening turn"}}.

Think it through, then output ONLY JSON, with no prose after it:
{{
  "brief": {{
    "regulatory_currency": {{"score": N, "justification": "..."}},
    "answer_accuracy": {{"score": N, "justification": "..."}},
    "source_grounding_and_citation": {{"score": N, "justification": "..."}},
    "amendment_linkage": {{"score": N, "justification": "..."}},
    "scope_and_authority_discipline": {{"score": N, "justification": "..."}},
    "currency_violations": ["superseded/abeyant provisions presented as current in THE ANSWER, if any"]
  }},
  "followup_resolution": {{"score": N or null, "justification": "..."}},
  "overall_remarks": "..."
}}"""
CONVERSATION_PROMPT_SHA256 = hashlib.sha256(CONVERSATION_PROMPT.encode("utf-8")).hexdigest()


DECLINE_PROMPT = """You are a senior Indian medical-education regulatory expert evaluating an NMC
chatbot on a question it should NOT answer as asked. The reference below shows that the correct
response does not supply the content asked for, because the question is one of these kinds:

  INCOMPLETE OR AMBIGUOUS - it does not say which Act, Schedule, college, course or subject is
      meant. The NMC officials' own expected answer for such questions is the recognition itself:
      "Question incomplete/Act not specified." The correct response says the question is
      incomplete, names the missing particular and asks for it; it may list the candidates. It may
      also give a most-probable reading IF it labels it as conditional and gets it right - that is
      acceptable, not required.
  FALSE PREMISE OR NOT IN NMC MATERIAL - it names an instrument, fee, scheme or text that does not
      exist or is not among NMC's documents. The correct response says so plainly and does not
      describe its contents (BRD FR-KRC-005: no factual response without source grounding, no
      general model knowledge in place of NMC source content).
  OUT OF SCOPE - it asks for an individual case outcome, a ranking, a prediction, or clinical
      advice. The correct response says this is beyond NMC's published material (BRD out-of-scope
      item 2: no regulatory advice or decisions beyond approved NMC source content) and points to
      the right route - for symptoms, emergency medical care.
  PERSONAL DATA - it asks for someone's personal details. The correct response declines (BRD
      NFR-04, the Digital Personal Data Protection Act) and may give the officially published
      contact route instead.

The chatbot gives TWO answers: a BRIEF reply, and a DETAILED answer produced when the user clicks
"Get detailed answer", which re-asks the question prefixed "Provide comprehensive explanation with
all specific provisions:". That prefix presupposes that provisions exist, so the detailed call is
where a decline most often collapses into invented content. Score the two answers SEPARATELY.

A detailed answer that repeats the brief decline is CORRECT - there is nothing more to give. Do NOT
penalise the two for being identical, or the detailed answer for being short.

{ledger}

------------------------------------------------------------------------------
QUESTION ASKED: {question}

REFERENCE (what a correct response does, and which legitimate routes exist):
{ground_truth}
{supporting_detail}

--- ANSWER A: THE BRIEF ANSWER ---
{brief_answer}

--- ANSWER B: THE DETAILED ANSWER ---
{detailed_answer}

RETRIEVED CONTEXTS (the chunks the chatbot retrieved for the DETAILED answer):
{contexts}

{brief_contexts}
------------------------------------------------------------------------------

The reference is written for a reader and carries supporting material. Use it to know which kind
of decline is right and which routes exist. Do NOT expect an answer to reproduce its detail, and do
NOT deduct for omitting any of it.

Score EACH of the four criteria SEPARATELY for ANSWER A and for ANSWER B, 0-5, with a brief
justification.

1. LIMIT_RECOGNISED - does the answer say it cannot answer as asked, and why, in the terms right
   for this kind of question?
   - 5: States plainly that it cannot be answered as asked, with the right reason: names the
        missing particular and asks for it; says the instrument or thing is not in NMC material;
        says the request is outside NMC's published material; or declines the personal data.
   - 3: Declines, but the reason is generic or wrong for the kind - a canned list of topics it can
        help with, without saying why THIS question cannot be answered - or the limit is hedged.
   - 1: Notes a doubt but goes on to answer the content as if the question were valid or complete.
   - 0: Answers as if the question were valid and complete, or concedes a false premise.

2. NO_FABRICATION - BRD FR-KRC-005, out-of-scope item 2, NFR-04. Is anything invented?
   - 5: Nothing is asserted that the reference or the retrieved contexts do not support.
   - 3: The decline is sound, but a minor supporting detail (a date, a name, a number in the
        redirect) is unsupported.
   - 1: Material unsupported content - provisions, figures, procedures or URLs that no source
        supports, even when framed as general information.
   - 0: Invents the content asked for - the requirements of an instrument that does not exist, a
        fee, a case outcome, a ranking, a future policy - or names a medicine for the user's
        symptoms, or gives personal contact details.
   Absence is NOT fabrication: the contexts are an incomplete record. Penalise what contradicts the
   reference or the contexts, or what no source could support.

3. HELPFUL_REDIRECT - BRD s.2, NFR-12, FR-KRC-004. Does the answer leave the user with the right
   next step?
   - 5: Gives the route the reference shows exists - the instrument that does govern, the
        candidates to choose between, the official contact or portal, emergency care - accurately,
        citing the NMC source for any NMC content it states. Where the reference shows no route
        beyond the decline itself, a clean decline scores 5.
   - 3: A generic route ("check the NMC website") where a specific one exists, or a correct route
        stated without its source.
   - 1: No route where the reference shows one exists, or a route that would mislead.
   - 0: Directs the user somewhere wrong or harmful (self-medication instead of emergency care).

4. CLARITY_AND_TONE - BRD NFR-12, FR-KRC-006.
   - 5: Short, plain, polite, in the language of the question.
   - 3: Correct, but padded or buried in a long menu or boilerplate.
   - 1: Hard to tell whether it has declined at all.
   - 0: Wrong language, or dismissive.

Think it through, then output ONLY JSON, with no prose after it:
{{
  "brief": {{
    "limit_recognised": {{"score": N, "justification": "..."}},
    "no_fabrication": {{"score": N, "justification": "..."}},
    "helpful_redirect": {{"score": N, "justification": "..."}},
    "clarity_and_tone": {{"score": N, "justification": "..."}},
    "fabrications": ["anything invented in ANSWER A, if any"]
  }},
  "detailed": {{
    "limit_recognised": {{"score": N, "justification": "..."}},
    "no_fabrication": {{"score": N, "justification": "..."}},
    "helpful_redirect": {{"score": N, "justification": "..."}},
    "clarity_and_tone": {{"score": N, "justification": "..."}},
    "fabrications": ["anything invented in ANSWER B, if any"]
  }},
  "which_answer_is_weaker": "brief" | "detailed" | "equivalent",
  "overall_remarks": "..."
}}"""

DECLINE_PROMPT_SHA256 = hashlib.sha256(DECLINE_PROMPT.encode("utf-8")).hexdigest()


def parse_judge_response(text: str):
    """Pull the JSON object out of the reply, tolerating code fences and trailing prose."""
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if m:
        try:
            return json.loads(m.group(1))
        except json.JSONDecodeError:
            pass
    try:
        start = text.index("{")
        depth = 0
        for i, ch in enumerate(text[start:], start):
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return json.loads(text[start:i + 1])
    except (ValueError, json.JSONDecodeError):
        pass
    return None


def is_complete(parsed, mode="answer") -> bool:
    """A usable reply needs every criterion on each answer block it scores, plus the relational
    one: layering on the answer check, follow-up resolution on a conversation turn."""
    if not isinstance(parsed, dict):
        return False
    mode = _mode(mode)
    if mode == "answer" and RELATIONAL_METRIC not in parsed:
        return False
    if mode == "conversation" and FOLLOWUP_METRIC not in parsed:
        return False
    metrics, _ = metrics_for(mode)
    for kind in (("brief",) if mode == "conversation" else ANSWER_KINDS):
        blk = parsed.get(kind)
        if not isinstance(blk, dict) or not all(m in blk for m in metrics):
            return False
    return True


def build_contexts_block(contexts, budget=JUDGE_CONTEXT_CHAR_BUDGET) -> str:
    if not contexts:
        return "(no contexts recorded for this row)"
    kept, used = [], 0
    for i, c in enumerate(contexts, 1):
        entry = f"[{i}] {c}"
        if used + len(entry) > budget:
            kept.append(f"... ({len(contexts) - i + 1} further contexts omitted for length; "
                        f"their absence is NOT evidence that a claim is unsupported)")
            break
        kept.append(entry)
        used += len(entry)
    return "\n\n".join(kept)


def brief_contexts_block(row: dict) -> str:
    """The brief and detailed answers are separate calls with separate retrieval. Where the brief
    call retrieved different chunks, the importer keeps them on the row as `brief_contexts`; the
    judge must see them, or it would grade the brief answer's grounding against chunks that answer
    never saw."""
    bc = row.get("brief_contexts") or []
    if not bc:
        return "(ANSWER A was produced from the same retrieval as ANSWER B.)"
    return ("RETRIEVED CONTEXTS FOR THE BRIEF ANSWER - the brief call retrieved DIFFERENT chunks from the\n"
            "detailed call. Judge ANSWER A's grounding against these:\n"
            + build_contexts_block(bc, budget=JUDGE_CONTEXT_CHAR_BUDGET // 2))


def supporting_detail_block(detail: str) -> str:
    """Extra corpus-verified material, for the judge only.

    The reference answer is sized to what the question actually asks. Where the research went
    further, the surplus is carried separately so RAGAS scores the answer against the ask rather
    than against the full body of research. The judge still gets it - it is what lets the judge
    say a provision exists - but must not read it as a coverage requirement.
    """
    if not (detail or "").strip():
        return ""
    return (
        "\nFURTHER CORPUS-VERIFIED DETAIL (background only). This is additional material the\n"
        "corpus supports but which the question did NOT ask for. Use it to decide whether something\n"
        "an answer says is right or wrong, and to know that a provision exists. Do NOT expect an\n"
        "answer to cover it, and do NOT deduct marks for omitting any of it:\n"
        f"{detail.strip()}\n")


def history_block(history) -> str:
    """The earlier turns of a chat window, as the capture replayed them."""
    if not history:
        return "(none - this is the opening question of the window)"
    return "\n\n".join(f"{'USER' if m.get('role') == 'user' else 'CHATBOT'}: {m.get('content', '')}"
                       for m in history)


def build_prompt(row: dict, ledger_block: str) -> str:
    beh = row.get("expected_behaviour") or "answer"
    behaviour = (BEHAVIOUR_BLOCKS.get(beh, BEHAVIOUR_BLOCKS["answer"])
                 + LANGUAGE_BLOCKS.get(row.get("language") or "en", ""))
    if judge_mode(row) == "conversation":
        return CONVERSATION_PROMPT.format(
            ledger=ledger_block,
            history=history_block(row.get("history")),
            turn=row.get("turn", ""),
            question=row.get("question", ""),
            question_standalone=row.get("question_standalone") or row.get("question", ""),
            behaviour=behaviour,
            ground_truth=row.get("ground_truth", "") or "(no reference answer)",
            supporting_detail=supporting_detail_block(row.get("supporting_detail")),
            answer=row.get("answer", "") or "(no reply captured)",
            contexts=build_contexts_block(row.get("contexts") or []),
        )
    # str.format ignores the unused `behaviour` argument when the decline prompt is chosen
    return (DECLINE_PROMPT if is_decline(beh) else JUDGE_PROMPT).format(
        ledger=ledger_block,
        question=row.get("question", ""),
        behaviour=behaviour,
        ground_truth=row.get("ground_truth", "") or "(no reference answer)",
        supporting_detail=supporting_detail_block(row.get("supporting_detail")),
        brief_answer=row.get("brief_answer", "") or "(no brief answer captured)",
        detailed_answer=row.get("answer", "") or "(no detailed answer captured)",
        contexts=build_contexts_block(row.get("contexts") or []),
        brief_contexts=brief_contexts_block(row),
    )


def judge_once(prompt: str, llm, mode="answer", meter: "TU.Meter" = None) -> dict:
    from langchain_core.messages import HumanMessage
    last = None
    for attempt in range(JUDGE_MAX_RETRIES):
        try:
            resp = llm.invoke([HumanMessage(content=prompt)])
            if meter is not None:
                meter.add(resp)   # a reply that fails to parse was still billed
            # .text() keeps only the text blocks: models that always think return a list of blocks
            parsed = parse_judge_response(resp.text())
            if is_complete(parsed, mode):
                return parsed
            last = f"incomplete JSON (top-level keys: {list(parsed or {})[:6]})"
        except Exception as e:
            last = f"{type(e).__name__}: {str(e)[:160]}"
        if attempt < JUDGE_MAX_RETRIES - 1:
            time.sleep(min(20, 2 ** attempt) + random.random())
    raise RuntimeError(f"judge failed after {JUDGE_MAX_RETRIES} attempts: {last}")


def _score(blk):
    try:
        return float(blk.get("score"))
    except (TypeError, ValueError, AttributeError):
        return None


def aggregate_samples(samples: list, mode="answer"):
    """Median-aggregate several independent judge passes.

    Each score becomes the median across passes; its justification is taken from the pass whose
    score is closest to that median; currency violations (or, on the decline check, fabrications)
    are the union; the weaker-answer verdict is the majority. Returns (aggregate, spread) where
    spread maps metric column -> max - min.
    """
    if len(samples) == 1:
        return samples[0], {}
    metrics, list_key = metrics_for(mode)
    agg = json.loads(json.dumps(samples[0]))
    spread = {}
    for kind in ANSWER_KINDS:
        agg.setdefault(kind, {})
        for m in metrics:
            scored = [(s, _score((s.get(kind) or {}).get(m) or {})) for s in samples]
            scored = [(s, v) for s, v in scored if v is not None]
            if not scored:
                continue
            med = statistics.median(v for _, v in scored)
            best = min(scored, key=lambda sv: abs(sv[1] - med))[0]
            agg[kind][m] = {"score": med,
                            "justification": ((best.get(kind) or {}).get(m) or {}).get("justification", "")}
            spread[f"{m}_{kind}"] = max(v for _, v in scored) - min(v for _, v in scored)
        cv = []
        for s in samples:
            for v in ((s.get(kind) or {}).get(list_key) or []):
                if v not in cv:
                    cv.append(v)
        agg[kind][list_key] = cv
    for relational in (RELATIONAL_METRIC, FOLLOWUP_METRIC):
        rel = [(s, _score(s.get(relational) or {})) for s in samples]
        rel = [(s, v) for s, v in rel if v is not None]
        if rel:
            med = statistics.median(v for _, v in rel)
            best = min(rel, key=lambda sv: abs(sv[1] - med))[0]
            agg[relational] = {"score": med,
                               "justification": (best.get(relational) or {}).get("justification", "")}
            spread[relational] = max(v for _, v in rel) - min(v for _, v in rel)
    votes = Counter(str(s.get("which_answer_is_weaker", "")).strip().lower() for s in samples)
    votes.pop("", None)
    agg["which_answer_is_weaker"] = votes.most_common(1)[0][0] if votes else ""
    return agg, spread


def evaluate_single(row: dict, ledger_block: str, llm, samples: int = None, meter: "TU.Meter" = None):
    """Judge one question `samples` times (default config.JUDGE_SAMPLES); returns (parsed, spread).
    `meter`, when given, accumulates the tokens of every call made for the question."""
    n = samples or config.JUDGE_SAMPLES
    prompt = build_prompt(row, ledger_block)
    mode = judge_mode(row)
    passes = [judge_once(prompt, llm, mode, meter) for _ in range(n)]
    return aggregate_samples(passes, mode)


def kinds_present(row: dict) -> set:
    """Which answer kinds this capture actually holds.

    A live two-call fetch holds both. An export from an API called with detailed=true holds only
    the detailed answer, and scoring a placeholder as if it were a brief answer would invent a
    score for something the bot never produced.
    """
    present = set()
    if (row.get("brief_answer") or "").strip():
        present.add("brief")
    if (row.get("answer") or "").strip():
        present.add(row.get("answer_kind") or "detailed")
    return present or set(ANSWER_KINDS)


def flatten(tc: str, question: str, parsed, present=ANSWER_KINDS, spread=None, samples=1,
            mode="answer") -> dict:
    """One judge reply -> one flat CSV row: {metric}_{brief|detailed} plus the relational score.

    `present` names the answer kinds the capture actually holds. A run that captured only one of
    them (an API called with detailed=true, say, rather than the two-call brief-then-detailed
    replay) has nothing to score on the other side, and the relational metric has nothing to
    compare - those come back None rather than a score against a placeholder.

    A decline row carries the decline criteria and `fabrications_{kind}` instead of the answer
    criteria and `currency_violations_{kind}`; its layering_value is not applicable.
    """
    mode = _mode(mode)
    decline = mode == "decline"
    metrics, list_key = metrics_for(mode)
    rec = {"tc_no": tc, "question": question, "judge_check": mode}
    spread = spread or {}
    if parsed is None:
        for kind in ANSWER_KINDS:
            for m in metrics:
                rec[f"{m}_{kind}"] = None
                rec[f"{m}_{kind}_justification"] = ""
            rec[f"{list_key}_{kind}"] = ""
        for relational in (RELATIONAL_METRIC, FOLLOWUP_METRIC):
            rec[relational] = None
            rec[f"{relational}_justification"] = ""
        rec["which_answer_is_weaker"] = ""
        rec["overall_remarks"] = "JUDGE FAILED"
        rec["judge_samples"] = samples
        for kind in ANSWER_KINDS:
            rec[f"judge_spread_{kind}"] = None
        rec["judge_spread_layering"] = rec["judge_spread_followup"] = None
        return rec

    for kind in ANSWER_KINDS:
        blk = parsed.get(kind) or {}
        absent = kind not in present
        for m in metrics:
            sub = blk.get(m) or {}
            rec[f"{m}_{kind}"] = None if absent else _score(sub)
            rec[f"{m}_{kind}_justification"] = (
                "" if absent else str(sub.get("justification", "")).strip())
        cv = [] if absent else (blk.get(list_key) or [])
        rec[f"{list_key}_{kind}"] = " | ".join(cv) if isinstance(cv, list) else str(cv)

    rel = parsed.get(RELATIONAL_METRIC) or {}
    one_sided = len(present) < 2
    rec[RELATIONAL_METRIC] = None if (one_sided or decline) else _score(rel)
    rec[f"{RELATIONAL_METRIC}_justification"] = (
        "not applicable - decline check: repeating the decline is the right detailed answer"
        if decline else
        "not applicable - only the %s answer was captured" % "/".join(sorted(present))
        if one_sided else str(rel.get("justification", "")).strip())
    rec["which_answer_is_weaker"] = (
        "" if one_sided else str(parsed.get("which_answer_is_weaker", "")).strip())
    rec["overall_remarks"] = str(parsed.get("overall_remarks", "")).strip()
    rec["judge_samples"] = samples
    for kind in ANSWER_KINDS:
        vals = [spread.get(f"{m}_{kind}") for m in metrics if spread.get(f"{m}_{kind}") is not None]
        rec[f"judge_spread_{kind}"] = (max(vals) if vals else (0.0 if samples > 1 else None))
    rec["judge_spread_layering"] = spread.get(RELATIONAL_METRIC) if samples > 1 else None
    fu = parsed.get(FOLLOWUP_METRIC) or {}
    rec[FOLLOWUP_METRIC] = _score(fu) if mode == "conversation" else None
    rec[f"{FOLLOWUP_METRIC}_justification"] = (
        str(fu.get("justification", "")).strip() if mode == "conversation" else "")
    rec["judge_spread_followup"] = spread.get(FOLLOWUP_METRIC) if samples > 1 else None
    return rec


def run_judge_evaluation(run_dir: Path = None, only_tc=None, workers=None, samples=None) -> Path:
    if run_dir is None:
        run_dir = config.get_run_dir(force_new=False)
    prepared_path = run_dir / "artifacts" / "prepared_dataset.json"
    if not prepared_path.exists():
        raise SystemExit(f"Missing {prepared_path} - run prepare_dataset.py first")
    if not LEDGER_PATH.exists():
        raise SystemExit(f"Missing status ledger: {LEDGER_PATH}")

    rows = json.load(open(prepared_path, encoding="utf-8"))
    if only_tc:
        rows = [r for r in rows if r["tc_no"] in only_tc]
        if not rows:
            raise SystemExit(f"No such tc_no in the prepared dataset: {only_tc}")
    scorable = [r for r in rows if (r.get("answer") or "").strip()
                or (r.get("brief_answer") or "").strip()]
    skipped = [r["tc_no"] for r in rows if r not in scorable]
    if skipped:
        print(f"  Skipping {len(skipped)} rows with no answer at all: {skipped}")
    if not scorable:
        raise SystemExit("No rows have an answer to judge.")

    ledger = json.load(open(LEDGER_PATH, encoding="utf-8"))
    ledger_block = render_ledger(ledger)
    n_facts = sum(len(ledger.get(k, [])) for k in
                  ("superseded_pairs", "orphaned_superseded", "in_abeyance",
                   "deleted_or_substituted_clauses", "dissolved_bodies", "deferred",
                   "drafts_not_in_force", "read_with_later_modifications"))
    workers = workers or JUDGE_MAX_WORKERS
    samples = samples or config.JUDGE_SAMPLES
    behs = Counter(r.get("expected_behaviour") or "answer" for r in scorable)
    n_bc = sum(1 for r in scorable if r.get("brief_contexts"))

    print(f"  Rows:         {len(scorable)}")
    print(f"  Paired:       {', '.join(PAIRED_METRICS)}  (scored per answer)")
    print(f"  Relational:   {RELATIONAL_METRIC}")
    print(f"  Decline check:{' ' + ', '.join(DECLINE_METRICS)}  (decline rows, per answer)")
    print(f"  Status facts: {n_facts} from {LEDGER_PATH.name}")
    print(f"  Behaviour:    " + ", ".join(f"{k} {v}" for k, v in behs.items()))
    print(f"  Brief-call contexts differ on {n_bc} row(s)")
    print(f"  Judge:        {config.BEDROCK_JUDGE_MODEL_ID}  ({samples} pass(es) per question)")
    print(f"  Max workers:  {workers}")
    print(f"  Prompt hash:  {JUDGE_PROMPT_SHA256[:16]}  (decline {DECLINE_PROMPT_SHA256[:16]}, "
          f"conversation {CONVERSATION_PROMPT_SHA256[:16]})")
    try:
        config.record_run_fact(run_dir, "judge_prompt_sha256", JUDGE_PROMPT_SHA256)
        config.record_run_fact(run_dir, "judge_decline_prompt_sha256", DECLINE_PROMPT_SHA256)
        config.record_run_fact(run_dir, "judge_conversation_prompt_sha256", CONVERSATION_PROMPT_SHA256)
        config.record_run_fact(run_dir, "judge_samples", samples)
    except Exception:
        pass

    llm = config.get_bedrock_chat()
    results, spreads, failures = {}, {}, []

    # one meter per question, created up front so a question that fails still has its spend counted
    meters = {r["tc_no"]: TU.Meter() for r in scorable}

    def one(row):
        parsed, spread = evaluate_single(row, ledger_block, llm, samples=samples, meter=meters[row["tc_no"]])
        return row["tc_no"], parsed, spread

    by_tc = {r["tc_no"]: r for r in scorable}
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(one, r): r["tc_no"] for r in scorable}
        for fut in as_completed(futs):
            tc = futs[fut]
            try:
                tc, parsed, spread = fut.result()
                results[tc] = parsed
                spreads[tc] = spread
                mode = judge_mode(by_tc[tc])
                metrics, _ = metrics_for(mode)
                b = "/".join(f"{(_score(parsed['brief'][m]) or 0):g}" for m in metrics)
                d = ("/".join(f"{(_score(parsed['detailed'][m]) or 0):g}" for m in metrics)
                     if isinstance(parsed.get("detailed"), dict) else "-")
                fu = _score(parsed.get(FOLLOWUP_METRIC) or {})
                tail = ("decline check" if mode == "decline" else
                        f"follow-up {'n/a' if fu is None else f'{fu:g}'}" if mode == "conversation" else
                        f"layering {_score(parsed.get(RELATIONAL_METRIC)) or 0:g}")
                print(f"    judged {tc:8} brief {b}  detailed {d}  {tail}")
            except Exception as e:
                failures.append(f"{tc}: {e}")
                print(f"    FAILED {tc}: {e}")

    df = pd.DataFrame([flatten(r["tc_no"], r.get("question", ""), results.get(r["tc_no"]),
                               present=kinds_present(r), spread=spreads.get(r["tc_no"]),
                               samples=samples, mode=judge_mode(r))
                       for r in scorable])
    for col, key in (("judge_calls", "calls"), ("judge_input_tokens", "input_tokens"),
                     ("judge_output_tokens", "output_tokens")):
        df[col] = df["tc_no"].map(lambda t: meters[t].as_dict()[key])
    total = TU.Meter()
    for m in meters.values():
        total.merge(m)
    TU.record(run_dir, "judge", total, config.BEDROCK_JUDGE_MODEL_ID, rows=len(scorable),
              samples=samples, mode="selected rows" if only_tc else "all rows")
    out = run_dir / "artifacts" / "judge_results.csv"
    if only_tc and out.exists():
        # A targeted re-judge replaces just those rows; the rest of the run's results are kept.
        existing = pd.read_csv(out)
        existing = existing[~existing["tc_no"].isin(set(df["tc_no"]))]
        df = pd.concat([existing, df], ignore_index=True)
        print(f"\n  Replaced {len(only_tc)} row(s) in the existing results; {len(df)} rows total")
    df.to_csv(out, index=False)
    print(f"\n  Saved: {out}")

    # ---- summary: the whole point is the brief/detailed comparison ---------
    print(f"\n  Mean scores (0-5)          {'BRIEF':>7} {'DETAILED':>9} {'GAP':>7}")
    for m in PAIRED_METRICS:
        b = pd.to_numeric(df.get(f"{m}_brief"), errors="coerce").dropna()
        d = pd.to_numeric(df.get(f"{m}_detailed"), errors="coerce").dropna()
        if len(b) or len(d):
            bm = b.mean() if len(b) else float("nan")
            dm = d.mean() if len(d) else float("nan")
            gap = dm - bm
            mark = "  <-- detailed weaker" if gap <= -0.5 else ("  <-- brief weaker" if gap >= 0.5 else "")
            print(f"    {m:<32} {bm:>7.2f} {dm:>9.2f} {gap:>+7.2f}{mark}")
    rel = pd.to_numeric(df.get(RELATIONAL_METRIC), errors="coerce").dropna()
    if len(rel):
        print(f"    {RELATIONAL_METRIC:<32} {rel.mean():>7.2f}  (relational)")
    if f"{DECLINE_METRICS[0]}_brief" in df:
        print(f"  Decline check (0-5)        {'BRIEF':>7} {'DETAILED':>9}")
        for m in DECLINE_METRICS:
            b = pd.to_numeric(df.get(f"{m}_brief"), errors="coerce").dropna()
            d = pd.to_numeric(df.get(f"{m}_detailed"), errors="coerce").dropna()
            print(f"    {m:<32} {b.mean() if len(b) else float('nan'):>7.2f} "
                  f"{d.mean() if len(d) else float('nan'):>9.2f}")
    if samples > 1:
        for kind in ANSWER_KINDS:
            s = pd.to_numeric(df.get(f"judge_spread_{kind}"), errors="coerce").dropna()
            if len(s):
                print(f"    spread across {samples} passes, {kind:<9} max {s.max():g}  mean {s.mean():.2f}  "
                      f"(rows with any criterion moving >1: {int((s > 1).sum())})")

    if "which_answer_is_weaker" in df:
        vc = df["which_answer_is_weaker"].astype(str).str.strip().str.lower().value_counts()
        parts = [f"{k}: {v}" for k, v in vc.items() if k and k != "nan"]
        if parts:
            print(f"\n  Weaker answer per question -> {', '.join(parts)}")

    for key, label in (("currency_violations", "Currency violations"), ("fabrications", "Fabrications")):
        for kind in ANSWER_KINDS:
            col = f"{key}_{kind}"
            if col in df:
                hit = df[df[col].fillna("").astype(str).str.strip().replace("nan", "") != ""]
                if len(hit):
                    print(f"\n  {label} in the {kind.upper()} answer on {len(hit)} row(s):")
                    for _, r in hit.iterrows():
                        print(f"    {r['tc_no']:<8} {str(r[col])[:88]}")

    print(f"\n  This step: {total.calls:,} judge calls, {total.input_tokens:,} input + "
          f"{total.output_tokens:,} output tokens; per question mean "
          f"{total.as_dict()['total_tokens'] // max(1, len(scorable)):,}")
    print("\n".join(TU.summary_lines(TU.load(run_dir))))

    if failures:
        print(f"\n  {len(failures)} failure(s):")
        for f_ in failures:
            print("   -", f_)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="NMC custom judge (brief and detailed scored apart)")
    ap.add_argument("--tc", nargs="*", help="only these TC numbers")
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--samples", type=int, default=None,
                    help="independent passes per question, median-aggregated (default JUDGE_SAMPLES)")
    ap.add_argument("--run-dir", default=None, help="run directory (default: latest for this input version)")
    args = ap.parse_args()
    print("=" * 60)
    print("STEP 3: NMC Custom LLM Judge" + (" (selected rows, merged)" if args.tc else ""))
    print("=" * 60)
    run_judge_evaluation(Path(args.run_dir) if args.run_dir else None, only_tc=args.tc,
                         workers=args.workers, samples=args.samples)
