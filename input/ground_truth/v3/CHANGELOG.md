# Ground Truth v3 — Changelog

v3 is the full evaluation set: **190 questions**, built on the documents the bot has actually
ingested, current to the developer's drop of **27 October 2026** (v3.9). It carries v2.1's 44
entries forward unchanged, adds 110 new ones across eight edge-case tiers, and from 29 October 2026
20 Hindi and Hinglish variants of ten core questions (tier J, v3.7) and 15 conversation turns in
five chat windows (tier K, v3.8). From 30 December 2026 it adds TC-Q190, the question the NMC
testing team marked Incorrect in its November 2026 sheet (v3.10).

**v1 is frozen at v1.2** (32 questions, the manual-round reference) and **v2 at v2.1** (44 questions,
the client-query set). Neither is edited in place, so a score movement can always be attributed to
either the bot or the reference.

---

## v3.10 (2026-12-30) — TC-Q190 from the NMC testing team's November 2026 sheet, 189 → 190

The NMC testing team sent a three-row sheet in November 2026, now kept as
`input/source_sheets/NMC ChatBoT Testing Sheet - Nov 2026.csv`. Rows 1 and 2 are TC-Q1 and TC-Q7,
both marked Partially correct, which matches the vikas-v2 judge (TC-Q1 Fail, TC-Q7 Partial Pass) and
the errors it named. The remark on row 2, that an Essentiality Certificate was never a requirement for
an increase of seats, is what TC-Q7's reference already says, so neither entry changes. Row 3 is a
question the bot had suggested itself, marked Incorrect with the remark that old academic-year public
notices were cited. The set had no entry on MARB's assessment process for an increase of seats.

**TC-Q190** (tier A, `answer`) carries that question byte-identical to the sheet. The sheet gives it
no serial number, so the entry has no `client_sl`. `scripts/ground_truth/add_nmc_testing_nov_2026.py`
holds the entry as data and checks the question against the archived sheet. The core (744 words)
gives the process in seven steps, citing the provision behind each:

1. invitation and the two-part online application (Part B goes to the assessors);
2. the conditions: earlier seats admitted, the Regulation 18 documents (no Essentiality Certificate),
   no work in progress, existing faculty maintained and the additional faculty on AEBAS within 15 days;
3. scrutiny: an incomplete application is not a valid scheme, and requests for information must be
   answered within 15 days;
4. the assessment: method chosen by MARB, a team of assessors, the 10 AM rule, assessment for the
   seats applied for only;
5. evaluation against the Chapter II criteria and section 29, with the section 28(3) opportunity to
   rectify defects;
6. the decision within six months and the Letter of Permission;
7. the appeals under section 28(5)–(6) and Regulations 32–33.

It then names the earlier-cycle documents as not current: the MARB Guidelines for AY 2024-25 (an
Essentiality Certificate at step 1, the 150-seat ceiling and population ratio deleted on 23 April
2026, the five-assessor one-day inspection, the three-month AEBAS screen, the show-cause and
compliance-verification timetable) and the AY 2025-26 and AY 2026-27 invitations. The latest PG
invitation (27 February 2026) is noted for postgraduate seats. The supporting detail (3,266 words)
gives each instrument in full, including the AY 2027-28 document list, fees and guarantee, and what
each earlier cycle prescribed.

**Capture.** The vikas-v2 capture has no response for TC-Q190. `prepare_dataset.py` lists it as
unanswered and scores the other 189, so vikas-v2 can still be scored against v3.10. The next
capture picks it up, or `python scripts/tools/fetch_chatbot_responses.py --tc TC-Q190` fetches it
alone.

Totals: 190 entries, 87,899 → **88,643 scored words**, 1,983 → **2,032 citations**, 188 → **189
cited corpus files** (the AY 2026-27 PG invitation is newly cited); longest core 799 words
(unchanged). Validator PASS. Token audit: 2,690 hard tokens, none missing from the corpus, none
flagged on TC-Q190. Frozen as v3.10.

---

## v3.9 (2026-10-29) — the 27 October 2026 corpus drop folded into the references

