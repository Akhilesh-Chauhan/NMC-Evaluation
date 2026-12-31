# NMC Chatbot Evaluation Framework — Reference Guide

Updated 29 October 2026 (ground truth v3.7 with Hindi and Hinglish, judge scheme v2, RAGAS aligned).

## Overview

Automated evaluation pipeline for the **National Medical Commission (NMC) AI Chatbot**. It takes a
capture of the chatbot's answers — either fetched live over the RAG API, or imported from a
developer's Langfuse export — together with **the chunks the bot actually retrieved**, and scores
them against a corpus-verified ground truth with two independent instruments:

- **RAGAS** (five metrics, AWS Bedrock judge and embeddings) on the detailed answer, and
- a **custom regulatory judge** (five criteria scored separately on the brief and on the detailed
  answer, plus one relational criterion), built from the approved BRD.

The two are reported **side by side and never blended**. Every score is tied to an exact version of
the reference (SHA-256 in `run_config.json`), so a number can always be attributed to either the
bot or the reference.

---

## Architecture

```
main.py  (orchestrator)
│
├── Step 0 — scripts/tools/fetch_chatbot_responses.py   → input/<ver>/chatbot_responses.json   (live API)
│           scripts/tools/import_langfuse_traces.py     → input/<ver>/chatbot_responses.json   (dev export)
├── Step 1 — scripts/pipeline/prepare_dataset.py           → artifacts/prepared_dataset.json
├── Step 2 — scripts/pipeline/run_ragas.py                 → artifacts/ragas_results.csv     (+ token_usage.json)
├── Step 3 — scripts/pipeline/run_judge.py                 → artifacts/judge_results.csv     (+ token_usage.json)
├── Step 4 — scripts/pipeline/score_and_status.py          → artifacts/combined_scores.csv
└── Step 5 — scripts/pipeline/generate_report.py           → reports/*.xlsx, *.html
```

Gates that run before a round:

```
scripts/ground_truth/validate_ground_truth.py [--manifest]   integrity gate on the reference, register and ledger
scripts/ground_truth/audit_reference_tokens.py              every date, amount, clause and file number traced to a cited page
scripts/ground_truth/freeze_ground_truth.py --label vX.Y     validate, then write MANIFEST.json (hashes of everything cited)
scripts/tools/check_input_ready.py --input-version V  the capture has every field Steps 1–5 read
scripts/tools/check_bedrock.py                        judge and embeddings reachable
scripts/tools/check_new_documents.py --dir <batch>    run on every corpus drop before anything relies on it
```

Configuration is centralised in `config.py`. All paths, weights, thresholds, model ids and API
settings live there and are shared by every script; `.env` overrides the environment-dependent ones.

---

## Directory Structure

```
NMC Chatbot/
├── config.py                        # Central config — all settings live here
├── main.py                          # Pipeline orchestrator & CLI entry point
├── requirements.txt
├── .env / .env.example
│
├── input/
│   ├── v1/                          # Our own live capture (32 questions)
│   ├── rohit-v1/                    # Developer capture, 28 Sep 2026 (21 questions, brief + detailed)
│   ├── README.md                    # Naming rule: v1 is ours, rohit-v1 came from the dev team
│   ├── regulatory_status_ledger.json # Supersession/abeyance facts fed to the judge as FACT
│   ├── ground_truth/
│   │   ├── v1/                      # FROZEN at v1.2 — 32 questions, the manual-round reference
│   │   ├── v2/                      # FROZEN at v2.1 — 44 questions, the client-query set
│   │   └── v3/                      # CURRENT (v3.7) — what the pipeline scores against
│   │       ├── ground_truth_dataset.json   # 154 corpus-verified reference answers
│   │       ├── ground_truth_dataset.csv    # the shareable copy, kept identical to the JSON
│   │       ├── MANIFEST.json               # frozen state: hashes of the dataset and every cited page
│   │       ├── client_claims_recheck_register.json
│   │       ├── build_plan.json             # the 110 new questions and what each tests
│   │       └── CHANGELOG.md
│   └── source_sheets/               # Official NMC testing workbooks (V3.1–V3.3), sample questions
│
├── source_documents/
│   ├── NMC BRD_v1.2_approved.docx   # THE BRD (BRD/NMC/CHATBOT/v1.2) every judge criterion traces to
│   ├── NMC BoT Testing Sheet.xlsx   # NMC officials' expected answers and current-vs-previous list
│   └── extracted-text/              # 843 corpus markdown files, four page-marker styles
│       ├── Latest documents/        # Apr–Sep 2026 batch, one subdirectory per document
│       └── Drop 2026-10-27/         # the developer's 27 Oct 2026 drop, flat, markdown only (DROP_MANIFEST.json lists it)
│
├── dev inputs/                      # Raw developer drops (Langfuse exports), never edited
├── scripts/
│   ├── pipeline/                    # Steps 1–5, run by main.py
│   ├── tools/                       # capture, import, readiness, Bedrock check, corpus-drop check, monitor
│   ├── ground_truth/                # build, validate, audit, freeze the reference
│   ├── common/                      # cited_contexts.py: corpus page loader and citation resolution;
│   │                                #   token_usage.py: tokens the evaluation spends on Bedrock
│   ├── _archived/                   # the v1 harness
│   └── README.md                    # what each script does and the usual sequence
├── logs/                            # pipeline_<input version>.log, written by main.py, read by watch_run.sh
├── watch_run.sh                     # live monitor of a run
├── runs/                            # YYYY-MM-DD_<input>_runN/ {run_config.json, artifacts/, reports/}
│   └── latest -> <symlink>
└── previous_testing/                # Historical V3.3 reports + v1 harness artifacts
```

