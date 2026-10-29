# Corpus gaps — what to look for in the next document drop

Updated 29 October 2026, after the 27 October drop. For the NMC chatbot development team.

## Why this list exists

The **UG-MSR Amendment Notification of 23 April 2026** (F. No. CDN-19012/2/2025-Coordination-NMC)
is in force and was **not** in the delivered batch. It deletes the 150-seat ceiling and the
100-seats-per-10-lakh-population ratio from Chapter I of UG-MSR 2023, and replaces the 30-minute
college–hospital travel time with a 10 km limit (15 km for North Eastern Region and Himalayan
States).

Its date falls squarely inside the window the delivered batch claims to cover (1 April –
25 September 2026), so the gap is not a cut-off question. If one in-force amendment from that window
was missed, others may have been.

**This matters for evaluation.** A bot that has not ingested this amendment cannot know the ceiling
is gone. It will answer from the abeyance notices or the base UG-MSR text, cite them correctly, and
be wrong on current law. That is a corpus-completeness defect, not a retrieval defect, and the two
have to be told apart when the scores come in.

## Received

**The 23 April 2026 amendment** was supplied on 23 September as the official gazette extract
(CG-DL-E-28042026-272112, Gazette No. 287, published 27 April 2026). Its three operative paragraphs
match the text the NMC official had provided, and it is now the cited source throughout.

**The 27 October 2026 drop** (168 files; 159 new to our corpus, held in
`source_documents/extracted-text/Drop 2026-10-27/`) closes that gap on the developers' side: it
contains the same gazette extract (`981_20261024161946-gazette-notification-amendment-27-4-26`), so
the bot has had the amendment since 27 October. The drop also brings the notices of July–October
2026 that ground truth v3.9 now reflects — the AY 2027-28 invitation of 8 October, the advertising
guidelines of 6 October, the faculty-eligibility notice of 16 July, the mercy-attempt notice of
15 October, the eligibility-certificate windows of 28 August and 30 September, the seat matrices of
21 and 29 September, the CPIO order of 5 August — plus the full text of the MCI Establishment of
Medical College Regulations, 1999 (39 pages; the earlier copy had no page markers), three annual
reports and the UG/PG curricula.

## New since the drop

| Instrument | Why it matters |
|---|---|
| **Graduate Medical Education (Amendment) Regulations, 2026 — the final notification, if made** | The UGMEB mercy-attempt notice of 15 October 2026 states the overall MBBS limit as ten years including internship and refers to "the amended regulatory provision concerning the permissible number of attempts". The corpus holds only the *draft* of 18 May 2026 (nine → ten years). If the amendment was notified, the bot and the references are both working from a draft. |
| **The Essentiality Certificate in the AY 2027-28 cycle** | Regulation 9(a) of the 2023 Establishment Regulations still requires one, and the draft that would delete it (17 February 2026, re-gazetted 9 July 2026) is unmade; yet MARB's 8 October 2026 invitation lists no Essentiality Certificate among the documents, and asks for a sub-category "viz Trust, Society, Company" although a trust is not an eligible entity under clause 6 as notified. Worth asking MARB whether an amendment was made or the notice runs ahead of the Regulations. |

## Specifically missing

Three instruments the NMC names as **current** in its own current-vs-previous list have never been
located in the corpus, plus one repealing Act the corpus needs in order to answer a question in the approved set:

| Instrument | Why it matters |
|---|---|
| **Amendment Notification under Regulation 10 of the UG-MSR 2023 Guidelines** — the one NMC records as replacing the "Minimum requirement for 50 admissions" standard | Neither the 2 July 2025 amendment (Schedule II note 4) nor the 23 April 2026 amendment covers this. It appears to be a third amendment under Regulation 10. |
| **Graduate Medical Education Regulations (Amendment), 2023** | Listed as the current instrument governing students admitted in excess of sanctioned intake. The only GMER amendment in the corpus is the 2026 *draft*. |
| **Recruitment Rules for the 38 posts sanctioned for NMC** | Listed as replacing the Indian Medical Council Rules, 1957. |
| **Repealing and Amending Act, 2016** (Act 23 of 2016) | Repealed the Indian Medical Degrees Act, 1916 in whole (section 2, Schedule I). The corpus holds the 1916 Act with no repeal note, so a bot answering from the corpus alone will describe a repealed statute as live. The NMC officials' expected answer to TC-Q20 turns on this repeal. Verified against India Code, 30 Sep 2026. |

*Correction (23 Sep): the **Clarification on Recognition of MBBS seats** was previously listed here
as missing. It is in the corpus — UGMEB Public Notice No. U-14021/01/2024-UGMEB Part (2) dated
7 January 2026, in `publicnotice_merged.md` — and was already cited by two ground-truth entries. It
has been removed from this list.*

## Also worth confirming

- **Any other gazette notification or amendment issued since 1 April 2026.** Across the September
  batch and the October drop the only in-force amendment notification is the 23 April 2026 one; the
  rest are *drafts* (7 April, 18 May, 11 August; the Establishment-Regulations draft re-gazetted
  9 July) and public notices. Three annual reports and the curricula arrived in October, but nothing
  else from the Gazette.
- **The revised PGMSR-2023.** NMC's list refers to a version "amended as on 20.02.20…" and elsewhere
  to "modified as on 23.08.2024". The corpus holds one PGMSR file and it is not clear which version
  it is. The version is invisible in the title, so this is easy to get wrong in both directions.
- **The NEET-PG qualifying percentile notification** for the relevant cycle, and any notification
  fixing an intern stipend. Neither is in the corpus; our reference answers currently state,
  correctly, that the Commission does not fix these — worth confirming that is right.

## Claims we could not verify

`input/ground_truth/v3/client_claims_recheck_register.json` holds 66 claims from the client testing
sheet that no corpus document supports. After the 23 April episode these are recorded as
**unverified, not disproved** — several were set aside partly because the source was absent, which
we now know proves nothing. If the NMC officials can supply source texts for any of them, they can
be folded into the ground truth. The largest single item is a claimed 2019 amendment giving a NEET
result three-year validity for eligibility-certificate purposes.

## How to hand over the next batch

The delivered batch arrived as one subdirectory per document, each holding a `.md` and a `.json`
manifest, with pages marked `<!-- page N | lang: xx -->`. That format works and the manifests
(`total_pages` / `pages_extracted` / `missing_pages` / `failed_pages`) are genuinely useful — all 47
documents reported complete extraction and all 563 pages parsed.

Please keep the manifests. If the extraction tool changes and the page-marker style changes with it,
say so, because a marker style we do not recognise causes a **silent** failure: every page lookup
against those files returns nothing rather than raising an error.

We run `python scripts/tools/check_new_documents.py --dir "<batch>"` on each drop, which verifies exactly
that — visibility, pagination, stem collisions and extraction completeness — before anything is
relied on.