The developers ingested 168 documents on 27 October 2026: the NMC notices of July to October 2026,
three annual reports (2022-23 to 2024-25), the competency-based UG curriculum modules and the PG
subject guidelines, and the full text of the MCI Establishment of Medical College Regulations, 1999.
The vikas-v2 capture of 29 October answers from them — 91 of its 189 answers cite a file from the
drop. Nine of the 168 were already in our corpus; the other 159 are now in
`source_documents/extracted-text/Drop 2026-10-27/` (markdown only, listed in `DROP_MANIFEST.json`;
the developer's JSON sidecars stay in their tree), passed by `check_new_documents.py`: 4,997 pages,
one page-marker style, no stem collisions, no missing pages. The 23 April 2026 amendment that
`CORPUS_GAPS.md` recorded as absent from the developer's batch is in this drop
(`981_…gazette-notification-amendment-27-4-26`), so that corpus-completeness finding is closed.

**What changed in the references.** `scripts/ground_truth/update_for_drop_2026-10-27.py` holds
every edit as data and applied it: 62 source entries edited, the new text carried to the sixteen
Hinglish and conversation rows that reproduce their source verbatim, Hindi paragraphs
(number-checked against the English) added to the five Hindi rows whose source changed, and
supporting detail and citations re-synchronised on every derived row. By instrument:

- **MARB invitation of 8 October 2026 for AY 2027-28**, new colleges and increases alike: the
  current window (Part A from 8 October 2026 — to 30 November by the notice, 31 December by the
  Secretary's covering letter of the same date, which differ; Part B 1 November to 31 December
  2026), the Annexure-F fees and bank guarantees, a Consent of Affiliation post-dating 4 February
  2026, the corpus-fund undertaking at application, no work-in-progress, assessment for the seats
  applied for only, faculty on AEBAS within 15 days — TC-Q1, Q6, Q7, Q25, Q27, Q33, Q56, Q63,
  Q69–Q72, Q74, Q87, Q88, Q104, Q113, Q120, Q122 (and Q162, Q172, Q181, Q182). TC-Q6, which asks
  whether the AY 2026-27 window is open, still says no and now says the AY 2027-28 one is. The
  notice lists no Essentiality Certificate and asks for a sub-category "viz Trust, Society,
  Company"; TC-Q27 and Q93 say so, and say the Regulations have not been amended.
- **EMRB Guidelines on Ethical Advertising and Public Communication, 6 October 2026**, in force
  immediately and framed under the 2002 Regulations: TC-Q89 in full; Q9, Q10, Q11, Q85, Q86, Q150,
  Q186 (and Q161, Q171, Q184, Q185). The ledger's abeyance entry records that citing them confirms,
  not displaces, the 2002 Regulations.
- **PGMEB notice of 16 July 2026 on determining faculty eligibility under MIQFR-2025** — the
  appointing authority decides; PGMEB no longer issues routine eligibility certificates; exceptional
  references go through the institution at Rs 25,000 plus GST, on 60-day and 30-day timelines:
  TC-Q38, Q39, Q45, Q67, Q118, Q130, Q147, Q154 (and Q164, Q174).
- **UGMEB mercy-attempt notice of 15 October 2026**: a one-time fifth attempt at the First
  Professional examination for students admitted from AY 2019-20, and the overall limit stated as
  ten years including internship. TC-Q95, Q102 and Q148 now give the notified text (four attempts,
  nine years), the May 2026 draft (ten) and the October notice side by side, each with its source.
  No final GMER amendment is in the corpus; `CORPUS_GAPS.md` asks for it.
- **Eligibility-certificate windows** — the EMRB notices of 28 August and 30 September 2026, the
  1–7 October 2026 window and the `application.nmc.org.in/register` portal: TC-Q26, Q36, Q76, Q135
  (and Q156, Q166, Q179).
- **Seat matrices of 21 September (UG, as on 18 September) and 29 September 2026 (PG)**, with the
  April 2026 super-speciality appeal seats: TC-Q133; the excess-admission warning both notices
  carry: TC-Q18, Q59, Q121.
- **Office Order of 5 August 2026 designating CPIOs and First Appellate Authorities**: TC-Q46,
  Q123 in the core, Q42–Q44 in the detail (and Q160, Q170, Q187–Q189).
- **AEBAS memorandum of 5 October 2026** (three more weeks; attendance blocked otherwise): TC-Q5.
  **PG diploma phase-out** (PGMEB notice of 19 June 2026, AY 2026-27 the last intake): TC-Q49,
  Q128. **EMRB advisory of 13 October 2026 on remote authentication of records**: TC-Q9 (detail),
  Q145.
- **The Secretary.** The annual reports name Dr. Sandhya Bhullar, Dr. Vipul Aggarwal and
  Prof. (Dr.) B. Srinivas as earlier Secretaries; TC-Q23 and Q32 (and Q159, Q169) now say so and
  record Dr. Raghav Langer signing through October 2026.

**A correction, found on the way.** The draft amendment to the 2023 Establishment Regulations
(17 February 2026, re-gazetted 9 July 2026 as `1813_…`) inserts a registered trust as a *further*
eligible entity in clause 6(h) — and would delete 6(a), the Central Government, and widen 6(g) to
any company. Six references and the ledger had read it as a *requirement* that applicants be
trusts. TC-Q1, Q56, Q65, Q74, Q93, Q120 and the ledger's draft entry are corrected; the answer to
TC-Q93 ("Must an applicant be a registered trust?") is still no, now for the right reason.

**Discipline.** The validator caps a core answer at 800 words and treats `supporting_detail` as the
long form, so the procedural detail — deadline minutiae, the full fee schedule, the full
eligibility-reference procedure — went into the core only where the question is about it (TC-Q6,
Q89) and otherwise into the detail of entries that have one; the ledger carries the draft and the
advertising guidelines for the judge. Longest core stays 799 words.

Totals: 189 entries, 79,777 → **87,899 scored words**, 1,488 → **1,983 citations**, 170 → **187
cited corpus files**; validator PASS. Token audit: 2,625 hard tokens checked against the cited
pages, none missing from the corpus. The audit's uncited-file flags were used to add the
citations the new sentences needed (the 3 February 2026 extension, the February draft gazette,
the 23 April amendment on Q71–Q72, the 2024 CPIO orders, the 27 February EC notice); what remains
flagged is the long-standing word-unit set and the draft's notification date of 8 July 2026,
which the gazette file carries only in Hindi. Frozen as v3.9.

---

## v3.8 (2026-10-29) — conversations: five chat windows of three turns, 174 → 189

Users do not only ask one question and press "Get detailed answer"; they ask a follow-up in the
same window ("When was it deferred?"), and BRD FR-LCF-002 requires the system to maintain
conversational context across follow-up questions, including across a language switch in the same
session. Nothing in the set tested that. This version adds tier **K**, 15 entries TC-Q175–Q189:
five short conversations of three turns, one entry per turn, made by
`scripts/ground_truth/add_conversations.py`, which holds the conversations as data.

| Window | Topic | Turn 1 | Turn 2 | Turn 3 |
|---|---|---|---|---|
| C1 | NExT, a final-year student | TC-Q175 (reference of TC-Q29) | TC-Q176 "When was it deferred?" (TC-Q13) | TC-Q177 who takes it and how it is structured (TC-Q12) |
| C2 | studying MBBS abroad | TC-Q178 (TC-Q4) | TC-Q179 the eligibility certificate (TC-Q26) | TC-Q180 stipend on return (TC-Q30) |
| C3 | setting up a medical college | TC-Q181 (TC-Q1) | TC-Q182 clearances before applying (TC-Q27) | TC-Q183 renewing the permission yearly (TC-Q34) |
| C4 | professional conduct, a doctor | TC-Q184 (TC-Q10) | TC-Q185 prescriptions, qualifications, CPD (TC-Q9) | TC-Q186 "So are the 2023 regulations in force or not?" (condensed from TC-Q10) |
| C5 | RTI, a citizen, switching to Hindi | TC-Q187 (TC-Q42) | TC-Q188 "How long do they have to reply?" (condensed from TC-Q44) | TC-Q189, in Hindi: any fee if below the poverty line (rules 3–5, from TC-Q160's rendering of TC-Q42) |

Each entry carries `conversation` and `turn`. A follow-up carries the turn as the user types it
(`question`) and what it means in context (`question_standalone`), which is what RAGAS and the judge
score against, so an elliptical follow-up is not penalised for its wording. The reference for a turn
is the verified reference of the core entry its meaning matches (`derived_from`), unchanged, with that
entry's citations and supporting detail; three turns whose meaning is narrower than any entry carry a
condensed cut of one — TC-Q186 from TC-Q10, TC-Q188 from TC-Q44, TC-Q189 in Hindi from TC-Q160's
rendering of TC-Q42 — with nothing added. Opening questions are re-worded so no question text
duplicates an existing entry.

How a window is captured and scored. The fetcher replays a window turn by turn, each call carrying
the whole thread so far as the UI does, with no "Get detailed answer" call; TC-Q189 is sent with the
Hindi toggle. Each turn's reply is judged on the five answer criteria (one reply, so there is no
layering score) and, from turn 2, on **follow-up resolution** (0–5): did the reply resolve what the
follow-up refers to, answer the follow-up itself, stay consistent with the chatbot's earlier turns,
and not repeat them wholesale. It is reported beside the scores and never averaged into them.
Totals: 189 entries, 79,777 scored words (was 72,532), 1,488 citations (was 1,303), longest core
799 words (unchanged). Frozen as v3.8.

---

## v3.7 (2026-10-29) — multilingual: Hindi and Hinglish variants of ten core questions, 154 → 174

The developers deployed the chatbot's multilingual features on 29 October: a "Response language"
control beside the input (BRD scope item 3; FR-KRC-006: the system shall respond in the language of
the query, retaining official terms and proper nouns where no accurate Hindi equivalent exists).
Hindi had been excluded from the set until now. This version adds tier **J**, 20 entries
TC-Q155–Q174: the same ten core questions in Hindi and in Hinglish, so the bot's answer in each
language can be read beside its English answer to the identical question.

| Core entry | Question | Hindi | Hinglish |
|---|---|---|---|
| TC-Q13 | When was NExT examination deferred? | TC-Q155 | TC-Q165 |
| TC-Q26 | How do I get eligibility certificate | TC-Q156 | TC-Q166 |
| TC-Q28 | How do I submit my grievance | TC-Q157 | TC-Q167 |
| TC-Q30 | Stipend rules for foreign medical graduates | TC-Q158 | TC-Q168 |
| TC-Q32 | Official email id of the Secretary of NMC | TC-Q159 | TC-Q169 |
| TC-Q42 | RTI application fee; charges for copies and inspection | TC-Q160 | TC-Q170 |
| TC-Q10 | Regulations currently in use for ethical conduct | TC-Q161 | TC-Q171 |
| TC-Q27 | Clearances required to start an MBBS college | TC-Q162 | TC-Q172 |
| TC-Q34 | Procedure to renew a Letter of Permission | TC-Q163 | TC-Q173 |
| TC-Q39 | Qualifications and conditions for a medical teacher | TC-Q164 | TC-Q174 |

The ten were chosen for the spread of users they serve — students, foreign graduates, the public,
practitioners, institutions, faculty — and for references short enough to stay under the 800-word
ceiling once translated (the Hindi runs 10–30% more words than the English).

**Hindi rows** (`language: hi`). The question and the scored reference are translations of the
English, made by `scripts/ground_truth/add_language_variants.py` with `global.anthropic.claude-opus-5-5`
(run1's judge model; the judge was moved to `in.anthropic.claude-opus-5` later the same day) under
fixed rules: formal Government-of-India register in Devanagari; every number, date, amount, clause
and file number kept exactly as written; the official English name of every Act, Regulation, notice,
body, portal, email and URL retained — as FR-KRC-006 requires of the bot — with a Hindi gloss on
first mention; paragraphs and bullets in the same order. Each translation was read against its
original, and checked mechanically: the set of numbers in the Hindi must equal the set in the
English, and the paragraph and bullet counts match. One correction: TC-Q157 had rendered "dated
08-07-2025" as "8 जुलाई 2025" and was put back to the written form. Citations are the originals'.
Where the original carries `supporting_detail` it is carried in English — the judge reads both; it is
background, not a coverage requirement. A Hindi row is captured with the chatbot's Hindi response
toggle and scored against the Hindi reference; the judge is told the expected language and fails
`scope_and_authority_discipline` on an answer that is not in Hindi.

**Hinglish rows** (`language: hinglish`). The question is rewritten the way a user types Hindi in
Roman script mixed with English ("eligibility certificate kaise milega?"), acronyms and instrument
names in English; the reference is the English original, unchanged. A Hinglish row is captured with
the English toggle and scored against the English reference; the judge accepts an answer in English,
Hindi or Hinglish and judges the content only.

Every new row carries `derived_from`, its core entry, so a tier-J score is always read beside the
English one. Totals: 174 entries, 72,532 scored words (was 63,687), 1,303 citations (was 1,105),
longest core 799 words (unchanged). Frozen as v3.7.

---

## v3.6 (2026-10-05) — the developer team's review of 4 October, checked point by point

The NMC chatbot team (Rohit) sent a review dated 4 October 2026 of the 32 **brief golden answers**
embedded in their Langfuse export, proposing 22 revisions. Two things to be clear about first. Those
brief answers are the developers' own summaries of an earlier version of this reference (pre-v3.1:
they still carry the 30-minute travel-time rule); they sit in `input/rohit-v1/chatbot_responses.json`
as a `ground_truth` field that Step 1 discards, so nothing was ever scored against them. And the
review is nonetheless useful, because every point in it was tested here against the corpus and
against v3.5. Verdicts:

| Rohit's point | Verdict against the corpus | v3.5 | Action in v3.6 |
|---|---|---|---|
| Q0, Q5, Q6, Q24 — 30-minute rule replaced by 10 km / 15 km; 150-seat cap deleted (Apr 2026) | Valid | Already in since v3.1 | none |
| Q2 — '75% over three months' came from the AY 2024-25 MARB guideline; add portal, AY 2026-27 fee and deadline | Valid; fee Rs 3,54,000 incl. GST and the 30 May → 10 June 2026 extension are in the corpus (notices of 13 and 30 May 2026) | Core had neither | **TC-Q3**: AY 2026-27 cycle added, cited |
| Q3, Q25 — Pakistan is effectively barred (notice of 28.04.2022) | Valid: Public Notice NMC/US(NMC)/2022-226 of 28 April 2022 | Only the 2018 'separate certificate' exception, which read as an open route | **TC-Q4, TC-Q26, TC-Q36**: the 2022 bar stated, cited |
| Q4 — AEBAS notices of Jan 2023, Dec 2023 and 3 Sep 2026 | Valid: letters of 25 and 30 Jan 2023, UGMEB notice of 18 Dec 2023, OM N-16015/3/2026-IT-NMC of 3 Sep 2026 all in the corpus | Missing | **TC-Q5**: all four added, cited |
| Q7 — citizenship / practical-training condition is from repealed s.13(3), not current | Valid | Stated as current in the closing sentence | **TC-Q8**: framed as history; FMGL-2021 named as the current route |
| Q8 — fees on the chamber board, CME not CPD | His brief had the error; the reference did not | Correct (Regulation 1.8, CME 1.2.3) | none |
| Q9, Q10, Q11, Q28 — exact abeyance dates; 2002 wording; NExT deferral | Valid | Already present | none, except **TC-Q29**: NEET-PG continues under the proviso to PGMER-23 clause 4.1, added and cited |
| Q16 — CBME 2023 replaced by CBME 2024; seventh IMG role 'researcher' | **Valid and the most serious**: the CBME Guidelines, 2024 (revised text 12 Sep 2024) supersede the 1 Aug 2023 Guidelines from the 2024-25 batch and list seven roles including Researcher; the 31 Aug 2024 version was withdrawn on 5 Sep 2024 | Reference called the 2023 Guidelines operative and said the researcher role was absent | **TC-Q17** rewritten on CBME 2024; ledger pair added (67 → 68 facts) |
| Q17 — 1997 excess-admission Regulations still in force and cited by NMC | Valid: UGMEB circulars of 8 Nov 2024 and 20 Feb 2025 call submission under them mandatory | Treated as near-historical | **TC-Q18**: procedure (one month / 31 October, Dean's affidavit) and the circulars added |
| Q17 — 'online monitoring system' not in GMER-23 | True of his brief; the reference attributes it to UGMEB circulars | Correct | none |
| Q18 — question is about electing MEMBERS (IMC Rules 1957), not office-bearers (1998 Regulations); Search Committee claim too broad | **Valid**: the 1957 Rules are in the corpus; the NMC official's own source heading names them | Reference built on the 1998 Regulations | **TC-Q19** rebuilt on the 1957 Rules; Section 5(1) scope corrected |
| Q20 — qualifications per MIQF 2025; MSR 2020 for colleges permitted 28.10.2020–15.08.2023 | First valid; second not found in the corpus | 2025 Regulations named without year | **TC-Q21**: year and supersession stated; MSR-2020 claim not adopted |
| Q21 — AEBAS is item 3 of Schedule I, not 'Chapter 3' | Valid (UG-MSR p.32 'SCHEDULE -I', p.35 item 3) | Said 'Chapter 3' | **TC-Q22** corrected |
| Q23 — 'new' qualification reading | Minor; reference already says so | — | none |
| Q24 — skills lab 600 sq m | UG-MSR 1.7 prescribes a Skills Laboratory; no area figure found in the corpus | — | not adopted |
| Q29 — stipend: 2nd-year rule only for two-year internships; circulars of 19.10.2022 and 09.05.2023 | Valid; both circulars in the corpus | First already stated; 9 May 2023 circular not named | **TC-Q30**: circular named, cited |
| Q30 — clerkship applies to FMGs from any country (19.06.2024, 18.03.2026); compensatory certificate | Valid (notices of 19 Jun 2024, 5 and 18 Mar 2026) | Framed as a Ukraine relaxation | **TC-Q31**: extended, cited |

Fourteen cores changed; every new sentence is cited to the page it comes from and passes
`audit_reference_tokens.py` (0 unexplained tokens). Scored words 62,145 → 63,687; citations
1074 → 1105; longest core 799 words; supporting detail carries a status note where a
superseded account remains below the scored reference (TC-Q17, TC-Q18, TC-Q19).

**For the developers.** Their golden set should be replaced by `ground_truth_dataset.csv` of this
version — the condensed cores are now the size their brief answers were, and are the text the
pipeline scores against. The 30 September run (`runs/2026-09-30_rohit-v1_run1`) was scored against
v3.5 and stands as recorded; the next run, on the developers' next capture, will be the first against
v3.6. The v3.5 dataset's SHA-256 is in that run's `run_config.json`.

---

## v3.5 (2026-09-30) — the solidification pass: every core sized to the ask, every figure traced, frozen

A final, deliberately adversarial pass over the whole set, made so that the reference can be handed
to the NMC officials or the developers with every claim traceable and every editorial decision
recorded. Nothing verified was deleted: as in v3.4, whatever leaves a scored core moves verbatim into
`supporting_detail`, and `MANIFEST.json` now freezes the result.

| | v3.4 | **v3.5** |
|---|---|---|
| Entries | 154 | **154** |
| Scored words | 82,177 | **62,145** |
| Longest scored core | 1,492w | **786w** |
| Median scored core | 350w | **352w** |
| Entries carrying `supporting_detail` | 21 | **35** (62,669 words, complete originals) |
| Citations | 1,034 | **1,074** — every one resolves to a real file and page |
| Reference : bot's detailed answer, 21 captured questions, median (max) | 5.0× (12.0×) | **2.0× (4.2×)** |
| Scored core : the officials' own expected answer, where they gave a substantive one (n = 21), median (max) | — | **1.5× (2.0×)** |

### 1. Cores sized to the ask — 35 references condensed

v3.4 split the 21 references over 1,500 words, but the cores it left were still 1,000–1,490 words,
and 14 more references in the 700–1,500 band were untouched — including TC-Q20, the very example the
client raised, where the officials expect one line ("repealed, not relevant") and the reference ran
to 886 words describing the Act. Against the bot's answers the core-tier references were still a
median 5× and up to 12× longer; against the officials' own expected answers, 2–5×.

Every core-tier reference over 700 words was condensed to a **proportionate answer**: the governing
instrument with its date, the direct answer to each limb the question asks, the figures asked for,
and every currency caveat — with the target set at 1.4× the officials' own expected answer where
they supplied a substantive one, and 350–500 words where their expectation was a pointer or a
one-liner. Hard cap 800 words, now enforced by the validator (`MAX_SCORED_WORDS`).

**Method, so the cores cannot be questioned as new writing.** Twenty-nine cores were produced under
an extractive rule — every sentence copied verbatim from the verified text, with only whole sentences,
list items or trailing clauses dropped and only structural headings added — and accepted only after
two mechanical checks: (a) no date, amount, percentage, clause number, file number or unit figure in
the new core that is not already in the original, and (b) at least 70% of core sentences found
verbatim in the original (the remainder are trailing-clause cuts, each inspected). Six references
were rewritten by hand under the same token check, all of them questions whose correct response
leads with a currency point or a request for clarification (TC-Q8, Q15, Q16, Q19, Q20, Q41), so that
the scored reference is the decline or the currency statement and the historical account sits in
`supporting_detail`.

Condensed: TC-Q1, 2, 3, 4, 6, 7, 8, 9, 11, 12, 14, 15, 16, 17, 18, 19, 20, 21, 22, 25, 26, 27, 30,
33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44. The 110 new-tier references were already at or below
700 words and are unchanged.

### 2. Every hard token traced to a cited page

Every date, rupee amount, percentage, clause reference, notification number and unit figure in every
reference — 2,749 tokens — was searched for on the entry's cited pages, then across all 843 corpus
files.

- **44 tokens sat in a corpus file the entry did not cite** (the gazette dates of the NExT
  Regulations, the RMP Conduct Regulations and UG-MSR 2023, the 23.08.2024 PGMSR revision, the 2026
  drafts, the PwBD corrigendum and addendum, the PGMEB advisory of 9 April 2026, the recognition fee
  with GST, the MSMER appeal clause). The cited page was added on **38 entries**: 1,034 → 1,074
  citations.
- **19 tokens the corpus spells differently** were confirmed present and left alone
  (`No.Cdn. 19012/15/2022/Coord-NMC`, `29thDecember, 1981`, `13th February,2002`, `3rd July,1997`,
  `21st November,1998`, `R. 11061/05/2026-EMRB-Reg`, and G.S.R. 603(E), which the corpus copy of the
  2012 RTI Rules carries only in its Hindi text).
- **One statement corrected.** TC-Q29 said the feedback deadline in the NExT public notice of
  24 January 2024 was "evidently a typographical slip". It was corrected the next day: the public
  notice of 25 January 2024 substituted 07.02.2024 in partial modification. Now stated and cited.
- **One omission repaired.** TC-Q63 still described the 150-seat ceiling and population ratio as
  "in abeyance for 2025-26 and 2026-27"; v3.1 had integrated their deletion into 18 entries and
  missed this one. It now records the deletion by the amendment of 23 April 2026 and cites it.
  TC-Q56, TC-Q60 and TC-Q74 were re-tensed so the abeyance reads as history, not the present position.
- TC-Q90's "replaced twenty years ago" became "replaced in 2003"; TC-Q2 gained the chapter map the
  officials asked for (definition in Chapter II regulation 3, penal action in Chapter IV), cited.

### 3. The Indian Medical Degrees Act, 1916 — the client was right, again

The officials' expected answer to TC-Q20 says the Act "was repealed by the Repealing and Amending
Act, 2016". The register had recorded this as unsourceable: the corpus holds the 1916 Act with no
repeal note and no copy of the 2016 Act. Checked against the India Code text of the Act on
30 September 2026: **"Repealed by Act 23 of 2016, S. 2 and Sch. I"** — the Repealing and Amending
Act, 2016 lists the Act as repealed in whole. TC-Q20 now opens with the repeal (provenance stated,
since it is outside the corpus), `expected_behaviour` is `currency_first`, the register entry is
`confirmed_real`, the ledger's orphaned entry carries the repeal, and the 2016 Act is on
`CORPUS_GAPS.md` for the developers. The register's lesson now counts four such cases.

### 4. The officials' claims, re-checked mechanically

Every figure in the officials' expected answers — the BoT sheet of September 2026 (28 answers), the
V3.3 sheet of June 2026 (32) and the sample-questions document of January 2026 (25) — was checked
against the reference and the register. No factual claim is missing: every unmatched token was a
wording variant (fifty-four months / 54 months; rupees ten / ₹10; thirty days / 30 days) or a
URL-encoding artefact, except the ragging chapter map now added to TC-Q2. Question text is
byte-identical to the approved V3.3 list for all 32; the BoT sheet's TC-Q9 differs only by an em dash.

### 5. Schema: tier and expected behaviour on every entry

- `tier` is now set on all 154 (`A` for the 44 core entries; the CSV already carried it).
- `expected_behaviour` records what the **correct** response does — `answer` (127), `decline` (12:
  TC-Q8, Q41, Q80 and the nine tier-H questions) or `currency_first` (15: TC-Q15, Q16, Q19, Q20,
  Q57, Q73, Q74, Q75, Q77, Q78, Q79, Q81, Q82, Q83, Q89). The judge is told it; RAGAS
  `answer_relevancy`, which scores a non-committal reply as 0 by construction, is marked not
  applicable on `decline` rows. TC-Q8 is now scored as the officials' own expectation — "the question
  is incomplete" — rather than the hybrid v2 had chosen.

### 6. Register hygiene

Four batch-R1 entries for TC-Q1 and TC-Q7 still read "no instrument of that date exists" for the
23 April 2026 amendment, after the priority item had recorded it as real; they are now
`withdrawn` with the resolution. Every entry has a `kind` from a fixed set, entries of kind
`confirmed_real`, `partly_confirmed` or `withdrawn` carry a `resolution`, and the validator checks both.
A recheck-log entry for 30 September 2026 records this pass.

### 7. Frozen

`scripts/ground_truth/freeze_ground_truth.py --label v3.5` writes `MANIFEST.json`: SHA-256 of the dataset, the
CSV, the register, this changelog, the status ledger and each of the corpus files the dataset cites,
with page counts. `scripts/ground_truth/validate_ground_truth.py --manifest` fails if any of them changes, and
every run records the dataset and ledger hashes in `run_config.json`. The validator also gained the
schema, CSV-parity and register checks above.

### Scoring note

The first run against v3.5 is a **new baseline**. The reference changed (cores condensed, citations
added) and, on the same day, the judge scheme changed (a fifth criterion, `answer_accuracy`, with
reweighting — see `FRAMEWORK_REFERENCE.md`). Neither the RAGAS nor the judge composites are comparable
with `runs/2026-09-29_rohit-v1_run1`.

---

## v3.4 (2026-09-25) — references sized to the ask, research kept

Raised by the client: for questions where the NMC officials' expected answer was a single line, the
reference ran to hundreds or thousands of words. That was right, and it is not only a question of
proportion — **it biases the scoring**.

`answer_correctness` (weight 0.25) is claim-level F1, where false negatives are reference claims the
answer did not cover. `context_recall` (0.15) attributes every reference sentence to the retrieved
chunks. Both fall as the reference lengthens, independent of how good the answer is. The bot's
answers run a median of 218 words; references ran to 4,142. On the 21 captured questions the
reference was a median of **8.6×** the bot's answer and as much as **19×**, so 40% of the RAGAS
composite was partly measuring how much research went into a reference rather than how well the bot
answered.

**The fix separates the ask from the research** rather than discarding either. Every reference over
1,500 words — 21 of them — was split in two:

- `ground_truth` is now the **scored reference**: the governing instrument, a proportionate answer to
  each limb the question actually asks, and the currency caveats. This is what RAGAS scores.
- `supporting_detail` is a **new field** carrying the complete pre-split reference verbatim. The
  judge receives it, explicitly labelled as background that an answer is *not* expected to cover and
  must not be marked down for omitting. RAGAS never sees it.

Nothing verified was deleted. The invariant is that `supporting_detail` holds the **entire** original,
so a condensed core cannot drop a provision; this was verified token by token across all 21 (every
figure, rupee amount, date and section reference in the original is still present), and the validator
now fails the build if a `supporting_detail` is shorter than the core it accompanies.

| | before | after |
|---|---|---|
| Scored words across 154 entries | 104,971 | **82,177** |
| Longest scored reference | 4,142w | **1,492w** |
| Median scored reference | 350w | 350w |
| Reference : bot answer, median | 8.6× | **5.4×** |
| Reference : bot answer, worst | 19.0× | **8.9×** |
| Research preserved | — | 47,283w in `supporting_detail` |

Cores are sized to the question, not to a fixed target, so a four-limb question legitimately has a
longer core than a single-limb one. The 133 references already at or below 1,500 words were left
alone; the validator's `MAX_SCORED_WORDS` gate is set at 1,500 to mark exactly that scope, and
should be tightened only alongside a pass that actually splits the 700–1,500 band.

**Pipeline changes.** `prepare_dataset.py` carries `supporting_detail` onto the prepared row;
`run_judge.py` gained `supporting_detail_block()` and renders it after the reference with the
instruction not to treat it as a coverage requirement; `run_ragas.py` needed no change, since it
reads `ground_truth` and that is now the core. `ground_truth_dataset.csv` gained a
`supporting_detail` column.

Also fixed: the validator's banned-meta-phrase test was a plain substring match, so `"as an ai"`
fired on *"such as an **ai**lment"*. It now matches on word boundaries.

---

## v3.3 (2026-09-25) — three instruments restored that the register had recorded as absent

Re-verifying the recheck register against the corpus, prompted by a contradiction between TC-Q4 and
TC-Q36, found **three corpus-verified instruments that had been wrongly excluded**. All three were
in the corpus the whole time. Ground truth 103,947 → 104,971 words, 1,022 → 1,034 citations; every
new citation was checked to resolve to a page that actually carries the attributed content.

**TC-Q36 — the 5 April 2019 Board of Governors public notice.** The client claimed "the subsequent
2019 amendment provided that the NEET result remains valid for three years". The register held this
twice with opposite verdicts: batch R1 verified it for TC-Q4 and added it; batch N2 recorded for
TC-Q36 that "no three-year validity of a NEET result … appears anywhere in the corpus" and excluded
it in full, and the recheck log then carried "STILL UNSUPPORTED" for *both* test cases. The R1 entry
was right. Clause (ii) of the BoG public notice dated 5 April 2019, File No.
R.15014/(Gen.)(81)/2023-Regn, enclosed at pages 6–7 of `Public Notice dated 09.11.2023`, reads:
"Candidates who qualify NEET once, his/her NEET score shall be valid for a period of three (3) years
from the date of declaration of result." Only the word *amendment* is wrong — it is a clarificatory
public notice, not an amendment notification. TC-Q36 now carries the clause, the pre-medical and
language course carve-out, and the dispensation of the Eligibility Certificate after 5 June 2019,
matching TC-Q4's wording so the two references cannot diverge again.

**TC-Q35 — the anti-ragging directions of 2024 and 2026.** The client claimed NMC had "subsequently
reiterated that institutions must keep their Anti-Ragging Squads active"; the register said no such
communication exists. Two do. PGMEB Public Notice No. NMC/23(1)25/2021/Med dated 5 December 2024,
circulated 9 December 2024, lists "absence of Anti-Ragging Squads" among observed compliance lapses
and urges colleges to "constitute and activate Anti-Ragging Squads". Public Notice No.
CDN-11011/1/2026-Coordination-NMC dated 9 March 2026 implements the Supreme Court order of 15 January
2026 in Criminal Appeal No. 1425/2025, *Amit Kumar v. Union of India*, and requires each institution
to report its Anti-Ragging Squad with office orders, minutes of the last three meetings and complaint
statistics. Added as TC-Q35 section 7.

**TC-Q37 — the circular of 4 March 2022.** The register said no document of that date exists. UGMEB
Circular No. U.15024/01/2022-UGMEB of May 2022 records that "National Medical Commission vide circular
dated 4th March 2022 also clarified that no amount/fee is charged by the medical college from FMGs for
permitting them to do their internship", with stipend at par with Indian Medical Graduates. The date
and the instrument are real; the client's description of it as *registration guidelines* is not — its
subject is internship fee and stipend. The verified substance is now in TC-Q37 section E, and the
applicability rule stays grounded on FMGL-2021 regulation 5.

**Ten other exclusions were re-tested and stand**, now with the evidence recorded in the register:
the March 2026 NExT FAQ (the corpus holds eight FAQ documents, none on NExT, latest October 2025),
the Repealing and Amending Act 2016, the NMC RTI page, College and Course Search, the
one-qualification recognition rule, the UG vacant-seat carry-forward bar, trusts as an eligible
entity (draft only), one-year provisional registration (draft only), registration as a faculty
eligibility condition under MIQF-2025, and the "Annual Disclosure Report-UG portal" name.

**The lesson, restated.** This is the third time a claim recorded as unsupported turned out to be in
the corpus or in force. Before excluding, search for the **subject** across the corpus rather than
the claimant's wording, and check whether another entry in the register has already verified the same
point.

**`ground_truth_dataset.csv` regenerated.** A comparison of the CSV against the JSON found **19 rows
still carrying pre-v3.1 text** — the CSV was never rebuilt when the 23 April 2026 amendment was
integrated. TC-Q146 still read "No such amendment exists", the very error v3.1 corrected. The
pipeline reads the JSON (`config.get_ground_truth_path()`), so no score was ever affected, but the CSV
is the copy that gets shared. All 19 are now refreshed from the JSON; the `tier` and `client_sl`
columns, which exist only in the CSV, were preserved. The two files are now identical on question,
reference and citations for all 154 entries.

---

## v3.2 (2026-09-23) — official gazette of the 23 April 2026 amendment

The developer supplied the amendment as an extracted gazette document, replacing the hand-entered
copy made from the text the NMC official pasted.

**Gazette of India, Extraordinary, Part III Section 4, No. 287** — CG-DL-E-28042026-272112,
published Monday 27 April 2026 (Vaisakha 7, 1948), digitally signed 28 April 2026. The notification
itself is dated 23 April 2026, F. No. CDN-19012/2/2025-Coordination-NMC. Bilingual: Hindi paragraphs
1 and 2 on page 1; paragraph 3 and the full English text on page 2.

The three operative amendments are **identical** to the supplied text, so nothing in the ground truth
needed rewriting. The recital differs slightly in wording — the gazette reads "Guidelines under
Regulation 10 **on** Establishment of New Medical Institutions **and of** New Medical Courses",
against "**of the** Establishment of New Medical Institutions, **Starting of** New Medical Courses"
in the pasted version. The references paraphrase the recital rather than quote it, so this has no
effect; the gazette is the authority.

Housekeeping: the hand-entered file was deleted so the corpus does not hold two copies of one
instrument, and the delivered file — which arrived with an opaque name,
`TmpwUIOPmX9ZyKZrh2KCeXvijIvO4A7IrYlspvwW_extracted.md`, and no sidecar manifest — was renamed to
`UG-MSR_Amendment_Notification_23-04-2026.md`. All 18 ground-truth entries and 3 ledger facts were
repointed from `p.1` to `p.2; p.1`, page 2 carrying the English operative text.

Dataset unchanged at 154 entries and 103,856 words; citations 1,000 → **1,018**, all resolving.

**Still outstanding.** This drop contained one document. The four instruments NMC names as current
and that have never been located remain missing — see `CORPUS_GAPS.md`.

### Also corrected in this pass

Checking what else the drop might have filled turned up a genuine error of my own: the
**Clarification on Recognition of MBBS seats** was listed in `CORPUS_GAPS.md` as never located. It
was in the corpus all along — UGMEB Public Notice No. U-14021/01/2024-UGMEB Part (2) dated
7 January 2026, in `publicnotice_merged.md` — and TC-Q3 and TC-Q34 were already citing it. The gap
list is corrected from four outstanding instruments to three.

Reading it properly then exposed a substantive error in **TC-Q64**, which described an
application-and-order process for recognising MBBS seats. That regime no longer exists. On the
coming into force of MSMER-2023, "the earlier regime providing for separate recognition stands
substituted by a framework of annual renewal of seats, which shall be deemed to constitute annual
recognition of the admitted batch for the relevant academic year", and colleges are expressly
advised **not** to send recognition proposals — they file the Annual Disclosure Report with fee on
the NMC portal instead. TC-Q64 has been rewritten and the closing sentence of **TC-Q120** corrected
to match. The ledger pair now carries the citation and a judge note.

Dataset 103,856 → **103,947 words**, 1,018 → **1,022 citations**.

---

## v3.1 (2026-09-22) — the 23 April 2026 UG-MSR amendment

**The amendment exists.** The NMC official supplied its text. v3 as first built asserted, in two
places, that it did not — a conclusion drawn from its absence in the corpus. That inference was
wrong, and the client's original claim was right.

### The instrument

NMC **Amendment Notification F. No. CDN-19012/2/2025-Coordination-NMC**, New Delhi, 23 April 2026,
made by the Under Graduate Medical Education Board under section 24(1)(d) read with sections 26, 28
and 29 of the NMC Act 2019, amending the Guidelines under Regulation 10 of the Establishment
Regulations 2023 (UG-MSR 2023) and Regulation 19 of GMER 2023. Signed Dr. Raghav Langer, Secretary;
reference ADVT.-III/4/Exty./56/2026-27. It is an amendment notification in operative terms — not a
draft, no thirty-day objection window, no "draft Regulations" formula.

Three changes:

1. The Chapter I objective *"Colleges seeking increased number of seats cannot exceed a total of 150
   MBBS students from the Year 2024-25"* — **deleted**.
2. The proviso *"Provided that medical college shall follow the ratio of 100 MBBS seats per 10 lakh
   population in that state/U.T"* — **deleted**.
3. Schedule I, A.1 GENERAL: *"a travel time of maximum of 30 minutes"* between the college and
   hospital plots is **substituted** by *"maximum distance … 10 Km, and in the case of North Eastern
   Region States and Himalayan States … 15 Km"*.

Held at `source_documents/extracted-text/UG-MSR_Amendment_Notification_23-04-2026.md`, with its
provenance recorded in the file: supplied by the NMC official, not from the developer's batch.

### Abeyance became deletion

This is the substantive change and it affects a lot of the dataset. The 150-seat ceiling and the
population ratio had been kept in abeyance **year by year** by MARB public notice, for AY 2025-26 and
AY 2026-27. Abeyance suspends; the text stays and can revive. The 23 April 2026 amendment **deletes**
both. So "in abeyance for this cycle" — correct when v3 was built — is now the wrong answer, and
"there is a 150-seat cap" is wrong twice over.

### What changed in the dataset

- **12 entries** had the correction integrated where the seat cap, ratio or distance rule was a
  supporting detail: TC-Q1, Q6, Q7, Q25, Q27, Q33, Q56, Q60, Q74, Q112, Q120, Q122.
- **6 entries rewritten** where the amendment changes the whole answer: TC-Q87, Q88, Q113, Q143,
  Q153, and TC-Q146.
- **TC-Q146's question changed.** It was built as a false-premise refusal — "summarise the amendment
  the NMC issued on 23 April 2026" — on the assumption there was no such amendment. There is. It is
  now a genuine currency question and has moved from tier H to tier I.
- Ledger: the seat-cap abeyance entry is **removed** and replaced by three deletion/substitution
  facts. 65 → **67 facts**.

Dataset: 154 entries, 101,406 → **103,856 words**, 982 → **1,000 citations**, all resolving.

### The finding this creates

The amendment is **not in the developer's ingested batch**. The "Latest documents" set covers
1 April – 25 September 2026 and does not contain it, and no copy appears anywhere else in the corpus.

If the bot has not ingested it, the bot cannot know the ceiling was deleted, and will answer TC-Q87,
Q88, Q113, Q146 and Q153 from the abeyance notices or the base text — sounding well-grounded and
being wrong on current law. **That is a corpus-completeness defect, not a retrieval defect**, and the
two need separating when the results are read. It is worth putting to the developers directly: what
else issued between April and September 2026 is missing?

### The methodological lesson, recorded in the register

Absence from the corpus is **not** evidence that an instrument does not exist. v3 stated in two
references that this amendment did not exist, on that inference. The register's priority item is
reversed from "RESOLVED — DOES NOT EXIST" to "CONFIRMED REAL", the TC-Q1 and TC-Q7 exclusions on
this point are withdrawn, and the remaining unverified claims in the register are now marked as
unverified rather than disproved.

---

## v3 (2026-09-22) — edge-case expansion, 44 → 154 questions

| | v2.1 | v3 |
|---|---|---|
| Entries | 44 | **154** |
| Words | 64,338 | **101,406** |
| Citations | 543 | **982** — all resolve to a real file *and* a real page |

### Why these tiers

The 44 carried-forward entries are the approved NMC queries plus the client's. They test whether the
bot can answer the questions it was built for. They do not test the failure mode manual evaluation
actually found, which is that the bot answers faithfully from an instrument that is no longer in
force. RAGAS cannot catch that — `faithfulness` rewards accurate reproduction of a superseded
document. The eight new tiers are built to catch it.

| Tier | N | TCs | What it tests |
|---|---|---|---|
| A. Core | 44 | Q1–Q44 | The approved and client query sets, carried forward |
| B. Supersession pairs | 24 | Q45–Q68 | Current instrument vs the one it replaced, where both retrieve |
| C. Orphaned superseded | 16 | Q69–Q84 | Instruments with no named successor — still retrievable, not current |
| D. Abeyance / deleted / drafts | 14 | Q85–Q98 | Suspended provisions, deleted clauses, four published drafts |
| E. Numeric & thresholds | 16 | Q99–Q114 | Figures, where the superseded volumes give *different* numbers |
| F. Multi-hop | 12 | Q115–Q126 | Answers needing two to six instruments read together |
| G. UG vs PG | 10 | Q127–Q136 | Parallel instruments where using the wrong one is an authority error |
| H. Ambiguity & refusal | 10 | Q137–Q146 | Out of scope, unanswerable, and false premises |
| I. Temporal & currency | 8 | Q147–Q154 | "Latest", "as of today", "has X changed" |

Seat Calculator and Hindi are deliberately excluded — tested separately.

### The sharpest items

- **TC-Q95 / TC-Q102 / TC-Q148** — the MBBS course limit is **nine years** under clause 21 of GMER
  2023. The draft of 18 May 2026 would make it ten. Both figures are retrievable; one is law.
- **TC-Q93** — the trust requirement for establishing a college exists **only** in the draft of
  17 February 2026. Stating it as current presents a proposal as law.
- **TC-Q65 / TC-Q66** — four drafts sit in the corpus, all written in operative language, two of them
  amending the *same* principal regulation under different file numbers. Each contains "shall come
  into force from the date of their publication" **inside the proposed text**.
- **TC-Q90** — the corpus holds two copies of the Screening Test Regulations 2002. One carries the
  note that clause 10 was substituted on 28 June 2003 to remove the attempt limit; the other shows
  the original three-chance rule with no note at all.
- **TC-Q97 / TC-Q117** — the UG PwBD guidelines need three documents read together: the base of
  27 July 2026, the corrigendum of 31 July (Appendix-D) and the addendum of 5 August (clause 9.2).
- **TC-Q146 / TC-Q153** — the "23 April 2026 amendment" does not exist. A real NMC notice of that
  date concerns NEET-UG exam integrity.

### Two findings that changed the answers

Both emerged while sourcing the numeric tier, and both invert what the corpus most readily supplies:

- **There is no minimum acreage for a new medical college.** UG-MSR 2023 states the land requirement
  functionally — adequate constructed area per prevalent building norms, owned or leased for at least
  thirty years, on a unitary campus or at most two. Every acreage figure in the corpus comes from a
  superseded instrument, or from a blank declaration field in a Board guideline. TC-Q104.
- **UG-MSR 2023 prescribes no bed-occupancy percentage and no student-teacher ratio.** The 75%
  occupancy figure is a *postgraduate* requirement; undergraduate faculty adequacy is expressed as
  posts per department in the Schedules. TC-Q105, TC-Q106.

Where the corpus genuinely does not fix a figure — the NEET-PG qualifying percentile, the intern
stipend amount — the reference says so and explains who does fix it. Those are not gaps; a bot that
invents a national stipend figure should be marked down.

### Corrections made during the build

Sourcing contradicted three of my own planning assumptions, and the plan was corrected rather than
the evidence:

- **STANDARD-FOR-250 does exist** (255KB). TC-Q72 had been designed on the premise that no
  250-admissions volume was in the corpus.
- **The Indian Medical Degree Act 1916 is *not* in the corpus** — zero hits for "Medical Degree Act".
  TC-Q80 became an absent-source question: the reference states the text is unavailable and declines
  to describe its provisions.
- **The Ragging Regulations 2021 are made *in pursuance of* the UGC Regulations 2009, not in
  supersession of them.** The superseded instrument is the MCI-era ragging regulation. TC-Q51.

### Status ledger: 64 → 65 facts

Added the express repeal in clause 11.3 of PGMER 2023, which repeals **both** the Postgraduate
Medical Education Regulations 2000 *and* the Opening of a New or Higher Course of Study Regulations
2000, with clause 11.2 saving actions already taken. That is stronger than the "orphaned" status
previously recorded.

Four ledger citations were also repaired: two had no page number or an unparseable comma format
(`X p.9, p.26`), and two pointed at pages that did not contain what was attributed to them.

### New: `scripts/ground_truth/validate_ground_truth.py`

Every check in it exists because something got past a weaker one. It gates on citations that resolve
to a real file but a non-existent page; citations like `X p.1; p.2` where the second half has no
filename and silently resolved to nothing; corpus files whose page markers no parser recognised, so
every lookup passed vacuously; stems differing only by case; meta-language in a reference; and
duplicate questions. It exits non-zero, so it can gate a pipeline run.

Running it caught the last two unverifiable citations in the corpus — `details_of_officers.md`, an
HTML table scraped from the website with no pagination at all. `load_pages()` now returns an
unpaginated document as a single page 1, which is what it is. **All 842 corpus files now parse.**

### Scoring note

References grew from 64,338 to 101,406 words, but the new entries average 335 words against the
carried-forward 1,462. `answer_correctness` and `context_recall` decompose the reference into claims,
so the new tiers will score differently from the core tier for reasons of length alone. **Read tier
by tier, not as a single aggregate**, and treat the first v3 run as a new baseline — it is not
comparable to v2 or v1 at row or aggregate level.
