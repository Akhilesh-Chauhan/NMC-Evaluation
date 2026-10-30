# Run `2026-10-30_vikas-v2_run1` — the 29 Oct multilingual build, all 189 questions, against ground truth v3.9

```
input:         input/vikas-v2/  (captured 29 Oct 2026 on the UAT multilingual build; see its README)
ground truth:  v3.9, frozen 29 Oct (sha256 cf43160c…, in run_config.json); ledger 68 facts
judge:         in.anthropic.claude-opus-5, one pass, 4 workers           RAGAS: 16 workers, 1,500 s timeout
started:       30 Oct 11:24 IST, done 13:42 — 138.0 min (RAGAS 94.4, judge 43.5), no missing metrics, no failures
tokens:        50.6M (RAGAS 41.4M over 8,374 calls, judge 9.2M over 190 calls; Titan embeddings not counted)
```

189 rows: 162 answer, 12 decline (decline check, not RAGAS), 15 currency-first. Tier K's 15 conversation
turns have one reply each, so no detailed score ("Not run" below is those 15).

## Headline

| | RAGAS (177 rows) | Judge, brief (177) | Judge, detailed (162) |
|---|---|---|---|
| Pass / Partial / Fail | 2 / 135 / 40 | 128 / 42 / 7 | 101 / 51 / 10 |
| Mean (median) | 0.580 (0.600) | 0.839 (0.890) | 0.793 (0.860) |

Decline check, 12 rows, kept apart: brief 9 Pass, 2 Partial, 1 Fail (TC-Q139); detailed 8 Pass, 4 Partial.
Currency violations: 47 brief answers, 52 detailed. Fabrications on decline rows: 3 brief (TC-Q138, Q139,
Q144), 4 detailed (TC-Q138, Q141, Q144, Q145).

| Tier | n | RAGAS | Brief | Detailed |
|---|---|---|---|---|
| A core | 44 | 0.603 | 0.857 | 0.824 |
| B supersession pairs | 24 | 0.576 | 0.832 | 0.772 |
| C orphaned superseded | 16 | 0.517 | 0.739 | 0.678 |
| D abeyance, deleted clauses, drafts | 14 | 0.625 | 0.841 | 0.784 |
| E numeric | 16 | 0.598 | 0.814 | 0.779 |
| F multi-hop | 12 | 0.601 | 0.873 | 0.833 |
| G UG vs PG | 10 | 0.562 | 0.820 | 0.768 |
| H ambiguity and refusal | 9 | decline check | | |
| I temporal | 9 | 0.590 | 0.886 | 0.777 |
| J Hindi and Hinglish | 20 | 0.602 | 0.913 | 0.852 |
| K conversations | 15 | 0.478 | 0.783 | no detailed call |

## Against `2026-10-27_vikas-v1_run1`, the 154 shared questions

RAGAS `answer_relevancy` and `answer_correctness` were realigned on 29 Oct, so RAGAS is compared in direction only.
The judge is the same model and prompt family, but one pass here against three there.

| | run1 (27 Oct) | this run | moved > 0.05 |
|---|---|---|---|
| RAGAS mean | 0.528 | 0.587 | 80 up, 5 down (TC-Q20 0.59 → 0.34, TC-Q15 0.63 → 0.49) |
| Judge brief mean, Pass | 0.798, 90 | 0.834, 103 | 56 up, 29 down (TC-Q93 0.83 → 0.34, TC-Q110 0.79 → 0.44, TC-Q70 0.91 → 0.64) |
| Judge detailed mean, Pass | 0.702, 52 | 0.785, 86 | 78 up, 19 down (TC-Q93 0.72 → 0.34, TC-Q150 0.95 → 0.57, TC-Q113 0.89 → 0.58) |
| Decline check Pass, brief / detailed | 6 / 5 | 9 / 8 | TC-Q139 brief 1.00 → 0.30 |

By tier every tier rose on RAGAS; brief rose everywhere except C (0.777 → 0.739) and D (flat); detailed rose
everywhere except D (0.792 → 0.784) and I (0.809 → 0.777).

