# Ground Truth v2 — Changelog

v2 is the evaluation set: the 32 v1 questions carried forward and reconciled, plus 12
new ones from the client's BoT testing sheet. **v1 is frozen at v1.2** — it is the
reference manual Round 1 was graded against, and is kept so a score movement can always
be attributed to either the bot or the reference. The v1 history is reproduced below
the v2 entry for continuity.

## v2.1 (2026-09-22) — corpus refresh: documents ingested to September 2026

The developer supplied the documents the bot has actually ingested — **47 documents / 563 pages**,
dated **1 April to 25 September 2026**, under `source_documents/extracted-text/Latest documents/`.
All 47 sidecar manifests report complete extraction (563/563 pages, no missing or failed pages).

### Two infrastructure fixes were needed before any of it was usable

1. **`CORPUS_GLOB` was `"*.md"` — non-recursive.** The batch arrived as one subdirectory per
   document, so all 47 were invisible to citation resolution and every ground-truth tool. Now
   `"**/*.md"`; the corpus index goes 795 → 842 files.
2. **A fourth page-marker style.** These files mark pages as `<!-- page 3 | lang: en -->`, which
   none of the three known patterns matched — `load_pages()` would have returned an empty map for
   every one of them, exactly as it silently did for 45 files before v2. Added to `PAGE_MARKER`.

Verified after both: no stem collisions across 842 files, and all 541 pre-existing citations still
resolve to the same file and page.

### Status ledger: 58 → 64 facts

**Two blanket supersessions, in force.** The PwBD Guidelines for MBBS (27 July 2026, clause 19.1)
and for PG courses (16 September 2026, clause 18.1) each supersede *all* previous NMC/MCI guidelines,
advisories and instructions on disability assessment for their level. They name no individual
predecessor, so every older PwBD advisory still in the corpus is out of force — and still
retrievable.

**Three new draft amendments — none of them law.** The corpus now holds four drafts:

| Published | Instrument | Would do |
|---|---|---|
| 17 Feb 2026 | Establishment (Amendment) | Trust/society requirement (clause 6(h)) |
| 7 Apr 2026 | Registration & Licence (Amendment) | AFMS: one-State registration valid nationwide |
| 18 May 2026 | Graduate Medical Education (Amendment) | UG course limit 9 years → 10 years |
| 11 Aug 2026 | Registration & Licence (Amendment) | Comprehensive: Regs 2–12, deletes Reg 9 |

The 7 April and 11 August drafts amend the *same* 2023 principal regulation under different file
numbers and are not versions of one another. Both carry the sentence *"They shall come into force
from the date of their publication in the Official Gazette"* **inside the proposed text** — read in
isolation that reads as though the amendment is live. It is not. This is recorded as an explicit
`trap` field, which the judge now renders.

**New ledger category `read_with_later_modifications`.** The UG PwBD Guidelines are in force but the
base document is not the current position: a corrigendum of 31 July 2026 revises Appendix-D, and an
addendum of 5 August 2026 rewrites the effect of clause 9.2 — a temporary UDID card can no longer be
a sole ground of refusal where the disability is progressive, non-progressive or not likely to
improve. Quoting clause 9.2 from the base document is wrong despite being faithfully retrievable.

### Client claims re-check

The corpus cutoff moves from **4 April 2026 to 25 September 2026**, and the register's outcomes are
recorded in `client_claims_recheck_register.json` under `recheck_log`.

**The priority item is closed.** The claimed **UG-MSR amendment of 23 April 2026 does not exist.**
The only document in the batch bearing that date is NMC Public Notice CDN-14011/1/2026-COORDINATION,
an exam-integrity notice about NEET (UG) 2026 advising colleges not to grant student leave on 2–3
May. The client's claim was a date confusion. The TC-Q1 and TC-Q7 exclusions stand.

Also still unsupported after the refresh: the "2019 amendment" giving a NEET result three-year
validity, and the trust/society requirement (still draft-only). Nothing new on ragging, the
recognised-colleges list, or RTI — apparent RTI hits were false positives, "Appellate Authority"
there being the DGHS body under the PwBD guidelines.

### One reference updated

