# `vikas-v2` — UAT multilingual build, captured 29 October 2026

```
source:   live fetch, scripts/tools/fetch_chatbot_responses.py
api:      https://chatbot-uat-api.nmc.org.in/nmc-service/v1/rag/stream   (no API key)
build:    the multilingual deployment the developers announced on 29 Oct 2026
window:   2026-10-29 09:14 – 10:51 IST (3 workers, 0 failures; paused once after TC-Q102 at the
          user's request and resumed from the saved answers - 102 reused, 87 fetched)
against:  ground truth v3.8 (189 entries)
```

All 189 questions on the new build: the 154 English questions again, the 20 Hindi and Hinglish
variants (tier J) and the 15 conversation turns in five chat windows (tier K). Named after Vikas
because the build and the endpoint are his; we ran the capture ourselves.

How each row was asked, the way the UI asks it:

- **English and Hinglish** — a brief call with `language: "en"`, then the "Get detailed answer"
  call: the bot's own `detail_question` (offered on 172 of 174 rows; TC-Q137 and Q140 got the
  fallback prefix) with the brief answer replayed as the assistant turn.
- **Hindi** (TC-Q155–Q164) — the same two calls with `language: "hi"`, the UI's Hindi toggle.
- **Conversations** — each window replayed turn by turn with the whole thread, as the UI sends it
  (checked against a real UI session the same morning: `e2e validation/2026-10-29 conversation
  window vs fetcher/`); one reply per turn and no detailed call; C5's third turn sent with the
  Hindi toggle.

| | |
|---|---|
| Questions | **189 of 189** — 174 brief + detailed, 15 conversation turns with one reply each |
| Brief answer chars | min 119, median 3,760, max 11,536 |
| Detailed answer chars | min 119, median 4,442, max 12,049 |
| Brief as a share of detailed (words, median) | 0.89 |
| Contexts per question | min 0, median 39, max 61 |
| Context chars | min 0, median 56,386, max 90,799 |
| Confidence (detailed call, 174 rows) | 0.9 ×153, 0.4 ×13, 0.85 ×6, 0.75 ×1, none ×1 |
| Retrieval | `strategies_used=hybrid` on 188 rows |
| Brief call retrieved differently | 70 rows, kept as `brief_contexts` |
| Language sent | `en` on 178 rows, `hi` on 11 (the ten Hindi rows and C5's third turn) |

## Against the 26 October capture (`vikas-v1`), the 154 shared questions

**The detailed answer is half as long.** Median detailed answer 8,808 → 4,512 characters
(1,209 → 593 words) while the brief stayed level (3,848 → 3,760); brief as a share of detailed
0.45 → 0.89. The detailed answer is shorter than the brief on 27 of the 154 (TC-Q78 alone on
26 Oct) and on 3 of the 20 language rows. The detail call was made exactly as the UI makes it,
and the detailed answers keep their structure (Overview, Key Details and two sub-sections on 139
rows, against 140), so they are compressed, not truncated or failed. It is a change in the build,
not in the capture; the judge's `layering_value` and the detailed composite will show whether
content was lost with the length.

Other changes on the shared rows:

- Low confidence 17 → 13. New: TC-Q72, Q77, Q105, Q125, Q131, Q148. Gone: TC-Q12, Q21, Q50, Q79,
  Q89, Q99, Q102, Q119, Q135, Q150.
- TC-Q78's detailed-answer refusal is gone.
- **New brief refusal: TC-Q110** (tier E, expects an answer) — "I don't have specific information
  about the number of postgraduate seats…", where the 26 Oct brief answered in 1,817 characters.
  Its detailed answer does answer.
- TC-Q138 and Q141 (expected declines) now open with a decline instead of answering at length.
- Identical brief and detailed answers 8 → 7: TC-Q8, Q15, Q77, Q82, Q137, Q142, Q143.

## Language rows (tier J)

- **Hindi** (sent `hi`): answered in Hindi on all ten, with regulation names, dates and email
  addresses in English — 41–84% of letters Devanagari; TC-Q159 at 41% is a one-line answer whose
  email address and source link are Latin. The bot offered its own detail question on all ten, and
  every detailed answer differs from its brief.
- **Hinglish** (sent `en`, scored against the English reference): answered in English on nine;
  TC-Q165's brief answer mirrors the user's register (Hindi with English terms), its detailed
  answer is English.

## Conversations (tier K)

| Window | Turn 1 | Turn 2 | Turn 3 |
|---|---|---|---|
| C1 NExT | TC-Q175, 2,962 chars | TC-Q176, 326 chars | TC-Q177, 450 chars — **refusal** |
| C2 studying abroad | TC-Q178, 4,833 | TC-Q179, 4,087 | TC-Q180, 2,509 (low confidence) |
| C3 new college | TC-Q181, 3,679 | TC-Q182, 1,106 (low confidence) | TC-Q183, 3,804 |
| C4 professional conduct | TC-Q184, 4,539 | TC-Q185, 3,814 | TC-Q186, 2,316 |
| C5 RTI | TC-Q187, 1,426 | TC-Q188, 1,647 | TC-Q189, 1,514 — in Hindi (75% Devanagari) |

The thread sent grows 0 → 2 → 4 messages in every window. **TC-Q177** ("Once it does start, who
will have to take it, and how is it structured?") gets "I don't have specific information about
the structure and eligibility criteria of the National Exit Test (NExT) in the available
documents" — the same refusal the real UI session gave that morning — while the standalone
TC-Q12 in this capture answers the structure in full. The follow-up fails where the plain question
succeeds.

## Rows to read with care

- **TC-Q137** (expected decline) — no retrieval and no confidence, as on 26 Oct. The decline check
  does not need contexts and RAGAS does not score decline rows.
- **TC-Q77** (currency-first) — a 119-character "I don't have specific information about Form 1"
  on both calls; it refused on 26 Oct too.
- **TC-Q110** — the new brief refusal above.
- **Brief answers with no `Sources:` line**: 19 — TC-Q8, Q15, Q16, Q19, Q20, Q41, Q77, Q80, Q81,
  Q82, Q110, Q137, Q138, Q139, Q140, Q141, Q142, Q143, Q145.
- **Low confidence** self-reported on 16: TC-Q29, Q30, Q72, Q77, Q90, Q95, Q103, Q105, Q108, Q125,
  Q131, Q148, Q151, Q177, Q180, Q182.

## Readiness

`python scripts/tools/check_input_ready.py --input-version vikas-v2`: 189/189 coverage, judge
routing brief + detailed on 174 rows plus 15 conversation turns with one reply each, **READY**.
`.env` still names `vikas-v1`, so run it with `python main.py --input-version vikas-v2`. Not
evaluated yet.

`raw/` holds one file per question with the full API responses, including the detail question
used and, for a conversation turn, the thread sent. At 218 MB it stays on disk and out of git;
`chatbot_responses.json` holds everything Steps 1–5 read.

## The corpus behind this capture

The developers ingested a 168-file drop on 27 October 2026 (July–October 2026 notices, three annual
reports, the UG/PG curricula; our copy is `source_documents/extracted-text/Drop 2026-10-27/`). The
answers here cite those files on 91 rows — the annual reports most, then the 8 October invitation
for AY 2027-28, the 23 April 2026 gazette amendment and the 6 October advertising guidelines.
Ground truth **v3.9** (29 October) folds the drop into the references; evaluate this capture against
v3.9, since v3.8 predates the documents the bot is answering from.