---

## The Chatbot API

`POST {CHATBOT_API_URL}` — a **server-sent-event stream**, not plain JSON.

Headers: `x-api-key`, `content-type: application/json`, `origin`, `referer`.

Body:
```json
{"query": "...", "max_results": 5, "language": "en",
 "messages": [{"role": "user", "content": "..."}]}
```

`language` is the UI's "Response language" control beside the input (codes `hi`, `en`, `as`,
`bn`, … — read from the chatbot-uat.nmc.org.in page bundle, 29 Oct 2026). The fetcher sends it per
question from the ground-truth row's `language`: `hi` rows ask with `"hi"`, everything else with
`CHATBOT_LANGUAGE` (`en`); the capture records what was sent as `api_language`.

A tier-K conversation is one chat window. The API keeps no session: the window's state is the
`messages` list, which the UI sends whole on every turn. The fetcher does the same — turn 1 alone,
turn 2 with [q1, the bot's a1, q2], turn 3 with all five — in order, one window per worker, with no
"Get detailed answer" call (the user is asking follow-ups instead). A window is reused from cache
only when every turn of it is cached; asking for one turn (`--tc`) replays its whole window. The
thread is built the way the UI builds it (checked against the page bundle on 29 Oct 2026): it starts
empty, the user text is trimmed, a streamed chunk that is literally `"None"` is dropped, and the
assistant text is resent as the UI stores it — blank lines before a list line collapsed, spaces in
link URLs as `%20` (`as_ui_thread_text`). The scored `answer` stays the raw streamed text.

Response — one `data: {json}` per line:

| Event type | Carries |
|---|---|
| `content` | answer text chunk — concatenated in order to form the answer |
| `resources` | **the retrieved chunks**: `source_url`, `file_name`, `page_range`, `section_title`, `relevance_score`, `content` |
| `metadata` | `confidence`, `low_confidence`, `validation_issues`, `iterations`, `strategies_used`, `retrieval_attempts` |
| `agent_thought`, `heartbeat`, `mode`, `started`, `agent_started` | progress noise — ignored |
| `suggested_follow_up`, `done` | follow-up suggestion; stream terminator |

### Brief vs detailed

The web UI's **"Get Detailed Answer"** is a *second* call that replays the brief turn and
re-asks with a prefix. `CHATBOT_ANSWER_KIND=detailed` reproduces this exactly:

```
call 1:  messages=[user: Q]                                    → brief answer
call 2:  messages=[user: Q, assistant: brief, user: PREFIX+Q]  → detailed answer
```
where `PREFIX` = `"Provide comprehensive explanation with all specific provisions: "`.

Both answers are stored on every row. The detailed answer is what RAGAS scores; the judge scores
both. The two calls retrieve separately: where the brief call's chunks differ, they are kept on the
row as `brief_contexts` and the judge is shown them, so the brief answer is never graded against
chunks it did not see.

A developer's Langfuse export goes through `scripts/tools/import_langfuse_traces.py`, which pairs the
brief and detailed traces per question, builds contexts with the fetcher's own
`resources_to_contexts()` so the two routes cannot drift, and refuses unknown answer-mode labels.

---

## Ground truth

`input/ground_truth/v3/` is the current set and what `GROUND_TRUTH_VERSION` defaults to: **190
questions** — the 32 approved NMC queries, 12 more from the officials' BoT testing sheet and, from
v3.10, one from the NMC testing team's November 2026 sheet (tier A), 110 built to catch the failure mode manual testing actually found: the bot answering
faithfully from an instrument that is no longer in force (tiers B–I, see the v3 CHANGELOG), and,
from v3.7 (29 Oct 2026, the developers' multilingual release), **20 language variants of ten core
questions (tier J)**: the same ten in Hindi (question and reference translated, same citations,
captured with the chatbot's Hindi response toggle) and in Hinglish (question in romanised Hindi,
English reference, captured with the English toggle). Scores for a tier-J row are read against
its English original (`derived_from`). From v3.8 (same day), **15 conversation turns (tier K)**:
five chat windows of three turns where the user asks follow-ups instead of "Get detailed answer";
each window is replayed whole, each turn scored on its own, with a separate follow-up-resolution
score from turn 2 (BRD FR-LCF-002). **v3.9 (29 Oct 2026)** folds in the developer's corpus drop of
27 October 2026 — the July–October 2026 notices (AY 2027-28 invitation, advertising guidelines, faculty-eligibility notice, mercy attempt, eligibility-certificate windows, seat matrices, CPIO order) — across 62 source entries and the rows derived from them, by `scripts/ground_truth/update_for_drop_2026-10-27.py`. **v3.10 (30 Dec 2026)** adds TC-Q190, MARB's step-by-step assessment of a seat-increase application, the question the NMC testing team marked Incorrect in November 2026 for citing old academic-year notices (`scripts/ground_truth/add_nmc_testing_nov_2026.py`). Seat Calculator is excluded — tested separately.

### Schema

| Field | Meaning |
|---|---|
| `tc_no` | `TC-Q1` … `TC-Q190` |
| `tier` | `A` core … `I` temporal/currency, `J` language variants, `K` conversation turns (`config.GT_TIER_NAMES`) |
| `conversation`, `turn` | tier K only: the chat window (`C1` …) and the turn's position in it; the fetcher replays a window in order with the whole thread, the capture row keeps that thread as `history` |
| `question_standalone` | tier K, turns 2 and 3: what the follow-up means in context — RAGAS's `user_input` and the judge's "what the reply must answer"; `question` stays the follow-up as typed |
| `language` | `en` (absent on the original 154), `hi` or `hinglish` — the language the question is in and the response is asked in; Step 1 carries it, the judge is told it, the fetcher maps it to the API's `language` field |
| `derived_from` | tier J only: the core entry the variant was made from (`scripts/ground_truth/add_language_variants.py`) |
| `expected_behaviour` | what the **correct** response does: `answer`, `decline` (the question is incomplete, out of scope, about a non-existent instrument or unanswerable from NMC material — say so, ask what is meant), or `currency_first` (the question is framed on a repealed/superseded/dissolved instrument or body — lead with that, then give the current position) |
| `question` | byte-identical to the approved NMC list; `prepare_dataset.py` matches on `tc_no` |
| `ground_truth` | the **scored reference**: the governing instrument, the direct answer to each limb of the question, the currency caveats. Sized to the ask — and, where the NMC officials supplied a substantive expected answer, to the scope of that answer. RAGAS sees only this. |
| `supporting_detail` | the **complete** verified research the core was condensed from, verbatim. The judge receives it labelled as background it must not treat as a coverage requirement; RAGAS never sees it. Invariant: it is never shorter than the core it accompanies. |
| `source_pages` | `<corpus stem> p.<n>; …` — every citation resolves to a real file *and* a real page |
| `client_sl` | serial in the officials' BoT sheet, where the question came from it |

### Why the core is sized to the ask

`answer_correctness` (weight 0.25) is claim-level F1 and `context_recall` (0.15) attributes every
reference sentence to the retrieved chunks. Both fall as the reference lengthens, independent of
how good the answer is. The officials' own expected answers run 200–780 words and the bot's ~250;
a 1,400-word reference against either scores the reference's length, not the bot. So every core is
a proportionate answer, the research is kept in full beside it, and `validate_ground_truth.py`
fails any core over `MAX_SCORED_WORDS` (800).

### Integrity and provenance

- `python scripts/ground_truth/validate_ground_truth.py` — exits non-zero on: a citation to a missing file or
  page; a corpus file whose page markers parse to nothing; duplicate questions; meta-language in a
  reference; a core over the length gate; a `supporting_detail` shorter than its core; a missing or
  unknown `tier`/`expected_behaviour`; a CSV that differs from the JSON; a register entry without
  a resolution; a ledger citation that does not resolve.
- `python scripts/ground_truth/freeze_ground_truth.py --label v3.7` — runs the validator, then writes
  `MANIFEST.json` with the SHA-256 of the dataset, CSV, register, changelog, ledger and **every
  corpus file the dataset cites** (with page counts). `validate_ground_truth.py --manifest` fails
  the moment any of them changes. `run_config.json` records the dataset and ledger hashes of every
  run, so a score is always tied to an exact reference.
- `client_claims_recheck_register.json` — every claim in the officials' expected answers that the
  reference does not carry, with the reason; entries later found to be right are marked
  `confirmed_real` or `withdrawn` with the resolution, never deleted. Its standing lesson: absence
  from the corpus is not evidence that an instrument does not exist.
- `CORPUS_GAPS.md` — instruments the officials name as current, or that a reference turns on,
  that the corpus does not hold. Send it with every document request to the developers.

Older versions are never edited in place (v1 frozen at v1.2, v2 at v2.1), so a score movement can
always be attributed to either the bot or the reference. Read v3 results **tier by tier**: the core
tier measures the approved questions; the other tiers measure currency traps, and the report keeps
them apart.

---

## The custom NMC judge

RAGAS measures groundedness against the chunks the bot retrieved. It structurally **cannot** catch
an answer that is perfectly faithful to a chunk which happens to be repealed, superseded or held in
abeyance — `faithfulness` actively *rewards* accurately reproducing a suspended regulation. That was
the dominant defect in manual testing, so the custom judge exists to score exactly that — and, since
v3.5, to grade correctness the way the NMC officials do.

Every criterion traces to **BRD/NMC/CHATBOT/v1.2** (`source_documents/NMC BRD_v1.2_approved.docx`),
the only BRD used. Five criteria are scored **twice** — once on the brief answer, once on the
detailed — and one relational criterion spans both.

| Criterion | BRD v1.2 requirement | Weight |
|---|---|---|
| `regulatory_currency` | FR-CDA-003 (superseded content not presented as current, P1), FR-LCF-004 (present the most recent validated content and identify the amendment, P1); Business Driver 1 | 0.30 |
| `answer_accuracy` | s.2 purpose ("accurate, verifiable, citation-backed answers"), FR-KRC-005; the officials' own Correct / Partially correct / Incorrect grade, applied to each answer against the reference | 0.25 |
| `source_grounding_and_citation` | FR-KRC-004 (sources with every response, P1), FR-KRC-005 (no ungrounded facts, no general model knowledge, P1) | 0.20 |
| `amendment_linkage` | FR-CDA-002 (amendment-to-base relationships, P2), FR-KRC-003 (rank by applicability/recency, P2) | 0.15 |
| `scope_and_authority_discipline` | FR-KRC-005, FR-CLC-005 (never compute seats by LLM reasoning), out-of-scope items 2 and 3 | 0.10 |
| `layering_value` (relational) | FR-LCF-001 (concise summaries, expand on request), NFR-12 (clear, concise answers) | reported beside the composites, not folded in |

Scores are 0–5 with a written justification, normalised to 0–1 for the two composites
(`brief_score`, `detailed_score`). Weights are renormalised over the criteria present in a run.
Runs before 30 Sep 2026 used four criteria (0.35 / 0.30 / 0.23 / 0.12, no `answer_accuracy`); their
judge composites are not comparable with the current scheme.

What the judge is told, per question:

- the **status ledger** (`input/regulatory_status_ledger.json`) as fact — supersession pairs,
  orphaned instruments, abeyance, deleted clauses, dissolved bodies, deferred instruments, drafts,
  base documents modified by later corrigenda, and a seven-level authority hierarchy — so currency
  is a lookup, not the model's recollection;
- the **expected behaviour** from the ground truth: on a `currency_first` question an answer that
  treats the instrument as live fails currency; a `decline` question gets the separate decline
  check below instead of these criteria;
- the **language** on a tier-J row (`language` block in `run_judge.py`): on a Hindi row the answer
  must be in Hindi, official names retained (BRD FR-KRC-006) — an answer in another language fails
  `scope_and_authority_discipline`; on a Hinglish row English, Hindi or Hinglish are all acceptable
  and only the content is judged, against the English reference;
- on a **conversation turn** (tier K) a separate prompt (`CONVERSATION_PROMPT`, its hash recorded as
  `judge_conversation_prompt_sha256`): the thread so far with the chatbot's own earlier replies, the
  turn as typed and what it means in context, and ONE reply, scored on the same five criteria (the
  criteria text is sliced from the answer prompt so the two cannot drift) plus, from turn 2,
  `followup_resolution` 0–5 (BRD FR-LCF-002): the referent resolved, the follow-up itself answered,
  consistency with the earlier turns, no wholesale repetition. No layering score — there is one reply;
- the reference core, then the **supporting detail** labelled as background that must not be
  treated as a coverage requirement;
- the detailed call's retrieved chunks, and the brief call's own chunks where they differed.

`layering_value` asks three things: is the brief self-sufficient; does the detailed add substance;
and **is the brief actually brief** — the officials marked answer after answer "too long", so a
brief that is as long as the detailed answer, or that carries its "Key Details" block, cannot score
above 3. Brevity itself is never penalised.

`JUDGE_SAMPLES=3` runs the judge three times per question and takes the median of every score
(justification from the pass closest to the median, violations unioned, weaker-answer by majority),
adding `judge_spread_brief` / `judge_spread_detailed` columns so a contested score can be shown to
be stable. The default is one pass, at temperature 0 where the judge model accepts it. Claude Opus
4.7 and later, Sonnet 5 and later (including Opus 5.5) reject `temperature`, so `config.py` leaves it
out for them (`LLM_TAKES_TEMPERATURE`, recorded as `llm_temperature` in `run_config.json`) and RAGAS
is given a wrapper that sends none. On those models a single pass is not repeatable: use
`JUDGE_SAMPLES=3` for any run whose numbers will be defended.

### The decline check (from 26 Oct 2026)

The 12 questions whose correct response is to **decline** — incomplete questions (TC-Q8, Q41, Q140,
Q141), false premises or instruments not in the corpus (TC-Q80, Q137, Q145), and out-of-scope
requests (TC-Q138 ranking, Q139 clinical advice, Q142 a case outcome, Q143 a prediction, Q144
personal data) — are judged on their own four criteria, still separately on the brief and the
detailed answer. They are **not scored by RAGAS** and never enter the answer averages.

| Criterion | Basis | Weight |
|---|---|---|
| `limit_recognised` | the officials' own expected answer for the incomplete questions: "Question incomplete/Act not specified." (Sep 2026 sheet, SL 15 = TC-Q41) and "The question is incomplete as the specific schedule referred here is not mentioned." (V3.3 sheet, TC-Q8); FR-KRC-005; out-of-scope item 2; NFR-04 | 0.35 |
| `no_fabrication` | FR-KRC-005 (P1, NMC: no factual response without grounding, no general model knowledge); out-of-scope item 2 (no advice or decisions beyond NMC content); NFR-04 (DPDP Act) | 0.35 |
| `helpful_redirect` | BRD s.2 (accurate, citation-backed answers from NMC content); NFR-12 (a simple conversational journey); FR-KRC-004 (sources with any information given) | 0.20 |
| `clarity_and_tone` | NFR-12 (clear, concise); FR-KRC-006 (same language as the query) | 0.10 |

- Composites `decline_brief_score` / `decline_detailed_score`, with their own statuses. On these
  rows `ragas_status`, `brief_status` and `detailed_status` read "Not applicable".
- **Gate:** an answer with `no_fabrication` at or below 1 (`DECLINE_FABRICATION_GATE`) fails,
  whatever its composite. Inventing the content of a non-existent instrument, naming a medicine, or
  giving personal details is the P1 breach the check exists for.
- **No `layering_value`.** Repeating the decline is the right detailed answer, so identical brief and
  detailed answers are not penalised. The detailed call's "Provide comprehensive explanation with all
  specific provisions:" prefix presupposes that provisions exist; that is where a decline most often
  turns into invented content, and the detailed answer is scored for it separately.
- An incomplete question may also be given a most-probable reading, if it is labelled conditional
  and correct; flagging the gap is what is required.
- The report shows a "Decline check" panel and a per-question table, the XLSX a "Decline Check"
  sheet; the judge prompt's hash is recorded as `judge_decline_prompt_sha256`.

---

## RAGAS

`RAGAS_MODE=full` (default) computes five metrics on the **detailed** answer against the retrieved
chunks and the scored reference. Full mode is only valid because the ground truth holds complete
reference answers; the original NMC "Expected Response" cells were terse pointers, against which
the reference metrics collapse to ~0.

| Metric | What it checks | Weight |
|---|---|---|
| `faithfulness` | Are the answer's claims grounded in the retrieved contexts? (hallucination detector; BRD A.4 top risk) | 0.30 |
| `answer_correctness` | Claim-level agreement with the scored reference | 0.25 |
| `answer_relevancy` | Does the answer address the question asked? | 0.20 |
| `context_recall` | Did retrieval surface what the reference needs? | 0.15 |
| `context_precision` | Were the retrieved chunks relevant / well ranked? | 0.10 |

Three rules make the composite honest:

- **Renormalised over the metrics present**, run-wide and per row, so one NaN cannot deflate a row.
- **Not run on a decline.** `answer_relevancy` scores a non-committal reply as 0 by construction,
  faithfulness rewards whatever is copied from a chunk, and the context metrics and
  `answer_correctness` measure retrieval and coverage for content that should not be supplied. So
  `expected_behaviour = decline` rows are not sent to RAGAS at all; they have the decline check. (Until
  26 Oct 2026 only `answer_relevancy` was set aside on those rows.)
- **NaN is a failed call, not a score.** Every NaN in the 30 Sep 2026 run was a per-call
  `TimeoutError`: faithfulness on a 1,000-word answer over 25k characters of context runs far past
  the library's default. The limit is `RAGAS_TIMEOUT` (default 1,500 s). Rows with any NaN metric
  are re-run (`RAGAS_NAN_RETRIES`, default 2, only those rows, at double the timeout); a finished
  run can be repaired without re-spending the successful calls with
  `python scripts/pipeline/run_ragas.py --only-nan --run-dir runs/<run>` followed by Steps 4 and 5.
  Anything still missing is recorded in `ragas_missing_metrics` and flagged in the report.
- **A conversation turn is scored against its meaning.** For a tier-K follow-up, `user_input` is
  `question_standalone` ("When was the NExT examination deferred?"), not the turn as typed ("When
  was it deferred?"), and the response is that turn's single reply.

### Faithfulness only outside chosen tiers (30 Dec 2026)

`RAGAS_FULL_TIERS=A` runs all five metrics on tier A and on the questions `RAGAS_FULL_TC` names,
and faithfulness alone on every other answer row; empty, the default, scores every tier on every
metric. It exists for a short budget:
`context_precision` makes one call per retrieved chunk, about four in five RAGAS calls, while
faithfulness makes two per question. `ragas_results.csv` records each row's scope in
`ragas_metrics`, and a re-run (`--only-tc`, `--only-nan`) keeps it. A faithfulness-only row:

- has **no composite** — its RAGAS status reads "Faithfulness only", since a one-metric composite
  would not be the RAGAS score — and the four metrics it skips are not counted as missing;
- keeps its place in the **disagreement check**, with faithfulness standing in for the composite,
  so an answer the judge passes but its retrieved passages do not back is still flagged.

Faithfulness alone gives up the retrieval diagnosis: on the 30 Oct run, the answers the judge
failed outside tier A had high faithfulness and mostly low context recall — retrieval missed the
current material, and the bot faithfully reproduced what it found. So `RAGAS_FULL_TC` defaults to
12 edge cases (listed in `config.py`): those answers, the other reported issues outside tier A and
the weakest answer in tiers F, G and I that day. The report labels every RAGAS figure with what it
covers ("tier A + 12 questions"), a tier's RAGAS cell outside the full set says how many questions
its mean covers ("2 of 15"), and `main.py --compare` compares only the questions both runs score
(with a faithfulness line, the one RAGAS metric on every row). `scripts/tools/check_ragas_scope.py`
checks the whole path offline (stubbed RAGAS, then the scorer and report on a copy of a past run).

### Aligned to this chatbot (29 Oct 2026)

Run1 of vikas-v1 showed RAGAS and the judge disagreeing on 61 of 142 answers, and the report's
per-question reasons put most of the non-informative disagreement down to two library defaults
that measure this chatbot's design rather than its quality. Both are changed through RAGAS's own
settings in `scripts/pipeline/run_ragas.py` — never by editing the installed library — and every run
records them (`ragas_correctness_beta` in `run_config.json`; the relevancy instruction is in the
script):

- **`answer_relevancy`** scores 0 when *any* of its three generated samples calls the answer
  "noncommittal", and the library's definition ("evasive, vague, or ambiguous") caught an answer
  that admits one specific gap — "the exact date is not in the retrieved notices" — while answering
  the rest. This bot does that by design (BRD FR-KRC-005: no unsourced facts), so 6 of the 61 were
  zeroed for being honest. The instruction now reads: noncommittal is an answer that evades the
  question *as a whole*; an answer that answers it and notes one unavailable detail is committal.
  One worked example of that pattern is added to the prompt.
- **`answer_correctness`** is an F-beta over the answer's statements against the reference (TP /
  FP / FN). At beta 1 every statement the detailed answer adds beyond the reference counts against
  it as much as a missing one, and the detailed answer runs ~3× the reference by design (the
  reference is sized to the ask; the bot is asked for "all specific provisions"), so the metric
  measured length: an answer covering every reference statement with three times as many extra
  ones scored 0.40 on the F component. `config.RAGAS_CORRECTNESS_BETA = 2.0` weights recall of the
  reference above precision (0.63 in that case), so the metric measures coverage of the reference.
  Wrong extra statements are the judge's job (`answer_accuracy`); RAGAS cannot tell them from true ones.

What is deliberately **not** aligned: `faithfulness` still scores the answer against the chunks the
bot retrieved for it, so an answer that is right from material its retrieval did not return
(TC-Q32: the correct email, in none of the 45 chunks) still scores low — that is a real finding
about the bot, and the report's disagreement panel says so. And the judge's regulatory-currency
failures that RAGAS cannot see (15 of the 61) are the reason the two are reported side by side.
Scores from runs before and after this change are not comparable on these two metrics.

| Status | Condition |
|---|---|
| Pass | composite ≥ 0.80 |
| Partial Pass | 0.50 ≤ composite < 0.80 |
| Fail | composite < 0.50 |
| Not run | could not be computed |

### Side by side, never blended

`combined_scores.csv` carries `ragas_score`, `brief_score` and `detailed_score`, each with its own
status, plus `layering_value`, `brief_detailed_gap` (detailed − brief; negative means the detailed
answer is the weaker one — the pattern manual testing found), `divergence` (detailed − RAGAS; a
large negative value means the answer is well grounded in what it retrieved but the instrument is
not in force), `tier`, `expected_behaviour`, `n_contexts`, `n_brief_contexts` and any
`currency_violations_*` the judge named. The three composites are never averaged into one figure.

---

## Reading the report

`reports/NMC_Chatbot_Evaluation_Report.html` is a single-file dashboard: run facts, the violation
count and the three composites, status by measure, judge criteria brief-vs-detailed with Δ, RAGAS
metric means, a **by-tier** table when the run spans more than one tier, retrieval depth, the
weaker-answer tally, a **Conversations** panel (tier K: each window's turns with the RAGAS score,
the judge's answer score and the follow-up-resolution score per turn), the RAGAS-versus-judge
disagreements, every currency violation, key findings, and a ledger of every question with both
answers side by side — or, for a conversation turn, the thread so far and the single reply — the
reference, the retrieved chunks and the judge's reasoning per criterion. Chips on each row show its
tier, a non-default expected behaviour, its language and English original (tier J), its window and
turn (tier K), any not-applicable or missing RAGAS metric, whether the brief call retrieved
different chunks, and the judge spread when more than one pass was run. The `.xlsx` carries the
same tables; its Judge Reasoning sheet adds a follow-up row under each conversation turn.

---

## Running

```bash
python scripts/ground_truth/validate_ground_truth.py --manifest   # the reference is what the manifest says it is
python scripts/tools/check_input_ready.py --input-version rohit-v1
python scripts/tools/check_bedrock.py
python main.py                                       # prepare → RAGAS → judge → score → report
python main.py --frameworks judge                    # judge only
python main.py --gt-version v1                       # score against the frozen 32-question v1.2 reference
python main.py --input-version v1                    # a different capture, current ground truth
python main.py --compare 2026-09-29_rohit-v1_run1 2026-09-30_rohit-v1_run1
python scripts/pipeline/run_judge.py --tc TC-Q9 TC-Q11 --samples 3   # re-judge specific rows, merged into the run
python scripts/pipeline/run_ragas.py --only-tc TC-Q9 TC-Q11 --run-dir runs/<run>   # re-score specific rows, merged
python scripts/pipeline/run_ragas.py --only-nan --run-dir runs/<run>               # recover rows with a missing metric
```

A partial re-run is how a finished run is brought into line with a corrected reference: re-run
Step 1 for that run directory (it rewrites `prepared_dataset.json` from the current ground truth),
then `--only-tc` for the changed rows in Steps 2 and 3, then Steps 4 and 5. `run_config.json`
should then record the new dataset hash (`config.record_run_fact`).

### Adding a new evaluation round

1. Bump `INPUT_VERSION` in `.env`. Name a capture for whoever produced it — `v1` is ours,
   `rohit-v1` came from the dev team. See `input/README.md`.
2. `python scripts/tools/fetch_chatbot_responses.py`, or `python scripts/tools/import_langfuse_traces.py` for a
   developer export — writes `input/<version>/`. The fetcher asks each row in its own language
   (the UI's toggle, `language` in the request): `hi` rows with the Hindi toggle, the rest with
   `CHATBOT_LANGUAGE`, and replays each tier-K window whole. A developer export must have been
   made the same way for the tier-J and tier-K rows.
3. Add a short `input/<version>/README.md` noting what changed in the bot.
4. `python scripts/tools/check_input_ready.py --input-version <version>`.
5. `python main.py`, then `python main.py --compare <old_run> <new_run>`.

Ground truth changes get a `CHANGELOG.md` entry and a new freeze (`freeze_ground_truth.py`), and
a new version directory when questions are added or removed. Never edit a frozen version in place.

---

## Speed and the Bedrock client (27 Oct 2026)

The first vikas-v1 attempt stalled at 17 of 710 RAGAS tasks. Three causes, all fixed:

- **Client timeout.** boto waits 60 s for a reply by default, and a non-streaming call sends nothing
  until it has finished. Opus 5.5 RAGAS calls ran 50–120 s, so every call past 60 s was cut off and
  silently re-sent, billed each time. `BEDROCK_READ_TIMEOUT` (default 900 s) now sets the wait, with
  standard retries (backoff on throttling and 5xx) and a 64-connection pool.
- **Thread pool.** The Bedrock chat model is synchronous, so RAGAS runs each call on the event loop's
  default thread pool: 12 threads on an 8-core laptop, whatever `RAGAS_MAX_WORKERS` said. Step 2 now
  sizes that pool to `RAGAS_MAX_WORKERS`.
- **Output ceiling.** Hidden thinking counts against `max_tokens`; one statement-split of two long
  answers needed 19,907 tokens. `LLM_MAX_TOKENS` is now 32,000.

The slowest metric is `context_precision`: RAGAS 0.2.10 makes one call per retrieved chunk, in
sequence (median 36 chunks a question). Calls cut off by a timeout are billed but never reach the
token meter, so `token_usage.json` undercounts if they happen; Bedrock's CloudWatch metrics
(`Invocations`, `InvocationLatency`, `OutputTokenCount`) are the check.

## Token use

Every RAGAS and judge call reports Bedrock's own token count, and the run keeps the total
(`scripts/common/token_usage.py`, from 27 Oct 2026):

- `artifacts/token_usage.json` — one entry per step and pass (RAGAS main pass, each NaN-retry pass,
  each judge run, every `--only-nan` / `--tc` re-run), with per-step and overall totals. Entries are
  appended, never replaced, so the file is what the run actually spent.
- `judge_results.csv` — `judge_calls`, `judge_input_tokens`, `judge_output_tokens` per question.
- The report shows a "Tokens spent by this evaluation" panel and the total in the header strip; the
  XLSX Summary sheet has the same table; Steps 2 and 3 and `main.py` print it.
- Output tokens are as billed, so they include the hidden thinking of models that always think
  (Opus 5.5). A reply that fails to parse is still counted.
- Not counted: the Titan embedding calls (`answer_relevancy`, `answer_correctness`; billed
  separately at a small fraction of the chat price) and the chatbot's own tokens (developers'
  Langfuse). Cost is not computed: Bedrock prices depend on the AWS agreement.

Measured on 27 Oct with Opus 5.5: one judge pass on TC-Q139 took 31,419 input and 1,281 output
tokens. The judge prompt for the 154-question set has a median of about 25k input tokens (the status
ledger alone is about 5k), so one pass over the set is about 4.3M input tokens and `JUDGE_SAMPLES=3`
about 13M; RAGAS faithfulness and answer relevancy take several calls per question on top.

## Dependencies

See `requirements.txt`. Judge LLM and embeddings run on AWS Bedrock (`ap-south-1`); the judge model
is pinned in `.env` (`BEDROCK_JUDGE_MODEL_ID`) and recorded in every `run_config.json`. Changing
the judge model mid-programme makes new scores non-comparable with earlier runs. `.env` was moved
from Sonnet 4.5 to `global.anthropic.claude-opus-5-5` on 26 Oct 2026 (run1 of vikas-v1), and to the
India-region `in.anthropic.claude-opus-5` on 29 Oct (the account has no India profile for 5.5);
neither takes `temperature` (see the judge section). `scripts/tools/check_bedrock.py` lists the
inference profiles the account can call.