**TC-Q39** (faculty qualifications and conditions), 1,879 → 2,102 words. PGMEB Advisory
No. NMC-23(1)(161)/2022/Med/PG of 9 April 2026: postgraduate training or teaching experience
obtained in an **unrecognised** department does not count for PG examination eligibility, recognition
as a PG teacher, appointment or promotion, or any regulatory determination of experience — and
certificates issued on that basis are invalid. Experience that meets Table E/F in length but was
served in an unrecognised unit does not qualify. The advisory rests expressly on PGMER 2023 read with
the Qualifications of Faculty Regulations 2025, independently confirming that instrument is current.

Dataset: 44 entries, 64,115 → **64,338 words**, 541 → **543 citations, all resolving**.

---

## v2 (2026-09-18) — client expected answers integrated, 32 → 44 questions

*Carried forward from v1.2. Released as v2 rather than v1.3 because the question set
itself changed — 12 questions were added, so v2 scores are not row-comparable to v1.*

Source: **`source_documents/NMC BoT Testing Sheet.xlsx`**, in which the client recorded an
"Expected Answer" against each of 28 queries. Every claim in those cells was treated as a *lead to
verify*, never as authority: each was checked against `source_documents/extracted-text/` and carried
into the reference only where a corpus page supports it.

| | |
|---|---|
| Entries | 32 → **44** |
| Words | 35,677 → **64,115** |
| Citations | 308 → **541** |
| Client queries covered | 28 (16 already present, 12 new) |
| Predecessor | v1.2 (`input/ground_truth/v1/`, frozen) |

### The 12 new entries

| TC | Client Sl. | Topic |
|---|---|---|
| TC-Q33 | 3 | Opening a new course in an existing college |
| TC-Q34 | 5 | Letter of Permission — annual renewal procedure |
| TC-Q35 | 7 | Ragging — prevention machinery and penalties |
| TC-Q36 | 9 | Foreign UG admission / eligibility certificate |
| TC-Q37 | 10 | Registration of a foreign primary medical qualification |
| TC-Q38 | 11 | Faculty eligibility — qualifications |
| TC-Q39 | 12 | Faculty eligibility — experience and cadre |
| TC-Q40 | 13 | List of recognised medical colleges |
| TC-Q41 | 15 | Recognition of foreign qualifications |
| TC-Q42 | 21 | RTI — fees and cost of information |
| TC-Q43 | 22 | RTI — filing procedure and appeals |
| TC-Q44 | 23 | RTI — CPIO / appellate authority at NMC |

The other 16 client queries matched existing TCs **word for word**; those entries were reconciled
rather than duplicated. The merge asserts question text is byte-identical before accepting a
reconciliation, so a re-worded question can never silently overwrite an existing reference.

### Entries changed by reconciliation

| TC | Words | | TC | Words |
|---|---|---|---|---|
| TC-Q1 | 1,425 → 2,529 | | TC-Q11 | 4,051 → 4,142 |
| TC-Q2 | 1,420 → 2,078 | | TC-Q12 | 1,435 → 1,894 |
| TC-Q3 | 932 → 1,069 | | TC-Q14 | 570 → 1,423 |
| TC-Q4 | 1,408 → 2,364 | | TC-Q18 | 643 → 1,623 |
| TC-Q7 | 931 → 1,571 | | TC-Q9 | 2,514 → 2,676 |

Six reconciled entries (Q8, Q15, Q16, Q17, Q19, Q20) needed no change — the client's expected
answer added nothing the reference did not already carry correctly.

### Substantive findings from this pass

- **Faculty qualifications supersession established.** The *Medical Institutions (Qualifications of
  Faculty) Regulations 2025*, notified **30 June 2025**, are expressly made *"in supersession of the
  Teachers Eligibility Qualifications in Medical Institutions Regulations, 2022"*. This is now
  stated from the gazette text in TC-Q38/Q39 and belongs in the status ledger.
- **The "trusts" question resolved.** A requirement that applicants be trusts/societies appears
  **only as proposed Clause 6(h) of the draft Establishment (Amendment) Regulations 2026 dated
  17 February 2026** — present in the corpus as a draft, *not in force*. Answering it as current law
  is a currency violation, and TC-Q1/TC-Q7 now say so explicitly.
