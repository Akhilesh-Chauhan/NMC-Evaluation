# Handoff — updated 30 Dec 2026 (ground truth v3.10: TC-Q190 from the NMC testing team's November sheet)

## Where things stand

The reference is frozen at v3.10 (30 Dec; v3.9 plus TC-Q190, see below), the pipeline is aligned to the approved BRD, and the latest run is
`runs/2026-10-30_vikas-v2_run1` (30 Oct, all 189 questions, scored against v3.9 — see below). The 30 Sep run
`runs/2026-09-30_rohit-v1_run1` (developer capture of 28 Sep 2026, 21 questions, brief and detailed,
three judge passes per question, scored against **v3.5**) stands as recorded: four long answers
(TC-Q9, Q11, Q35, Q38) carry a missing faithfulness score because the RAGAS call timed out, and the
report flags them; the recovery was not completed because the next run, on the developers' next
capture, will be scored against v3.6 anyway (`RAGAS_TIMEOUT` is now 1,500 s). The 29 Sep run is
superseded because both the reference and the judge scheme changed.

**26 Oct 2026 — new capture.** The chatbot moved to the UAT endpoint
`chatbot-uat-api.nmc.org.in` (curls from Vikas, in `dev inputs/Vikas/`; no API key). `.env` points
at it and `INPUT_VERSION=vikas-v1`. `input/vikas-v1/` holds all **154** questions, brief + detailed,
captured live on 26 Oct with no failures — see its README. Readiness check: READY.

**26 Oct — decline check added.** The 12 decline questions now have their own four-criterion check
from the BRD and the officials' sheets (FRAMEWORK_REFERENCE, "The decline check"), are not scored
by RAGAS, and are reported apart from the answer averages. **Judge model:** `.env` now names
`global.anthropic.claude-opus-5-5`; it rejects `temperature`, so the pipeline sends none and one
judge pass is not repeatable — set `JUDGE_SAMPLES=3` for the vikas-v1 run. Scores from it are not
comparable with the 30 Sep run (different reference, judge model and decline scoring).

**27 Oct — token tracking.** Every run now records the tokens its RAGAS and judge calls spend
(`artifacts/token_usage.json`, per-question judge columns, a panel in the report). The 30 Sep run
predates it and has no record.

**27 Oct — vikas-v1 evaluated: `runs/2026-10-27_vikas-v1_run1`** (Opus 5.5 judge, 3 judge passes,
16 RAGAS workers, 93.6 min, no throttling, no missing metrics). Answer rows (142): RAGAS mean 0.528
(0 Pass / 89 Partial / 53 Fail); judge brief 0.798 (90 / 42 / 10); judge detailed 0.702
(52 / 68 / 22). Detailed is the weaker answer on 36 rows; currency violations in 51 brief and 87
detailed answers. Decline check (12 rows): 6 Pass on brief, 5 on detailed; TC-Q80 fails both and
TC-Q140 fails detailed (invented provisions). Tokens: 53.1M (RAGAS 32.2M, judge 20.8M).

**29 Oct — multilingual, three changes, no run yet.** The developers deployed the multilingual
features (a "Response language" control beside the input). (1) **Ground truth v3.7**: 20 tier-J
rows, TC-Q155–Q174 — the same ten core questions in Hindi (question and reference translated by the
judge model with a mechanical number check, same citations, English supporting detail kept) and in
Hinglish (romanised-Hindi question, English reference), made by
`scripts/ground_truth/add_language_variants.py`; frozen as v3.7. (2) **RAGAS aligned** to the
chatbot: answer_relevancy no longer zeroes an answer for admitting one gap, and answer_correctness
weights recall of the reference (beta 2) instead of penalising the detailed answer's length —
FRAMEWORK_REFERENCE "Aligned to this chatbot". Not comparable with run1 on those two metrics.
(3) **Capture per language**: the fetcher sends the UI toggle's `language` field from each row (`hi`
for Hindi rows, `en` otherwise) and records it as `api_language`; the judge is told the expected
language (BRD FR-KRC-006) and scores a wrong-language answer down on scope. (4) **Conversations,
ground truth v3.8**: tier K, TC-Q175–Q189 — five chat windows of three turns (NExT, studying
abroad, setting up a college, professional conduct, RTI with a switch to Hindi on the last turn),
where the user asks follow-ups instead of "Get detailed answer". The fetcher replays each window
whole with the thread; the judge scores each reply on the five criteria plus a separate
`followup_resolution` (0–5, BRD FR-LCF-002) from turn 2; RAGAS scores a turn against its standalone
meaning; the report has a Conversations panel. `input/vikas-v1` predates both (154 of 189), so the
35 new rows need a capture before the next run.

