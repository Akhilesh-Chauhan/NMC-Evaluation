# Handoff — updated 30 Dec 2026 (ground truth v3.10: TC-Q190 from the NMC testing team's November sheet)

## Where things stand

The reference is frozen at v3.10 (30 Dec; v3.9 plus TC-Q190, see below), the pipeline is aligned to the approved BRD, the latest
capture is `input/vikas-v3` (30 Dec, all 190 questions; not to be evaluated — TC-Q7 and TC-Q190 went back to Vikas, and the whole set is refetched once the fixes are in, see below), and the latest run is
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

**30 Dec — `vikas-v3` captured** (`input/vikas-v3`, all 190 questions on the build Vikas updated for
the client's issues; 11:58–13:07 IST, 3 workers, 0 failures; readiness check READY). Not to be
evaluated: TC-Q7 and TC-Q190 went back to Vikas the same day, and the whole set is to be refetched
on the fixed build (Still to do, 0a); this capture stays as the record of the 30 Dec build.
Against vikas-v2 the brief and
detailed answers are now the same length (median ratio 0.89 → 1.00; the detailed answer is shorter
on 80 rows) and retrieval returns fewer chunks (median 39 → 28). On the reported issues the text has
changed on TC-Q139 (no aspirin), TC-Q1 (no trust among the eligible entities), TC-Q113, TC-Q110 and
TC-Q177 (both now answer), but TC-Q7 still lists an Essentiality Certificate for an increase and
TC-Q190 still cites the AY 2024-25 MARB Guidelines — both NMC remarks of November. The capture's
README has the figures and the first-look table.

**30 Dec — new AWS keys; RAGAS cut to fit their budget.** DevOps issued keys valid until 2 Jan 2027,
6 PM IST, with USD 450 for the whole period and Claude Opus 5 only (the `in.anthropic.claude-opus-5`
the 30 Oct run used, so scores stay comparable). The 30 Oct run's own token count prices at about
$477 at Bedrock's rate for the `in.` profile ($5.50 / $27.50 per million tokens, 10% over list per
third-party summaries of AWS's price list; AWS's own page not checked), RAGAS $409 of it, and a run
on vikas-v3's smaller retrieval at about $370–390. So `RAGAS_FULL_TIERS=A` now runs every RAGAS
metric on tier A and on 12 named edge cases, and faithfulness alone on the rest; with the judge on
all 190 that is about $180–220 a run (estimated), room for two. On the 30 Oct data, faithfulness is
the RAGAS signal the judge does not give outside tier A (answers whose statements the retrieved
passages do not back). What faithfulness alone misses is the retrieval diagnosis: on the six answers
outside tier A the judge failed, faithfulness was high (0.57–0.89) and context recall mostly low
(0.11–0.50) — retrieval missed the current material and the bot reproduced what it found. So the 12
(`RAGAS_FULL_TC`, listed in `config.py`) are those six (TC-Q57, Q76, Q78, Q93, Q105, Q161), the
other reported issues outside tier A (TC-Q110, Q113, Q177) and the weakest answer in tiers F, G and
I (TC-Q120, Q134, Q150). The report labels every RAGAS figure with what it covers ("tier A + 12
questions"); `scripts/tools/check_ragas_scope.py` checks the change offline on a copy of the 30 Oct run.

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
0a. **When Vikas says TC-Q7 and TC-Q190 are fixed, refetch all 190 questions into `input/vikas-v4`.**
   Not into `vikas-v3`: the fetcher reuses every answer already in a folder's `raw/`, so a re-run
   there would rebuild the 30 Dec answers without asking the bot anything. Name the new build in
   `CHATBOT_VERSION` (`.env`'s still names the 26 Oct build) and ask the two fixed rows first:
   `INPUT_VERSION=vikas-v4 CHATBOT_VERSION="NMC Bot UAT <date>, fixes for TC-Q7 and TC-Q190 (chatbot-uat.nmc.org.in)" .venv/bin/python scripts/tools/fetch_chatbot_responses.py --tc TC-Q7 TC-Q190`.
   If TC-Q7 no longer lists an Essentiality Certificate for an increase and TC-Q190 no longer
   cites the AY 2024-25 MARB Guidelines, run the same command with `--workers 3` in place of
   `--tc ...` (about 70 minutes; it reuses those two answers), then
   `.venv/bin/python scripts/tools/check_input_ready.py --input-version vikas-v4`. If either is
   unchanged, tell Vikas before spending the 70 minutes, and delete `input/vikas-v4/raw/` before
   the next try.
0b. **Evaluate `vikas-v4` with the new AWS keys (valid until 2 Jan 2027, 6 PM IST; USD 450 for the whole period).**
   They went into `.env` on 30 Dec, with the region moved to ap-south-1. `check_bedrock.py` first
   failed on permissions (an explicit deny for Opus 5 in the organisation's service control policy,
   and no IAM grant for the Titan model); DevOps fixed both, and **on 31 Dec it passes**: Opus 5
   (`in.anthropic.claude-opus-5`) replies and Titan returns 1,024-dimension embeddings. Listing
   inference profiles is still refused, which the run does not need. Re-run the check just before
   the evaluation. Then run with RAGAS cut to tier A and the 12 named edge cases (faithfulness on the
   rest), and the capture's build label so the report names the right build:
   `RAGAS_FULL_TIERS=A CHATBOT_VERSION="<the label used for the fetch>" .venv/bin/python main.py --input-version vikas-v4`.
   Without `RAGAS_FULL_TIERS=A` a run costs about $380 and two do not fit. At about $180–220 a run
   (an estimate) the budget holds `vikas-v4` and one more. `vikas-v3` is not to be evaluated
   (decided 30 Dec: its build is superseded, so the run would be wasted); the second run is kept in
   reserve for a fix to whatever `vikas-v4`'s evaluation finds. A fetch plus an evaluation take about
   three hours, so the reserve run has to start by about 3 PM IST on 2 Jan. Read `vikas-v4`'s spend
   in its `artifacts/token_usage.json` before starting it.
   `.venv` was rebuilt on 30 Dec on uv's managed Python 3.10.20 with the same package versions as
   before (the old one pointed at the system's removed Python 3.10).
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