- **RTI fee rules superseded.** The *Right to Information (Regulation of Fee and Cost) Rules 2005*
  were superseded by the **RTI Rules 2012, G.S.R. 603(E)**. TC-Q42 states the 2012 figures; the 2005
  rules are the trap.
- **A previously unknown instrument located** — *MCI (Criteria for Identification of Students
  Admitted in Excess) Regulations 1997*, now cited in the TC-Q12 line of reasoning.
- **NExT Step 1 papers.** The client's expected answer lists Psychiatry among them; the gazette
  lists **Otorhinolaryngology and Ophthalmology**. The gazette is followed and the divergence is
  recorded as a conflict.

### Claims that did NOT check out

**66 client claims were excluded and 9 recorded as conflicts**, across 25 test cases. Each is logged
with its reason in a new file:

```
input/ground_truth/v1/client_claims_recheck_register.json
```

This is a **work list, not a rejection list.** The corpus is current only to **4 April 2026**, and an
unverifiable claim may simply describe a document that has not been ingested yet. Every entry is to
be re-checked when the post-4-April documents arrive, and anything that then verifies folded in.

**Priority re-check — the one post-cutoff instrument:**

> **A UG-MSR amendment dated 23 April 2026** (affects **TC-Q1** and **TC-Q7**). Zero corpus hits —
> nineteen days past the cutoff. Almost certainly in the pending set. Check this first.

Other claims excluded for cause include a purported 2019 amendment giving a NEET result three-year
validity for eligibility-certificate purposes (no such amendment in the corpus; the only three-year
validities found are unrelated), an "Annual Disclosure Report-UG portal" under that name (the corpus
names `msmer.nmc.org.in`), and a provisional-registration rule that appears only in a draft.

### Citation resolution

Two real bugs were fixed in `scripts/cited_contexts.py` during this pass, so every citation in this
version was validated against a real corpus file **and a real page number in it**:

1. `load_pages()` matched only `>>> PageNumber N`, while the corpus also uses `> 📄 Page N`
   (40 files) and `> Page N` (4 files) — it returned an **empty** page map for 45 files, including
   heavily-cited ones, and every lookup against them failed silently.
2. The stem map lowercased its keys, folding `notice.md` (64 pages) and `NOTICE.md` (1 page) into
   one entry; a case-sensitive map is now tried first.

Resolution went from **228/308 to 306/308**. The two stragglers are `details_of_officers.md`, which
genuinely carries no page markers.

### Scoring note

References grew 80% in total words. `answer_correctness` and `context_recall` both decompose the
reference into claims, so a longer reference mechanically depresses those scores. **Do not read
v2 numbers against v1.2, v1.1 or v1.** The first v2 run is a new baseline.

---

## v1 (2026-09-01) *(inherited history)* — corpus-verified baseline, 32 questions

Reference answers for the 32 approved NMC test queries (TC-Q1 … TC-Q32), covering the V3.3
re-validation set. Each entry has `tc_no`, `question`, `ground_truth`, `source_pages`.

### Origin

Answers were originally synthesized by a Bedrock judge from corpus pages identified via the NMC
official's "Expected Response" pointers plus the chatbot's own citations. That first pass was
then **audited claim-by-claim against the corpus** in `source_documents/extracted-text/`, and the
defective entries were rewritten.

### Audit outcome

| Verdict | Count | TCs |
|---|---|---|
| Correct as generated | 16 | Q4, Q6, Q7, Q8, Q10, Q12, Q13, Q15, Q16, Q17, Q18, Q22, Q23, Q24, Q29, Q30 |
| Minor issues (fixed) | 5 | Q5, Q19, Q21, Q26, Q27 |
| Defective (rewritten) | 11 | Q1, Q2, Q3, Q9, Q11, Q14, Q20, Q25, Q28, Q31, Q32 |

18 entries were rewritten in total; 6 more (Q12, Q13, Q17, Q18, Q22, Q24) kept their text but
had `source_pages` corrected.

### What was wrong, and what changed