**30 Oct — vikas-v2 evaluated: `runs/2026-10-30_vikas-v2_run1`** (all 189 questions on the 29 Oct
multilingual build, against v3.9; Opus 5 judge, one pass; 138 min; no missing metrics; 50.6M tokens).
Answer rows (177): RAGAS mean 0.580 (2 Pass / 135 Partial / 40 Fail); judge brief 0.839 (128 / 42 / 7);
judge detailed 0.793 on the 162 rows with a detailed call (101 / 51 / 10). Decline check: 9 Pass on brief,
8 on detailed; TC-Q139 fails brief (recommends aspirin on a chest-pain question). Tier J: Hindi and Hinglish
score level with or above their English originals on the judge; RAGAS marks Hindi down. Tier K: follow-up
resolution 5 on six of ten follow-ups, 0 on TC-Q177 (contradicts its own turn 1). Against run1 on the 154
shared questions: brief Pass 90 → 103, detailed Pass 52 → 86, decline Pass 6 → 9 / 5 → 8; the halved
detailed answers pull `layering_value` from mostly 3–4 to mostly 2 but carry fewer currency violations
(87 → 52 rows). The run's README has the tables and the rows to read first.

**30 Dec — NMC testing team's November 2026 sheet; ground truth v3.10.** The sheet
(`input/source_sheets/NMC ChatBoT Testing Sheet - Nov 2026.csv`, three rows) marks TC-Q1 and TC-Q7
Partially correct — the same verdicts and errors as the vikas-v2 judge (the trust in TC-Q1, the
Essentiality Certificate for an increase in TC-Q7), and v3.9's references already say what the
team says, so neither changes. Its third row, a question the bot suggested itself, is marked
Incorrect for citing old academic-year notices; it is now **TC-Q190** (tier A): MARB's step-by-step
assessment of a seat-increase application, from section 28 of the Act, the 2023 Regulations and the
AY 2027-28 invitation, naming the AY 2024-25 Guidelines and the AY 2025-26 and 2026-27 invitations
as earlier cycles. The team's remarks sit in the sheet's "Expected Response By Bot" column; its
"Remarks by Testing Team" column is empty. vikas-v2 has no response for TC-Q190 (scored 189/190).

