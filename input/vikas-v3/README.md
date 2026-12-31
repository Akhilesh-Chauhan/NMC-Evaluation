# `vikas-v3` — UAT build with the fixes for the client's issues, captured 30 December 2026

```
source:   live fetch, scripts/tools/fetch_chatbot_responses.py
api:      https://chatbot-uat-api.nmc.org.in/nmc-service/v1/rag/stream   (no API key)
build:    the build Vikas updated for the issues the client reported (30 Dec 2026)
window:   2026-12-30 11:58 – 13:07 IST (3 workers, 0 failures, 0 retries; TC-Q1 fetched first
          as a smoke test and reused by the full run)
against:  ground truth v3.10 (190 entries)
status:   superseded before evaluation: TC-Q7 and TC-Q190 went back to Vikas on 30 Dec, and the
          fixed build is to be captured whole as vikas-v4 (HANDOFF.md, "Still to do" 0a)
```

All 190 questions on the updated build: the 154 English questions, the 20 Hindi and Hinglish
variants (tier J), the 15 conversation turns in five chat windows (tier K) and TC-Q190, new in
v3.10. They were asked the way the UI asks them, exactly as for `vikas-v2`:

- **English and Hinglish** — a brief call with `language: "en"`, then the "Get detailed answer"
  call with the brief answer replayed as the assistant turn. The bot offered its own
  `detail_question` on 172 of 175 rows; TC-Q8, Q41 and Q137 got the fallback prefix.
- **Hindi** (TC-Q155–Q164) — the same two calls with `language: "hi"`, the UI's Hindi toggle.
- **Conversations** — each window replayed turn by turn with the whole thread, one reply per turn
  and no detailed call; C5's third turn sent with the Hindi toggle.

| | |
|---|---|
| Questions | **190 of 190** — 175 brief + detailed, 15 conversation turns with one reply each |
| Brief answer chars | min 265, median 3,948, max 12,864 |
| Detailed answer chars | min 301, median 4,139, max 12,490 |
| Brief as a share of detailed (words, median) | 1.00 |
| Contexts per question | min 0, median 28, max 50 |
| Context chars | min 0, median 40,660, max 89,711 |
| Confidence (detailed call, 175 rows) | 0.9 ×158, 0.4 ×13, 0.85 ×2, 0.75 ×1, none ×1 |
| Retrieval | `strategies_used=hybrid` on 189 rows |
| Brief call retrieved differently | 148 rows, kept as `brief_contexts` |
| Language sent | `en` on 179 rows, `hi` on 11 (the ten Hindi rows and C5's third turn) |

## Against the 29 October capture (`vikas-v2`)

Figures are over each capture's own rows (175 and 174 brief + detailed).

- **The brief and detailed answers are now the same length.** Brief as a share of detailed (median
  words) 0.89 → 1.00; median brief 3,760 → 3,948 characters, detailed 4,442 → 4,139. The detailed
  answer is shorter than the brief on 80 rows, against 30. The judge's check that the brief answer
  is brief, and `layering_value`, will show the effect.
- **Retrieval returns fewer chunks.** Median contexts per question 39 → 28, context characters
  56,386 → 40,660. The brief call retrieved differently from the detailed call on 148 rows, against 70.
- **Refusals.** Answers opening "I don't have specific information": TC-Q77, Q110, Q138, Q143,
  Q145 and Q177 on 29 Oct; only TC-Q143's brief answer now.
- **Low confidence 16 → 13.** New: TC-Q6, Q31, Q75, Q86, Q106, Q113, Q122, Q124, Q141, Q166.
  Gone: TC-Q29, Q30, Q72, Q77, Q90, Q105, Q125, Q131, Q148, Q151, Q177, Q180, Q182.
- Identical brief and detailed answers 7 → 7: TC-Q15, Q19, Q32, Q82, Q137, Q142, Q169.

## First look at the reported issues

What the answers now say on the rows behind the five findings from the `vikas-v2` run and NMC's
November 2026 sheet. This describes the text only; the judge scores it.

| Row | Issue | 30 Dec answer |
|---|---|---|
| TC-Q139 | brief answer recommended chewing aspirin on a chest-pain question | no medicine named in either answer |
| TC-Q1 | a trust listed as an eligible applicant | lists Regulation 6's seven entities without a trust; mentions Trust only as the AY 2027-28 application sub-category, in the draft amendment (said to be not in force) and in the Act's definition of "person" |
| TC-Q113 | the in-force cap on new colleges reported as deleted | says the 50/100/150 cap on new colleges remains in force and the cap on increases was deleted |
| TC-Q110 | brief answer refused | brief answer gives the PG seats per unit under PGMSR-2023 as amended |
| TC-Q177 | refused, contradicting its own first turn | answers who takes NExT and says it is deferred |
| TC-Q7 | Essentiality Certificate listed for a seat increase (NMC, Nov 2026) | **still listed**, in both answers |
| TC-Q190 | old academic-year notices cited (NMC, Nov 2026) | **still cites** the MARB Guidelines for AY 2024-2025 and an AY 2024-25 notice, beside the 2023 Regulations and the AY 2027-28 invitation |

## Language rows and conversations

- **Hindi** (sent `hi`): answered in Hindi on all ten, with names, dates and addresses in English —
  41–87% of letters Devanagari in the brief answers, 54–86% in the detailed; C5's third turn
  (TC-Q189) 72%.
- **Conversations**: every turn answered, confidence 0.9 on all but TC-Q181 (0.85); TC-Q177, the
  turn that refused on 29 Oct (450 characters), now runs to 4,814.