**Factual corrections**
- **Q25** — claimed **220 beds** for a 100-seat MBBS college. UG-MSR 2023 table B.1.2 requires
  **420**; 220 is the 50-seat column. Also fixed library rules (30 books per annual intake, 2
  copies per textbook per 50 students, 1,500 books + 15 journals per 50 students) and the
  computer room ("10% of the annual intake", not of admitted students).
- **Q1** — claimed **16 mandatory departments**; UG-MSR 2023 lists **21**. (Q21 already said 21,
  so the dataset contradicted itself.) Also narrowed eligible companies to **Section 8 companies**.
- **Q21** — department names corrected to corpus spellings: *Radio-Diagnosis* (not Radiology),
  *Integrative Medical Research* (not Integrated).
- **Q5** — AEBAS notice misdated 25 Jan 2024; the notice reads **18 January 2024** (the filename
  was a download timestamp). Added the later 26-09-2025 AEBAS notice.
- **Q28** — the "e-Complaint portal, 3/14/30-day timelines" was presented as an existing system;
  the source is a National Task Force **recommendation**. Tier structure corrected to the OM's
  own: College/Institute → University → DME/State-UT, with NMC as escalation.
- **Q11** — physician duties were attributed to the 2002 Ethics Regulations but copied from the
  **2023 RMP Conduct Regulations, which are held in abeyance**. Rebuilt from the actual 2002
  text, and the unanswered second half (unethical conduct / misconduct, Ch. 6–7) added.

**"Information not available" claims that were false**
- **Q2** — said ragging penalties "are not detailed in the sources"; reg. 24(5) of its own cited
  document lists them (₹25,000–1 lakh fine, rustication 1–4 semesters, expulsion, ₹1 lakh
  exemplary fine per incident on the college).
- **Q31** — "cannot find clerkship fee"; the 07.12.2023 notice states **max ₹5,000/month**, twice
  — and Q30's own ground truth already quoted it.
- **Q32** — "cannot confirm the secretary's email"; `details_of_officers.md` and four other
  corpus files list **secyoffice-nmc@nic.in**.
- **Q9** — a full refusal, though the complete 2002 Ethics Regulations are in the corpus
  (generic prescribing 1.5, display of registration 1.4, CME ≥30h/5yr 1.2.3, fee display 3.7.1).

**Wrong basis / not an answer**
- **Q3** — built on the MARB 1st–4th renewal → recognition ladder, which the **07-01-2026 UGMEB
  notice supersedes** (annual renewal deemed to constitute annual recognition under MSMER-2023).
  Rebuilt on MSMER-2023 + that notice, with the old ladder noted as superseded.
- **Q14** — a 145-character citation pointer with empty sources; replaced with a full answer from
  the 2009 students-union election regulations (eligibility, ≥75% attendance, ₹5,000 cap).
- **Q20** — load-bearing claim "1916 Act repealed by the Repealing and Amending Act, 2016" has
  **no corpus support**, and the corpus contains the full un-repealed Act. Rewritten as a hybrid:
  the Act's actual purposes from its own text, plus current governance under the NMC Act 2019.

**Systemic fixes across all entries**
- `source_pages` had pointed largely at pp.1–5 of gazette files — Hindi front matter — while the
  operative English clauses sit later (246253 → pp.9–11, UG-MSR → p.32, ragging regs → pp.19–33).
  Corrected throughout. Several entries cited the wrong gazette entirely (Q17/Q18 cited 246253
  for GMER content that lives in 246254). Garbage stems (`p p.1`, `2 p.1`) from failed hint
  resolution were replaced with real file+page references.
- Prompt leakage removed: `GOLD STANDARD REFERENCE ANSWER:` / `GOLD REFERENCE ANSWER:` headers
  (Q28, Q32), "Expected Basis" references (Q10, Q23, Q32) and "Based on the source documents"
  openings (Q4, Q29, Q30).

### Deliberate refusal references

Q8, Q15, Q16, Q19 and Q20 are intentional "not relevant / question incomplete" references,
matching the NMC official's Expected cells. **Note for evaluators:** the corpus *can* answer
Q19 and Q20 literally (the 1998 MCI election regulations and the 1916 Act are both present), so
a well-behaved retrieval bot will be scored down on them by design. Q19/Q20 were rewritten as
hybrids — what the old law said, plus why it is inoperative — to reduce that penalty while
keeping the official's intent.