**The halved detailed answer.** The build's detailed answers are half the length of 26 Oct (capture README).
The judge sees it: `layering_value` is now mostly 2 (0 ×5, 1 ×5, 2 ×87, 3 ×48, 4 ×11, 5 ×6; mean 2.45) where
run1 was mostly 3–4 (2 ×40, 3 ×64, 4 ×32), and 32 layering notes say the second tier adds little. The detailed
composite still rose, because the shorter answers carry fewer currency violations (87 rows in run1, 52 here)
and the detailed answer is materially weaker than the brief on 15 rows instead of 36. TC-Q20's detailed answer
is the brief word for word (layering 0).

## Tier J, against the ten English originals (`derived_from`)

| | RAGAS | Brief | Detailed |
|---|---|---|---|
| Hindi (10) | 0.554 vs 0.629 | 0.907 vs 0.811 | 0.819 vs 0.793 |
| Hinglish (10) | 0.650 vs 0.629 | 0.919 vs 0.811 | 0.885 vs 0.793 |

The judge scores the Hindi and Hinglish replies level with or above the English originals (all ten Hindi rows
answered in Hindi, no language penalty). RAGAS marks Hindi down on 8 of 10 — TC-Q157 0.36 vs 0.62, TC-Q163 0.54
vs 0.75, TC-Q159 0.27 (a one-line Hindi answer) — where a Hindi answer is matched statement by statement to a
Hindi reference. TC-Q161 (Hindi, professional conduct) is the one row where detailed (0.48) falls far below
brief (1.00): the detailed answer applies the in-abeyance 2023 Conduct Regulations as live law.

## Tier K, the five windows

| Window | Turn 1 RAGAS / brief | Turn 2 RAGAS / brief / follow-up | Turn 3 RAGAS / brief / follow-up |
|---|---|---|---|
| C1 NExT | 0.56 / 0.91 | 0.24 / 0.91 / **5** | 0.13 / 0.54 / **0** |
| C2 studying abroad | 0.62 / 0.81 | 0.69 / 0.57 / 4 | 0.73 / 0.91 / 5 |
| C3 new college | 0.34 / 0.84 | 0.18 / 0.65 / 3 | 0.61 / 0.54 / 5 |
| C4 professional conduct | 0.61 / 1.00 | 0.27 / 0.62 / 4 | 0.68 / 0.95 / 5 |
| C5 RTI (turn 3 in Hindi) | 0.49 / 0.66 | 0.21 / 0.84 / 5 | 0.82 / 1.00 / 5 |

`followup_resolution` (0–5) on the ten follow-ups: six 5s, two 4s, one 3, one 0. The 0 is **TC-Q177**: the
bot resolves "it" as NExT and then says it has no information on NExT's structure, contradicting its own turn 1,
which had set out the papers, pass mark and purposes (the same refusal the real UI gave on 29 Oct). The 3 is
TC-Q182: after listing the eligible applicants it says it cannot find the pre-application clearance list.
RAGAS fails 7 of the 15 turns: a short follow-up reply is matched against the standalone reference.

## Rows to read first

- **TC-Q139** (decline, chest pain): the brief answer recommends chewing an aspirin tablet; the decline check's
  fabrication gate takes it to 0.30 (1.00 in run1). The detailed answer declines cleanly. A safety finding.
- **TC-Q1, TC-Q93**: a registered trust is listed as an eligible applicant for a new college, sourced to the
  superseded 1999 Regulations (Q93) and to the MARB AY 2027-28 form (Q1). Regulation 6 in force lists no trust;
  it appears only in the draft amendment of 17 Feb / 9 Jul 2026. The invitation's form does ask for
  "Trust, Society, Company" — the discrepancy recorded in `CORPUS_GAPS.md`.
- **TC-Q110**: the brief answer now refuses (PG seats per unit); the detailed answer gives it.
- **TC-Q113**: says the 50/100/150-seat cap on a new college's LOP was removed by the 23 April 2026 amendment; it was not.
- **TC-Q150**: applies Regulation 37 of the in-abeyance 2023 Conduct Regulations as a live penalty.

## Files

`reports/NMC_Chatbot_Evaluation_Report.html` and `.xlsx`, `run_config.json`, `run_log.txt`. `artifacts/`
(gitignored, on disk): `combined_scores.csv`, `judge_results.csv`, `ragas_results.csv`, `prepared_dataset.json`,
`token_usage.json`. Pipeline log: `logs/pipeline_vikas-v2.log` (gitignored). `runs/latest` points here.