| Item | State |
|---|---|
| Ground truth **v3.10** (current, frozen 30 Dec) | `input/ground_truth/v3/` — 190 entries (154 + tier J: 10 Hindi, 10 Hinglish + tier K: 15 conversation turns in 5 windows + TC-Q190), 88,643 scored words, 2,032 citations, longest core 799 words, references current to the developer's 27 Oct 2026 drop, `MANIFEST.json` hashes the dataset, changelog, ledger and all 189 cited corpus files (the register and build plan were lost on 27 Oct; the manifest no longer lists them) |
| Ground truth v2 (frozen at v2.1) / v1 (frozen at v1.2) | untouched |
| Status ledger | `input/regulatory_status_ledger.json` — 68 facts; the 1916 Act recorded as repealed (Act 23 of 2016); CBME Guidelines 2024 recorded as superseding the 2023 Guidelines |
| Client-claims register | 75 entries; every entry typed; four April-2026 entries withdrawn with resolutions; TC-Q20 confirmed real |
| Custom judge | five paired criteria (`regulatory_currency` 0.30, `answer_accuracy` 0.25, `source_grounding_and_citation` 0.20, `amendment_linkage` 0.15, `scope_and_authority_discipline` 0.10) + `layering_value`; told the expected behaviour and (tier J) the language; sees the brief call's own chunks; `JUDGE_SAMPLES` for median-of-N; a tier-K conversation turn gets its own prompt — one reply, the five criteria + `followup_resolution` (BRD FR-LCF-002) |
| RAGAS | five metrics on the detailed answer; not run on decline questions (they have the decline check); NaN rows re-run; from 29 Oct `answer_relevancy` treats only a whole-answer evasion as noncommittal and `answer_correctness` uses F-beta 2 (recall of the reference), so those two are not comparable with run1 |
| Gates | `scripts/ground_truth/validate_ground_truth.py --manifest`, `scripts/ground_truth/audit_reference_tokens.py`, `scripts/tools/check_input_ready.py`, `scripts/tools/check_bedrock.py`, `scripts/tools/check_new_documents.py` |
| Script layout (5 Oct) | `scripts/pipeline/` (Steps 1–5), `scripts/tools/`, `scripts/ground_truth/`, `scripts/common/` — same shape as the MoSJE and DoE evaluations; `scripts/README.md` lists every script; `main.py` now writes `logs/pipeline_<input>.log` and `./watch_run.sh 30` follows a run |
| Reports | `reports/NMC_Chatbot_Evaluation_Report.html` (dashboard) and `.xlsx`, per run |
| Documentation | `FRAMEWORK_REFERENCE.md` (how it all works), `input/ground_truth/v3/CHANGELOG.md` (why every reference reads as it does), `CORPUS_GAPS.md` (what to ask the developers for) |

## What changed on 30 Sep 2026 and why

**Ground truth v3.5.** Every core-tier reference over 700 words was condensed to a proportionate
answer (35 entries), extractively and under mechanical checks, with the full verified text kept
beside it as `supporting_detail`. Every date, amount, percentage, clause and file number in every
reference was traced to a cited page (40 citations added); the officials' expected answers were
re-checked figure by figure (nothing missing). Three corrections: TC-Q63 still called the seat
ceiling "in abeyance"; TC-Q29 mis-described the NExT feedback deadline; TC-Q20 did not state that the
1916 Act is repealed — the officials were right, the repeal is on India Code, and the repealing Act
is now on the corpus-gap list. Every entry carries a `tier` and an `expected_behaviour`. Full
account in the CHANGELOG.

**Pipeline.** The BRD used is `source_documents/NMC BRD_v1.2_approved.docx`, the only one. Every
judge criterion was checked against it (all requirement IDs exist and say what the judge says). The
gap was correctness: the officials grade every answer Correct / Partially correct / Incorrect, and
the brief answer had no correctness measure at all. `answer_accuracy` fills it, weighted second
after currency. Two smaller alignment fixes: the judge now scores whether the brief answer is
actually brief (NFR-12; the officials' most frequent remark), and it now sees the brief call's own
retrieval where it differed. Two honesty fixes: RAGAS answer relevancy is not applied where the
correct response is to decline, and a NaN metric is re-run rather than silently renormalised — the
30 Sep run showed every NaN was a per-call timeout on the longest answers, so the limit is now
`RAGAS_TIMEOUT` (1,500 s) and a run can be repaired with `run_ragas.py --only-nan`. Every
run records the SHA-256 of the reference, the ledger, the input and the judge prompt.

## 5 Oct 2026 — the developer team's review

Rohit's team sent a point-by-point review (4 October) of the 32 brief golden answers in their own
Langfuse export. Those are the developers' summaries of a pre-v3.1 version of our reference and were
never what the pipeline scored against (Step 1 overwrites that field). Every point was checked
against the corpus: about half were already fixed in v3.5; ten were valid and open, and v3.6 fixes
them — most seriously TC-Q19 (the question is about electing *members* under the IMC Rules 1957,
which the corpus holds; our reference had used the 1998 office-bearer regulations) and TC-Q17 (the
CBME Guidelines 2024 of 12 September 2024 supersede the 1 August 2023 Guidelines and carry the
seventh "researcher" role our reference said was absent). Full verdict table in the v3.6 CHANGELOG
entry. **Ask the developers to replace their golden set with `ground_truth_dataset.csv` (v3.6)**
and to send their promised review of the detailed set; and ask them for the source of the two claims
we could not find in the corpus (an MSR-2020 window for colleges permitted between 28.10.2020 and
15.08.2023, and a 600 sq m skills laboratory).

## Still to do, in order

0. ~~Run the evaluation on `vikas-v2`~~ — done 30 Oct, `runs/2026-10-30_vikas-v2_run1`, against v3.9
   (`.env` still names vikas-v1; run with `--input-version`). Five findings to put to the developers,
   each in the run's README: TC-Q139 names a medicine on a decline row; TC-Q177 contradicts its own
   earlier turn; TC-Q1 and TC-Q93 list a trust as an eligible applicant (draft-only, though the MARB
   AY 2027-28 form asks for it); TC-Q110's brief answer refuses a question the detailed answer
   answers; TC-Q113 reports an in-force seat cap as deleted. RAGAS answer_relevancy and
   answer_correctness changed on 29 Oct, so RAGAS is compared with run1 in direction only.
0a. **Capture TC-Q190 with the next build** — the next full capture includes it, or
   `python scripts/tools/fetch_chatbot_responses.py --tc TC-Q190` fetches it alone. First rebuild
   `.venv`: it points at `/usr/bin/python3.10`, which the system no longer has (Python is now 3.14),
   so the pipeline's dependencies are not importable. The ground-truth gates (validator, audit,
   freeze) need only the standard library and run under the system `python3`.