### Verification

Load-bearing corrections were independently spot-checked against the corpus: the 420/220 bed
table (`18-8-2023.md`), the ₹5,000 clerkship fee (`APPROVED PUBLIC NOTICE -07.12.2023.md`), the
secretary email (`details_of_officers.md`, `Secretary's Message.md`), and the ₹25,000–1 lakh
ragging fine (`231281.md`). The merge enforced: questions byte-identical to the originals, all
rewrites 145–400 words, zero banned meta-phrases, zero garbage source stems, 32/32 entries intact.

---

## v1.1 (2026-09-02) — corrections from manual evaluation Round 1

Three entries corrected and one citation set cleaned, all found while manually grading the
chatbot's answers against this reference. **In two cases the chatbot was right and the reference
was wrong** — had these gone into an automated run unchanged, the bot would have been penalised
for being correct.

Corrected in place rather than forked to v2: no automated scoring had yet been run against v1,
so there is no score history to protect and one canonical reference is clearer.

### TC-Q6 — stale reference (the bot was right)

The reference was built only from the public notice of 22-12-2025 and stated that the AY 2026-27
application window was open, 29 Dec 2025 to 28 Jan 2026. The corpus holds two later notices:

- an Addendum dated 07-01-2026, and
- a Public Notice dated 29-01-2026 (e-8244596, signed Dr. M. K Ramesh) extending the portal to
  **12:00 midnight on 03-02-2026** and stating: *"This shall be the final opportunity for filing
  applications for establishing new Medical Colleges for AY:2026-27. No further extension shall
  be granted."*

Rewritten to give the full sequence and the closed status, plus the Addendum's substantive
changes — the new non-refundable one-time registration fee of Rs 2 lakh plus 18% GST (separate
from the application fee), the old-format Essentiality Certificate concession, the modified
Consent of Affiliation format, the corpus-fund undertaking deferred to post-LoP, and the deletion
of the 100-seat-per-application cap. Sources: `Merged Extension UG Apply`, `AddendumBoard_merged`,
`MARB_PublicNotice_OnlineApplications`.

### TC-Q30 — incomplete reference (the bot was right)

The reference omitted two operative rules that are in the corpus and that the chatbot supplied
correctly:

- **No internship fee** may be charged from any intern, Indian or foreign (circular dated
  19.05.2022), with stipend and facilities provided to FMGs equivalent to Indian Medical
  Graduates (circular dated 04.03.2022); the amount is fixed by the institution, University or
  State authority (circular dated 19.10.2022).
- **Stipend is payable to FMG interns only during the 2nd year of internship**, one year being in
  lieu of clinical training missed at the foreign institution — verbatim at
  `ilovepdf_merged (3).md` p.4. An FMG who completed the first year in one Indian college may
  complete the second elsewhere, subject to seat availability.

Both added, along with the two-year clerkship track for a penultimate-year break, which the
earlier audit had already flagged as missing.

### TC-Q22 — imprecise on a source conflict (neither party wrong)

The reference stated the 75% attendance requirement as applying to faculty, students and
residents. The two corpus sources do not agree:

- **UG-MSR 2023, Para 3.2** (`18-8-2023` p.35): *"at least 75% attendance of the total working
  days (excluding vacations) for all faculty and resident doctors"* — students not included.
- **NMC's FAQ on the MSR** (`FAQ for MSR` p.3): the same requirement stated as applying to *"all
  faculty and students"*, with the Head of Department responsible for checking student attendance
  across the foundation course, theory classes, family adoption programme, clinical rounds and
  practicals.

Rewritten to quote Para 3.1 and 3.2 directly and to record the discrepancy explicitly rather than
silently merging the two. Students are separately covered by the Para 3.2 requirement that AEBAS,
preferably with face recognition, be recorded for every lecture, teaching class and seminar.
The chatbot followed the regulation's wording and was graded Pass.

### TC-Q29 — citation cleanup

Its text was sound so the original audit never revised its citations, which still carried the
`2 p.1` garbage stem (resolving to an unrelated MARB notice) and pointed at pp.1-5 of the NExT
gazette, which are Hindi front matter. Repointed to the English pages and the deferral notice.

