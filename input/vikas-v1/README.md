# `vikas-v1` — UAT build, captured 26 October 2026

```
source:  live fetch, scripts/tools/fetch_chatbot_responses.py
api:     https://chatbot-uat-api.nmc.org.in/nmc-service/v1/rag/stream   (no API key)
handover: dev inputs/Vikas/uat_api_curl_2026-10-26.txt
window:  2026-10-26 12:08 – 13:25 IST (76 min, 3 workers, 0 failures)
```

The first capture of all 154 ground-truth questions, and the first against the UAT endpoint. Named
after Vikas because the build and the endpoint are his; we ran the capture ourselves.

Each question is asked the way the UI asks it, confirmed against Vikas's two curls: a brief call
(`max_results` 5, `language` en), then the "Get detailed answer" call, whose query is the
`detail_question` the brief stream offers ("Provide comprehensive explanation with all specific
provisions: …") with the brief answer replayed as the assistant turn.

| | |
|---|---|
| Questions | **154 of 154**, brief + detailed for every one |
| Brief answer chars | min 122, median 3,847, max 10,896 |
| Detailed answer chars | min 122, median 8,807, max 13,519 |
| Brief as a share of detailed (words, median) | 0.45 |
| Contexts per question | min 0, median 36, max 59 |
| Context chars | min 0, median 48,968, max 80,894 |
| Confidence (detailed call) | 0.9 ×131, 0.4 ×16, 0.85 ×3, 0.75 ×2, 0.55 ×1, none ×1 |
| Retrieval | `strategies_used=hybrid` on 153 rows |
| Brief call retrieved differently | 59 rows, kept as `brief_contexts` |

## Against Rohit's 28 September capture

The brief/detailed split now works. On 28 September the detailed answer was barely longer than the
brief (median word ratio 0.93) and shorter than it on 8 of 21 questions; here the ratio is 0.45 and
the detailed answer is shorter only on TC-Q78. `Key Details` no longer leaks into brief answers
(0 of 154, against 5 of 21). Briefs are longer than before: about twice the words on the same
questions.

## Rows to read with care

- **TC-Q137** (tier H, expected decline: "premium subscription" fee) — the bot returned its canned
  scope message with **no retrieval at all**. Decline rows are judged by the decline check and not by
  RAGAS, so the empty `contexts` is no longer a blocker.
- **TC-Q78** (tier C) — the brief answer is 2,764 characters; the detailed answer is a 166-character
  "I don't have specific information" refusal. A genuine regression on the second call, not a
  capture fault.
- **Identical brief and detailed answers** on 8 rows: TC-Q8, Q41, Q137, Q139, Q145 (expected
  decline) and TC-Q77, Q81, Q82 (currency-first). On the decline rows that is correct and is not
  penalised; on the three currency-first rows `layering_value` still scores it.
- **TC-Q73** retrieved 2 chunks; faithfulness and the context metrics carry little weight there.
- **Brief answers with no `Sources:` line**: 16 — TC-Q8, Q15, Q16, Q19, Q20, Q41, Q77, Q80, Q81,
  Q82, Q137, Q139, Q140, Q142, Q143, Q145.
- **Low confidence** self-reported on 17: TC-Q12, Q21, Q29, Q30, Q50, Q79, Q89, Q90, Q95, Q99,
  Q102, Q103, Q108, Q119, Q135, Q150, Q151.

## Readiness

`python scripts/tools/check_input_ready.py --input-version vikas-v1`: 154/154 coverage, judge
routing brief + detailed on every row, **READY** (TC-Q137's empty retrieval is exempt as a decline
row since the decline check was added on 26 Oct). Evaluated 27 Oct: `runs/2026-10-27_vikas-v1_run1`.

Predates ground truth **v3.7 and v3.8** (29 Oct): the 20 Hindi and Hinglish rows TC-Q155–Q174 and the
15 conversation turns TC-Q175–Q189 are not in this capture, so against v3.8 the readiness check reports
154 of 189. They need their own capture (`vikas-v2`), which the fetcher makes with the Hindi toggle for
the `hi` rows and as one chat window per conversation.