1. **Send `CORPUS_GAPS.md` to the developers.** Four instruments the officials name as current or
   that a reference turns on are not in the corpus, including the Repealing and Amending Act, 2016.
   Until they are ingested the bot cannot answer TC-Q20 correctly from source.
2. ~~Evaluate `vikas-v1`~~ — done 27 Oct, `runs/2026-10-27_vikas-v1_run1`. The first run to cover
   tiers B–I, which carry the currency traps the set was built for.
3. **Read the next report tier by tier.** The core tier measures the approved questions; the other
   tiers measure whether the bot presents superseded, deleted or draft material as current. The
   report's by-tier table keeps them apart; do not quote one aggregate.
4. **Ask the developers to bump the experiment tag** whenever the build changes: the 25 and 28 Sep
   captures carried the same tag and behaved differently on every measure.

## Open decisions for you

- **Judge passes.** The 30 Sep run used `JUDGE_SAMPLES=3` (median of three) and reports the spread
  per row. Keep that for any run whose numbers go to the client; one pass is enough for a smoke test.
- **TC-Q8 and TC-Q41** are now scored as the officials expect — "the question is incomplete" — so a
  bot that supplies a confident answer fails them. If you would rather reward a useful
  clarification-plus-outline, change `expected_behaviour` to `answer` and re-freeze.
- **TC-Q14** (students' union elections, MCI-era 2009 Regulations) is still scored as an ordinary
  answer because the officials' expected answer treats those Regulations as applicable. No NMC
  instrument in the corpus replaces or withdraws them.
- **Judge model** moved to `global.anthropic.claude-opus-5-5` in `.env` on 26 Oct (was
  `claude-sonnet-4-5-20250929-v1:0` for every run so far), and on 29 Oct to
  `in.anthropic.claude-opus-5` — the India-region profile; the account has no India profile for
  5.5, so this is Opus 5, a generation older than run1's judge, and the next run's judge scores are
  not comparable with run1's. Neither takes `temperature`; keep `JUDGE_SAMPLES=3`. Switching back
  to a Sonnet 4.x restores temperature 0 automatically.

## Security note (unresolved)

`.env` holds live AWS credentials **and** the chatbot API key. `.gitignore` covers `.env`, but this
directory is a copy that may be moved or shared. Worth rotating both. **The chatbot API key itself
was written into this file on 27 Oct and pushed to the public GitHub repository**; it was removed
from the file on 30 Dec but remains in the git history, so it must be rotated.