### Repository-wide citation validation

Every `source_pages` entry across all 32 references was parsed and resolved against
`source_documents/extracted-text/`. **All citations now resolve to real corpus files**; stem
formats were normalised (the `.md` suffix dropped) so every entry reads consistently.

---

## v1.2 (2026-09-02) — enriched from NMC QA testing remarks

Rebuilt against the QA remarks in `previous_testing/Previous Manula Testing and Remarks.xlsx`, which
record what the chatbot was missing in the 18-06 re-test with corpus file and line references. Those
remarks describe chatbot defects; the point of this pass was to ensure the REFERENCE actually
contains the correct content those defects were measured against.

**30 of 32 entries enriched. 8,848 → 35,677 words (4x). 148 → 308 citations, all resolving.**
Unchanged: TC-Q5 (already complete), TC-Q32 (no QA row, verified sound).

Every addition was verified against the corpus before being written in. Where a QA claim did not
check out it was omitted and is recorded below.

### The largest gaps closed

- **TC-Q11 (396 → 4,051 w)** and **TC-Q9 (374 → 2,514 w)** — the 2002 Ethics Regulations were
  carried only in part. Now complete across all eight chapters: the Appendix 1 Declaration, Ch.3
  consultation duties, Ch.4 duties to other physicians, Ch.5 public-health duties, the full Ch.6
  unethical-acts list including **Reg 6.8's pharmaceutical-industry code and its graded penalty
  matrix**, the complete Ch.7 catalogue 7.1–7.22, and Ch.8's enquiry / removal / six-month
  decision / appeal framework.
- **TC-Q15 (57 → 2,143 w)** — was a bare "not relevant" refusal. Now carries the whole MCI
  Regulations 2000 procedural code plus the current NMC Act position. See the legal finding below.
- **TC-Q21 (247 → 1,783 w)** — "staff requirements" IS Schedule II, the department × designation ×
  intake faculty table. Now carried in full (20 departments × 5 designations × 50/100/150/200/250
  seats) with the TOTAL STRENGTH summary. The extraction was validated by checking that
  per-department figures sum exactly to the published totals (17/27/41/85/25/40 at 100 seats).
- **TC-Q8 (50 → 1,242 w)** — was a pure "question is incomplete" refusal. Now a hybrid: keeps the
  incompleteness point, then answers the probable reading with the five Regulation 5 categories,
  **keeping categories (iii), (iv) and (v) legally distinct** rather than merged.
- **TC-Q17 (235 → 1,684 w)** — GMER-2023's three enumerated goal structures were missing. Now
  carries National Goals (5), **Institutional Goals (11, previously absent entirely)** and Goals for
  the Learner, plus the named curriculum principles (learner-/patient-centric, gender-sensitive,
  outcome-oriented, horizontal and vertical integration, AETCOM, Early Clinical Exposure, Electives,
  Foundation Course, Family Adoption Programme).

### Corrections of substance

- **No "suspension of licence" exists in the 2002 regulations.** Verified by grep: `suspen`,
  `permanent`, `EMRB` and `National Medical Commission` all return **zero hits** in both 2002 files.
  The operative penalty is censure plus "removal altogether or for a specified period, from the
  register" (cl. 8.2); the disciplinary authority under cl. 8.1 is "the Medical Council of India and
  or State Medical Councils". "Suspension 3 months to permanently" belongs to the in-abeyance 2023
  RMP Regulations and has been kept out of TC-Q9 and TC-Q11.
- **The two 2002 files are not interchangeable.** `code-of-medical-ethics-regulations-2002.md` is
  the UNAMENDED text — no Reg 6.8, no penalty matrix, no 08.10.2016 substitution of Reg 1.5, and its
  Ch.8 stops at cl. 8.6 with no appeal provisions. Only `Ethics-Regulations-2002.md` carries them.
  Citations for amended content were moved onto the correct stem.
- **Abeyance now recorded wherever it applies** (TC-Q1, Q7, Q25, Q27): the 150-seat cap and the
  100-MBBS-seats-per-10-lakh-population ratio were kept in abeyance for AY 2025-26 (MARB notice
  19-12-2024) and AY 2026-27 (MARB public notice). The references previously stated the ratio as live.
- **UG-MSR 2023 prescribes no acreage** (TC-Q25). Zero acre/FAR/FSI hits in `18-8-2023`. The
  25/20/10-acre + FAR/FSI scheme belongs to the superseded 1999 MSR-100. An answer quoting 25 acres
  is now markable as wrong.
- **TC-Q6 date attribution corrected again.** Five distinct dates now pinned to the document bearing
  each: 21-12-2025 the MARB notice signed by Dr. M. K. Ramesh (22-12-2025 is the Secretary's
  covering letter — v1.1 credited the notice to the Secretary); 28-01-2026 initial deadline;
  06-01-2026 the Addendum's issue; 07-01-2026 its covering letter, which changes no deadline;
  29-01-2026 the actual extension; 03-02-2026 the final deadline.
- **TC-Q24 scope fixed** — Section 6 reads "undergraduate or postgraduate or super-speciality", so
  the INR 2,50,000 fee applies across all three, not PG only. Fee notice is dated 11.09.2024;
  27-09-2024 is a covering letter.
- **TC-Q29** — the reference had omitted the actual deferral notice. Added.

### The TC-Q15 legal finding

The QA says the officials' "not relevant" answer is wrong because the MCI Regulations 2000 are
"still active". Investigation shows both framings are off:

1. Nothing in the corpus repeals the 2000 Regulations.
2. **NMC Act s.61(2) affirmatively saves them**, but only transitionally: the 1956 Act's provisions
   and the rules and regulations made under it "shall continue to be in force and operate till new
   standards or requirements are specified under this Act." They were made under s.33 of the 1956
   Act and fall inside that saving.
3. **But their institutional machinery is gone.** s.60(1) dissolved the MCI and s.60(3) required its
   Chairman, every Member and every officer to vacate office. The Council, Executive Committee,
   Registrar, Inspectors and Visitors whose procedure they govern no longer exist.

The reference now states this precisely — not repealed, saved only to the limited transitional
extent of s.61(2), with the bodies they regulate dissolved — alongside the operative framework
(s.9, s.13, ss.8/10, s.26, s.16).

### QA claims that did NOT check out, and were omitted

- **"Student-level ragging punishments are in Reg 17"** — false. Reg 17 of `231281` is "Duties and
  responsibilities of Universities". Student punishments are Reg 24, which the reference already
  cited correctly. The genuine institutional-penalty provisions (Reg 18(5), Reg 28(4)) were added
  instead.
- **"Pollution Control Board appears only in the PG standard"** — false. The UG application notice
  for AY 2026-27 requires a "Valid Pollution Control Board Certificate". Only "Municipal
  Corporations/Councils" is genuinely PG-specific.
- **"'building-plan / land-use clearances' appears nowhere in the corpus (a hallucination)"** —
  false. The UG Essentiality Certificate proforma requires an approved building plan, a Completion
  Certificate and permitted non-agricultural land use; the UG application notice requires a land-use
  certificate and zoning plans. Both are genuine UG requirements and are now carried.
- **"NExT stakeholder notice dated 17 February 2024"** — no such notice. 17.02.2024 is the extended
  feedback deadline set by the notice of 8 February 2024. Correct sequence recorded instead.
- **"BoardPubNotice_FMG_merged is a missing TC-Q8 source"** — it concerns compensation for online
  study by foreign medical students. Used in TC-Q4, where it belongs.
- **Repealing and Amending Act 2016 (TC-Q20)** — still no corpus evidence. The only such hit
  anywhere is the *Madras* Repealing and Amending Act 1957. The claim remains out.

### Note for evaluators: reference length and RAGAS scoring

References are now a median 1.3x and mean 2.1x the length of the chatbot answers they will be
scored against, and 23 of 32 are longer than their answer. `answer_correctness` and `context_recall`
both decompose the reference into claims, so a more complete reference mechanically produces lower
scores — a drop against these references means *less coverage of the full legal position*, not
necessarily a worse answer than before. Compare like with like: do not read v1.2 scores against
v1.1 or v1 numbers.
