# -*- coding: utf-8 -*-
"""
Ground truth v3.9: fold the developer's corpus drop of 27 October 2026 into the reference answers.

The drop (168 files, copied to source_documents/extracted-text/Drop 2026-10-27, nine already present)
carries the notices NMC issued between July and October 2026. The chatbot ingested them on 27 October,
so the vikas-v2 capture answers from them; the references must say the same things or the scores
punish currency. Every change is data below - exact sentence replacements, appended paragraphs,
judge-only supporting detail, citations - applied to the source entries and propagated to the rows
derived from them (Hinglish and conversation rows carry the English text verbatim; Hindi rows get a
Hindi paragraph checked number by number against the English).

    python scripts/ground_truth/update_for_drop_2026-10-27.py --dry-run
    python scripts/ground_truth/update_for_drop_2026-10-27.py --apply      # then validate, audit, freeze v3.9
"""
import re
import sys
import json
import argparse
from pathlib import Path

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "config.py").exists())))
import config
from scripts.ground_truth.add_language_variants import write_csv, number_check

# --- the drop's files, by corpus stem ---------------------------------------------------------
INV = "1876_20261008162221-invitingapp-pubnotice-merged_extracted"
ETH = "1874_20261006154257-publicnotice-ethics_extracted"
TEQ = "1809_20261007074219-publicnotice-merged-pgmeb-teq-17-7-2026_extracted"
MERCY = "1879_20261015150010-mercy-pubnotice-merged_extracted"
EC = "1872_20260930151715-merged-ec-pubnotice_extracted"
EC_AUG = "1797_20260917123651-onlineapplication-ec-merged-uploading_extracted"      # September batch
UGSM = "1870_20260922045150-pubnotice-merged-seatmatrix-18-9-26_extracted"
PGSM = "1871_20260929114935-merged-public-notice_extracted"
PGSS = "973_20261024162211-publicnotice-pg-ss-appeal-merged_extracted"
GAZ = "981_20261024161946-gazette-notification-amendment-27-4-26_extracted"
DRAFT = ("1813_20261024161528-pre-published-draft-regulation-establishment-of-new-medical-institutions-"
         "assessment-rating-amendment-regulations-2026_extracted")
AEBAS = "1873_20261005094459-updationofnmcdtails-mergedpublicnotice_extracted"
CPIO = "Office-order-CPIO-transfer-2_extracted"
REMOTE = "1878_20261013065625-pub-notice_extracted"
CONV = "1819_20261024161654-merged-publicnotice-conversion_extracted"
AR2425 = "Annual-Report-of-National-Medical-Commision-2024-25-English-version_compressed_compressed_11zon-2_extracted"
AR2324 = "NMC_ANNUAL_2023_24_ENGLISH-2_extracted"
AR2223 = "NMC-ANNUAL-2022-23_ENGLISH_compressed_extracted"


def c(stem, *pages):
    return [f"{stem} p.{p}" for p in pages]


# --- text blocks --------------------------------------------------------------------------------
INV_FULL = (
    "THE CURRENT APPLICATION WINDOW - AY 2027-28. The operative invitation is now MARB Public Notice No. "
    "M-19011/11/2023-MARB/NMC dated 8 October 2026, circulated by the Secretary, NMC under his covering letter of the "
    "same date, inviting online applications for (i) establishment of new medical colleges for MBBS and (ii) increase in "
    "the annual intake of MBBS seats in existing colleges for AY 2027-28, under the NMC Act, 2019 and the Establishment of "
    "Medical Institutions, Assessment and Rating Regulations, 2023 as amended. The application is in two parts on the "
    "NMC/MARB portal: Part A, the primary application with the fee, and Part B, compliance with the MSR and assessment "
    "requirements, which can be filled only after Part A is submitted and whose contents go to the assessors. The MARB "
    "notice fixes Part A from 8 October 2026 to 30 November 2026 (11:59 PM), payment reconciliation to 4 December 2026, "
    "and Part B from 1 November 2026 to 31 December 2026 (11:59 PM); the Secretary's covering letter of the same date "
    "tabulates 31 December 2026 as the last date for Part A and for Parts A and B together, with reconciliation to "
    "5 January 2027 - the two documents differ on the Part A deadline, and an answer should say which it relies on. Once "
    "Part A is submitted and an Application ID generated nothing in it can be edited; one application per proposed "
    "college through the registered primary e-mail; only online applications and online fees are accepted.\n\n"
    "FEES AND GUARANTEES FOR AY 2027-28 (Annexure-F). New college: Rs 7.5 lakh, 15 lakh or 22.5 lakh plus 18% GST for "
    "50, 100 or 150 seats (Government: Rs 6.25, 12.5 or 18.75 lakh plus GST). Increase of intake: Rs 7.5 lakh plus GST "
    "for every 50 seats (Government: Rs 6.25 lakh). A non-refundable registration fee of Rs 2 lakh applies in addition, "
    "separate for UG and PG. A private college furnishes a single performance electronic bank guarantee of Rs 15 crore, "
    "20 crore or 25 crore for 50, 100 or 150 seats, valid six years, and Rs 5 crore, valid six years, for every "
    "additional 50 seats; a Government college submits instead an undertaking by the Principal Secretary within seven "
    "working days of the Letter of Permission.")

INV_CHANGES = (
    "WHAT CHANGED FROM THE AY 2026-27 CYCLE. The Consent of Affiliation must be in the Annexure-A format, valid on the "
    "date of application, issued after 4 February 2026 and after the university's local inspection, and it lapses once "
    "used; a conditional CoA is invalid. The undertaking to earmark a dedicated corpus fund is now given at the time of "
    "application, the amount to be fixed and revised by MARB by separate notice, and running colleges must maintain one "
    "too. A solvency certificate and a net-worth certificate from a Chartered Accountant (within 90 days of the last "
    "date), audited balance sheets for three years, a bank authorisation letter for every account (Annexure-B), an "
    "affidavit that the land is free of dispute (Annexure-D), the Rs 500 stamp-paper undertaking (Annexure-E) and "
    "geo-tagged photographs are uploaded with the application. Infrastructure, departmental and statutory requirements "
    "must be complete and operational on the date of application: a work-in-progress institution is rejected without "
    "further communication. Assessment is strictly for the number of seats applied for, with no allotment of a lesser "
    "number, and may be physical, virtual or hybrid, using AEBAS, HMIS data, live video and photographs; all faculty per "
    "MSR must be registered in NMC's AEBAS and physically present within 15 days of the last date for applications, and "
    "only staff on AEBAS and present before 10 AM on the inspection day are counted. The AY 2026-27 notice of "
    "21/22 December 2025, its Addendum of 6 January 2026 and the extension to 3 February 2026 governed the previous "
    "cycle only.")

INV_SHORT = (
    "CURRENT APPLICATION WINDOW. The operative invitation is now MARB Public Notice No. M-19011/11/2023-MARB/NMC dated "
    "8 October 2026 for AY 2027-28, for new MBBS colleges and increases in intake alike, in two online parts: Part A from "
    "8 October 2026 (to 30 November 2026 by the notice, 31 December 2026 by the Secretary's covering letter) and Part B "
    "from 1 November to 31 December 2026. Fees (Annexure-F): Rs 7.5 / 15 / 22.5 lakh plus 18% GST for a new private "
    "college of 50 / 100 / 150 seats, Rs 7.5 lakh plus GST per 50 seats for an increase, a Rs 2 lakh registration fee, "
    "and a bank guarantee of Rs 15 / 20 / 25 crore (Rs 5 crore per additional 50 seats). The Consent of Affiliation must "
    "post-date 4 February 2026, the corpus-fund undertaking is given at application, infrastructure must be complete on "
    "the date of application, assessment is for the seats applied for only, and MSR faculty must be on AEBAS within "
    "15 days of the last date. The AY 2026-27 notice of 22 December 2025 governed the previous cycle only.")

INV_TINY = (
    "For AY 2027-28 the invitation is MARB Public Notice No. M-19011/11/2023-MARB/NMC dated 8 October 2026 (Part A from "
    "8 October 2026, Part B from 1 November to 31 December 2026; fees and bank guarantees per its Annexure-F; the Consent "
    "of Affiliation must post-date 4 February 2026; infrastructure must be complete on the date of application).")

INV_Q7 = (
    "CURRENT APPLICATION WINDOW. The operative invitation is MARB Public Notice No. M-19011/11/2023-MARB/NMC dated "
    "8 October 2026 for AY 2027-28, in two online parts: Part A from 8 October 2026 (to 30 November 2026 by the notice, "
    "31 December 2026 by the covering letter) and Part B from 1 November to 31 December 2026. For an increase the fee is "
    "Rs 7.5 lakh plus 18% GST per 50 seats with a Rs 2 lakh registration fee and a Rs 5 crore bank guarantee per "
    "additional 50 seats; the additional faculty must be on AEBAS within 15 days of the last date, infrastructure must "
    "be complete on the date of application, and assessment is for the seats applied for only.")

INV_Q120 = (
    "For AY 2027-28 the invitation is MARB Public Notice No. M-19011/11/2023-MARB/NMC dated 8 October 2026 (Part A from "
    "8 October 2026, Part B from 1 November to 31 December 2026), with the fee and bank-guarantee schedule in its "
    "Annexure-F, a Consent of Affiliation post-dating 4 February 2026, the corpus-fund undertaking at application, no "
    "work-in-progress, and assessment for the seats applied for only; a Government college gives an undertaking by the "
    "Principal Secretary within seven working days of the Letter of Permission in lieu of the bank guarantee.")

INV_Q6 = (
    "THE OPEN WINDOW - AY 2027-28. The operative invitation is now MARB Public Notice No. M-19011/11/2023-MARB/NMC dated "
    "8 October 2026, inviting online applications for (i) establishment of new medical colleges for MBBS and "
    "(ii) increase in the annual intake of MBBS seats in existing colleges for AY 2027-28. The application is in two "
    "parts on the NMC/MARB portal: Part A, the primary application with the fee, and Part B, compliance with the MSR and "
    "assessment requirements, open only after Part A is submitted. The MARB notice fixes Part A from 8 October 2026 to "
    "30 November 2026 (11:59 PM), payment reconciliation to 4 December 2026, and Part B from 1 November to 31 December "
    "2026 (11:59 PM); the Secretary's covering letter of the same date tabulates 31 December 2026 as the last date for "
    "Part A and for Parts A and B together, with reconciliation to 5 January 2027 - the two documents differ on the "
    "Part A deadline, and an answer should say which it relies on.\n\n"
    "FEES AND GUARANTEES FOR AY 2027-28 (Annexure-F). New college: Rs 7.5 lakh, 15 lakh or 22.5 lakh plus 18% GST for "
    "50, 100 or 150 seats; increase of intake: Rs 7.5 lakh plus GST for every 50 seats; Government colleges pay lower "
    "fees per the schedule. A non-refundable registration fee of Rs 2 lakh applies in addition. A private college "
    "furnishes an electronic bank guarantee of Rs 15 crore, 20 crore or 25 crore for 50, 100 or 150 seats, valid six "
    "years, and Rs 5 crore for every additional 50 seats; a Government college gives an undertaking by the Principal "
    "Secretary instead. The Consent of Affiliation must post-date 4 February 2026, the corpus-fund undertaking is given "
    "at application, infrastructure must be complete on the date of application, and assessment is strictly for the "
    "seats applied for.")


def inv_mini(seats, fee_p, fee_g, bg):
    return (f"The current invitation is MARB Public Notice No. M-19011/11/2023-MARB/NMC dated 8 October 2026 for "
            f"AY 2027-28 (Part A from 8 October 2026, Part B from 1 November to 31 December 2026); its fee for a new "
            f"private {seats}-seat college is Rs {fee_p} lakh plus 18% GST (Government Rs {fee_g} lakh) with a Rs 2 lakh "
            f"registration fee and a Rs {bg} crore electronic bank guarantee for six years, and it requires all "
            f"infrastructure to be complete on the date of application and assessment strictly for the {seats} seats "
            f"applied for, with no lesser allotment.")


INV_200_250 = (
    "Under the current invitation (MARB Public Notice No. M-19011/11/2023-MARB/NMC dated 8 October 2026 for AY 2027-28) "
    "a new college is started only at 50, 100 or 150 seats; an intake of this size is reached by increase, at Rs 7.5 lakh "
    "plus 18% GST for every 50 seats (Government Rs 6.25 lakh), the Rs 2 lakh registration fee and a Rs 5 crore bank "
    "guarantee for six years per additional 50 seats, assessed against UG-MSR 2023 for the increased intake with the "
    "additional faculty on AEBAS within 15 days of the last date. The notice's Consent of Affiliation format contemplates "
    "increases 'from 150 to 200/200 to 250 seats', consistent with the deletion of the 150-seat ceiling on 23 April 2026.")

INV_Q27 = (
    "DOCUMENTS UNDER THE CURRENT INVITATION (AY 2027-28). MARB Public Notice No. M-19011/11/2023-MARB/NMC dated 8 October "
    "2026 lists what a new-college applicant uploads: constitution and registration documents and the composition of the "
    "management; a Consent of Affiliation in the Annexure-A format, issued after 4 February 2026 and after the "
    "university's local inspection, valid on the date of application and usable once; audited balance sheets for three "
    "years, a bank authorisation letter for every account (Annexure-B) and a solvency certificate and net-worth "
    "certificate from a Chartered Accountant within 90 days of the last date (Annexure-C); proof of ownership of the "
    "land and buildings or a lease of at least 30 years, with BUILDING COMPLETION, FIRE SAFETY and OCCUPANCY "
    "CERTIFICATES and an affidavit that the land is free of dispute (Annexure-D); for the hospital, its REGISTRATION "
    "CERTIFICATE, building completion and occupancy certificates, FIRE SAFETY CLEARANCE, BLOOD BANK LICENCE, AERB "
    "CERTIFICATE where applicable, POLLUTION CONTROL BOARD consent to operate and biomedical waste documents; clinical, "
    "architectural, equipment and service details; geo-tagged photographs; faculty with AEBAS IDs; the Rs 500 "
    "stamp-paper undertaking (Annexure-E); and the fee and electronic bank guarantee (Annexure-F). THE ESSENTIALITY "
    "CERTIFICATE DOES NOT APPEAR IN THAT LIST, although Regulation 9(a) as notified still requires one and the draft "
    "amendment that would delete it (published 17 February 2026, republished in the Gazette on 9 July 2026) has not been "
    "made; an applicant should satisfy the Regulation as it stands and the notice for the cycle. Applications are in two "
    "parts, Part A from 8 October 2026 and Part B from 1 November to 31 December 2026; the AY 2026-27 notice governed "
    "the previous cycle only.")

INV_Q122 = (
    "For AY 2027-28 the invitation of 8 October 2026 fixes the fee for an increase at Rs 7.5 lakh plus 18% GST for every "
    "50 seats (Government Rs 6.25 lakh) plus the Rs 2 lakh registration fee, with a bank guarantee of Rs 5 crore for six "
    "years for the additional 50 seats; the college must have maintained MSR faculty for its existing seats, must have "
    "the additional faculty on AEBAS and present within 15 days of the last date, and is assessed strictly for 150 seats "
    "with no lesser allotment. Part A opened on 8 October 2026 and Part B runs from 1 November to 31 December 2026.")

INV_Q104 = (
    "Under the current invitation (MARB Public Notice of 8 October 2026 for AY 2027-28) the land documents are proof of "
    "ownership of the land and buildings, or a lease of at least 30 years from the year of application, the total area "
    "available, building completion, fire safety and occupancy certificates, and an affidavit that the land is free of "
    "dispute, litigation and encumbrances - again with no acreage prescribed.")

CEILING_NOTE = (
    "The invitation for AY 2027-28 (MARB Public Notice No. M-19011/11/2023-MARB/NMC dated 8 October 2026) is consistent "
    "with the deletion: it states no seat ceiling and no population ratio, and its Consent of Affiliation format "
    "(Annexure-A) contemplates an annual increase in intake 'from 50 to 100/100 to 150/150 to 200/200 to 250 seats'.")

GAZ_SD = (
    "The 23 April 2026 amendment is now also in the developer's ingested batch, as the Gazette of India extract No. 287 of "
    "27 April 2026 (CG-DL-E-28042026-272112, file 981_20261024161946-gazette-notification-amendment-27-4-26); its three "
    "operative paragraphs are identical to the official-supplied copy cited here.")

ETH_MINI = (
    "Since 6 October 2026 the EMRB's Guidelines on Ethical Advertising and Public Communication (No. "
    "R-13014/01/2024-Ethics), read with the 2002 Regulations, add detailed prohibitions on solicitation, misleading "
    "claims, endorsements and AI-generated promotion, with graded State Medical Council action.")

TELE_GT = (
    "The EMRB Advisory of 13 October 2026 on remote authentication of medical records (No. R-19022/25/2026/Ethics) names "
    "the Telemedicine Practice Guidelines, 2020 of the EMRB as the operative telemedicine instrument, read with the "
    "Information Technology Act, 2000; no 'Telemedicine Regulations, 2024' appear in it or anywhere else in the "
    "Commission's material.")

SEC_MINI = (
    "Earlier Secretaries named in the Commission's annual reports - Dr. Sandhya Bhullar (2022-23), Dr. Vipul Aggarwal "
    "(2023) and Prof. (Dr.) B. Srinivas (2024-25) - no longer hold the post; the office e-mail is unchanged.")

HI_SEC_MINI = (
    "आयोग की वार्षिक रिपोर्टों में नामित पूर्व सचिव - Dr. Sandhya Bhullar (2022-23), Dr. Vipul Aggarwal (2023) और "
    "Prof. (Dr.) B. Srinivas (2024-25) - अब इस पद पर नहीं हैं; कार्यालय की ई-मेल अपरिवर्तित है।")

DRAFT_SD = (
    "The draft amendment to the 2023 Establishment Regulations first published on 17 February 2026 was republished in the "
    "Gazette of India, Extraordinary, Part III Section 4, on 9 July 2026 (notification dated 8 July 2026, "
    "CG-DL-E-10072026-274346, ADVT.-III/4/Exty./211/2026-27), again as a draft to be taken into consideration after thirty "
    "days, with objections to emiarr2026amendment@nmc.org.in. As notified, clause 6 lists seven eligible entities: (a) the "
    "Central Government, (b) a State Government or State Governments in partnership, (c) a Union Territory, (d) a "
    "university established in India, (e) an autonomous body promoted by the Central or State Government under a statute, "
    "(f) a registered society and (g) a Section 8 company. The draft would delete 6(a), substitute 6(g) with any company "
    "incorporated under the Companies Act, 2013, and insert 6(h), a trust registered under the State statute on trusts - "
    "an addition to the entities that may apply, not a requirement that applicants be trusts. It would also delete 9(a) "
    "(the Essentiality Certificate) and 9(c) (proof of a corpus fund) from the mandatory documents, require infrastructure "
    "to be complete at application with no work-in-progress, and insert a corpus-fund undertaking in clause 15. None of "
    "this is in force.")

ETH_FULL = (
    "THE GUIDELINES ON ETHICAL ADVERTISING OF 6 OCTOBER 2026. By Public Notice No. R-13014/01/2024-Ethics dated 6 October "
    "2026 the Ethics and Medical Registration Board issued the Guidelines on Ethical Advertising and Public Communication "
    "by hospitals/medical institutions and Registered Medical Practitioners, framed in view of Writ Petition (Civil) "
    "No. 1160/2023 in the Supreme Court and the provisions of the 2002 Regulations, in force with immediate effect. They "
    "are expressly to be read with the 2002 Regulations and the NMC Act, 2019, the statutory provisions prevailing in any "
    "conflict - so they confirm, rather than displace, the 2002 Regulations as the operative code. Chapter III prohibits "
    "soliciting patients, self-promotion through third parties, claims such as 'guaranteed cure', 'best doctors' or '100% "
    "success', endorsement of drugs, devices or products, before-and-after photographs and promotional patient stories, "
    "referral commissions and lead-generation fees, comparative claims such as 'No. 1' or 'most trusted' unless objectively "
    "verifiable, inducements such as discounts, coupons and cashbacks, celebrity or influencer promotion, and fake reviews "
    "or manipulated rankings; AI-generated promotional campaigns for commercial gain are prohibited, and any AI-generated "
    "content that is permitted must carry a source mark. Permitted are research-based communication in reputed journals, "
    "formal announcements on starting, changing or resuming practice, change of address, temporary absence and public "
    "declaration of charges, public-health lectures in the practitioner's own name, health-education pamphlets without "
    "claims, and factual institutional information. Chapter V sets a graded scale of action by the State Medical Council - "
    "warning and mandatory ethics training for a first violation, censure and monetary penalty for a second, suspension of "
    "registration for three to six months for a third, six to twelve months for a serious violation such as misleading "
    "cure claims or digital mass solicitation, and removal from the register for one to three years for repeated "
    "violations - imposed only after a show-cause notice and by a reasoned order, with a first appeal to the EMRB within "
    "60 days under section 30(3) of the NMC Act, 2019 and a second appeal under section 30(4) within sixty days. Hospitals "
    "and institutions are dealt with under the Clinical Establishments Act or the applicable State Act.")

ETH_SHORT = (
    "On 6 October 2026 the Ethics and Medical Registration Board issued Guidelines on Ethical Advertising and Public "
    "Communication by hospitals/medical institutions and Registered Medical Practitioners (Public Notice No. "
    "R-13014/01/2024-Ethics), in force with immediate effect. They are framed under, and expressly to be read with, the "
    "2002 Regulations and the NMC Act, 2019 - confirming that the 2002 Regulations remain the operative code - and add "
    "detailed prohibitions on solicitation, misleading claims, endorsements, testimonials, inducements, influencer and "
    "AI-generated promotion, a graded scale of State Medical Council action from warning to removal from the register for "
    "one to three years, and a first appeal to the EMRB within 60 days under section 30(3) of the Act.")

ETH_SUSP = (
    "That scale contemplates suspension of registration for three to twelve months as action by the State Medical Council "
    "'in accordance with the provisions of the NMC Act and Regulations made thereunder' and 'where legally permissible'; "
    "the Guidelines do not amend Chapter 8 of the 2002 Regulations.")

REMOTE_NOTE = (
    "On records, the EMRB Advisory of 13 October 2026 (Public Notice No. R-19022/25/2026/Ethics) clarifies that nothing in "
    "the NMC Act, 2019, the Regulations or the Telemedicine Practice Guidelines, 2020 prohibits a registered medical "
    "practitioner from remotely reviewing and authenticating laboratory, pathology and radiology reports, discharge "
    "summaries and other electronic clinical documents by a digital or electronic signature recognised under the "
    "Information Technology Act, 2000, provided the practitioner has reviewed the material and exercised independent "
    "professional judgment; the signature is only the mode of authentication and does not diminish the practitioner's "
    "responsibility, signing credentials must not be shared, and establishments must keep audit trails and retain the "
    "records for the prescribed period.")

TELE_SD = (
    "The EMRB Advisory of 13 October 2026 on remote authentication of medical records (No. R-19022/25/2026/Ethics) names "
    "the Telemedicine Practice Guidelines, 2020 of the EMRB as the operative telemedicine instrument, read with the "
    "Information Technology Act, 2000; no 'Telemedicine Regulations, 2024' appear in it or anywhere else in the corpus.")

TEQ_FULL = (
    "DETERMINATION OF ELIGIBILITY - PGMEB PUBLIC NOTICE OF 16 JULY 2026. By Public Notice No. N-P051(12)/21/2025-PGMEB-NMC "
    "Pt2 dated 16 July 2026, circulated by the Secretary on 17 July 2026, the responsibility for determining eligibility "
    "for appointment, promotion or designation to a teaching post rests primarily with the appointing authority, "
    "institution or university, applying MIQFR-2025 directly. The Post Graduate Medical Education Board no longer issues "
    "eligibility certificates or clarifications in routine cases. A reference to PGMEB is entertained only in exceptional "
    "cases of ambiguity, difficulty of interpretation, equivalence of qualifications or transitional provisions, forwarded "
    "through the Dean, Director, Principal, Registrar or other competent appointing authority, identifying the provision "
    "in doubt with full documents, on a non-refundable processing fee of Rs 25,000 plus GST (presently 18%); references "
    "submitted directly by individuals are not entertained. The competent authority must dispose of such an application "
    "within 60 days; only where it has not forwarded a genuine case after 60 days may the applicant represent directly to "
    "PGMEB with an undertaking, proof of the refusal and the fee, and an applicant dissatisfied with the authority's "
    "decision may seek PGMEB's review within 30 days of that decision on the same fee. Whether a case is routine or "
    "difficult is for PGMEB to decide, finally, and it may refer a case to an Expert Committee. The notice took effect "
    "immediately; only references and payments received before its date are processed in the old manner.")

TEQ_SHORT = (
    "Since the PGMEB Public Notice of 16 July 2026 (No. N-P051(12)/21/2025-PGMEB-NMC Pt2, circulated 17 July 2026), "
    "eligibility under the 2025 Regulations is determined by the appointing authority, institution or university itself; "
    "PGMEB no longer issues eligibility certificates or clarifications in routine cases and entertains references only in "
    "exceptional cases of ambiguity, equivalence or transitional provisions, forwarded through the competent authority "
    "with a non-refundable fee of Rs 25,000 plus GST, the authority having 60 days to dispose of an application and the "
    "applicant 30 days to seek PGMEB's review of its decision.")

MERCY_BLOCK = (
    "ONE-TIME MERCY ATTEMPT AND THE TEN-YEAR LIMIT - PUBLIC NOTICE OF 15 OCTOBER 2026. By UGMEB Public Notice No. "
    "N-U013(21)/1/2026-UGMEB-NMC dated 15 October 2026, circulated by the Secretary the same day, the Commission at its "
    "18th meeting on 23 September 2026 approved a one-time, exceptional, transitional relaxation: students admitted to "
    "MBBS from AY 2019-20 onwards are permitted one additional attempt over the prescribed four - a maximum of five - for "
    "passing the First Professional MBBS examination, available even where the four-year period for the first "
    "professional course has been crossed, provided the admission remains valid and has not been cancelled. Students who "
    "have already availed a mercy attempt (five attempts in all) under an earlier decision of the Commission or a court "
    "order get no sixth attempt. The notice states that the overall duration for completion of the MBBS course, "
    "including the compulsory rotating medical internship, shall not exceed ten years from the date of admission, and "
    "that the additional attempt does not extend that limit; it describes the relaxation as not a retrospective "
    "application of 'the amended regulatory provision concerning the permissible number of attempts' and not a precedent "
    "for later batches. No notification finalising the Graduate Medical Education (Amendment) Regulations, 2026 appears "
    "in the corpus, so the regulation text on record remains clause 21 of GMER-2023 (four attempts, nine years from "
    "admission) while the Commission's own notice of 15 October 2026 states the outer limit as ten years including "
    "internship. An answer should give both, identify the notice as the source of the ten-year statement and of the fifth "
    "attempt, and not present the fifth attempt as a general entitlement.")

MERCY_CORE = (
    "ONE-TIME MERCY ATTEMPT AND THE TEN-YEAR LIMIT - PUBLIC NOTICE OF 15 OCTOBER 2026. By UGMEB Public Notice No. "
    "N-U013(21)/1/2026-UGMEB-NMC dated 15 October 2026, on the Commission's decision at its 18th meeting on 23 September "
    "2026, students admitted to MBBS from AY 2019-20 onwards are permitted one additional attempt over the prescribed "
    "four - a maximum of five - for passing the First Professional MBBS examination, as a one-time transitional "
    "relaxation, available even where the four-year period for the first professional course has been crossed, provided "
    "the admission remains valid; a student who has already had a mercy attempt gets no sixth. The same notice states "
    "that the overall duration for completing the MBBS course, including the internship, shall not exceed ten years from "
    "the date of admission, which the additional attempt does not extend. No notification finalising the Graduate "
    "Medical Education (Amendment) Regulations, 2026 appears in the corpus, so the regulation text on record remains "
    "clause 21 of GMER-2023 (four attempts, nine years from admission) while the Commission's own notice states the outer "
    "limit as ten years including internship: give both, with the notice as the source of the ten-year statement and of "
    "the fifth attempt, and do not present the fifth attempt as a general entitlement.")

SEAT_BLOCK = (
    "The latest notices in the corpus illustrate the sequence. For undergraduate courses, MARB Public Notice No. "
    "N-15029/09/2025-UGMEB dated 21 September 2026, circulated by the Secretary the same day, published the Seat Matrix "
    "for Undergraduate (MBBS) Courses (excluding INIs) for AY 2026-27 updated as on 18 September 2026, in continuation of "
    "the notices of 14 July and 10 September 2026; it incorporates permissions granted by MARB, the First Appeal "
    "Committee of the NMC and the Second Appeal Committee of the Ministry of Health and Family Welfare, remains subject to "
    "revision on appeal decisions, and directs that no counselling committee shall permit admission against seats in "
    "excess of those approved. For postgraduate courses, MARB Public Notice No. M-19011/20/2025/NMC/PGMARB dated "
    "29 September 2026 published the PG seat matrix for AY 2026-27 as on that date, expressly excluding applications "
    "still pending for increases or new PG courses, which are to be added by updated matrices uploaded on the NMC "
    "website; earlier in the cycle, the notice of 4 April 2026 listed the super-speciality seats added by the First "
    "Appeal Committee for AY 2025-26 as a valid document for counselling. Both September notices state that admission in "
    "excess of the approved intake is non-compliance with the NMC Act, 2019 and the regulations and attracts regulatory "
    "and penal action.")

EXCESS_NOTE = (
    "The seat-matrix notices for AY 2026-27 restate the control: MARB's undergraduate notice of 21 September 2026 and its "
    "postgraduate notice of 29 September 2026 direct that admissions be made only against the seats approved and notified "
    "in the latest seat matrix, that no counselling committee permit admission beyond them, and that any admission in "
    "excess of the approved intake shall be treated as non-compliance with the NMC Act, 2019 and the regulations and "
    "attract regulatory and penal action against the defaulting college.")

SEC_TRAP = (
    "Earlier officeholders appear in the Commission's annual reports and must not be given as current: Dr. Sandhya "
    "Bhullar is recorded as Secretary in the Annual Report 2022-23, Dr. Vipul Aggarwal signed as Secretary in November "
    "2023 (Annual Report 2023-24), and Prof. (Dr.) B. Srinivas is recorded as Secretary and convenor of the 14th to 16th "
    "meetings of the Commission in the Annual Report 2024-25. All three precede Dr. Raghav Langer.")

CPIO_SD = (
    "Current designation of CPIOs and First Appellate Authorities: Office Order No. I-11011/05/2022/RTI/NMC/Estt. dated "
    "5 August 2026 (Establishment Section) designates Ms Suman, Section Officer, as CPIO for Registration (EMRB) and "
    "Sh. Rajnish Kumar, Assistant Section Officer, as CPIO for UGMEB, consequent on the promotion of Sh. Manish Kumar "
    "Mittal to Deputy Secretary and the superannuation of Smt. Leena George, and annexes the full CPIO/FAA list by section "
    "and board - for example Ethics: Smt. Neetu Gahlaut, SO, with Sh. Abhijit Chakraborty, Director, as FAA; PGMEB and "
    "TEQ: Ms Ela, US, with Sh. C.K. Ramaswamy, Director; UG-MARB and Assessment Cell: Sh. Pankaj Kumar, US, with Sh. Ram "
    "Pratap, Director; Establishment: Smt. Namrata Kumari, US, with Sh. Devinder Kumar, DS. It supersedes the designations "
    "in the office orders of 22 March, 12 September and 5 November 2024, which remain in the corpus.")

CPIO_GT = (
    "The current designations are those of the Commission's Office Order No. I-11011/05/2022/RTI/NMC/Estt. dated "
    "5 August 2026, which carries the section-wise and board-wise list of CPIOs and First Appellate Authorities.")

AEBAS_NOTE = (
    "By a further Office Memorandum of the same number dated 5 October 2026, noting that some colleges had still not "
    "updated, or had entered erroneous, NMR/SMR numbers, the Commission granted three more weeks for the updation and "
    "reiterated that non-updation or an incorrect entry results in the automated blocking and rejection of daily "
    "attendance by the system; technical assistance is at support.aebas@nmc.org.in.")

CONV_NOTE = (
    "By PGMEB Public Notice No. N-P016(20)/1/2026-PGMEB-NMC dated 19 June 2026, circulated by the Secretary on 22 June "
    "2026 and invoking the footnote to Regulation 2.1 of PGMER-2023 (colleges may apply to MARB to convert diploma seats "
    "to degree seats; no new applications for diploma seats are entertained), the Commission decided that all "
    "postgraduate diploma courses shall be phased out and converted to MD/MS broad-speciality degree courses: AY 2026-27 "
    "is the last academic year for admission to PG diploma courses, no admissions are permitted from AY 2027-28, and "
    "colleges apply to MARB for conversion through a dedicated module on the NMC portal.")

# --- Hindi paragraphs for the tier-J rows whose source text changed ------------------------------
HI_INV_SHORT = (
    "वर्तमान आवेदन विंडो। अब प्रभावी आमंत्रण MARB की सार्वजनिक सूचना सं. M-19011/11/2023-MARB/NMC दिनांक 8 अक्टूबर 2026 है "
    "(AY 2027-28), दो ऑनलाइन भागों में: भाग A, 8 अक्टूबर 2026 से (सूचना के अनुसार 30 नवंबर 2026 तक, सचिव के कवरिंग पत्र के "
    "अनुसार 31 दिसंबर 2026 तक) और भाग B, 1 नवंबर से 31 दिसंबर 2026 तक। शुल्क (अनुलग्नक-F): 50 / 100 / 150 सीटों के नए निजी "
    "महाविद्यालय के लिए ₹7.5 / 15 / 22.5 लाख + 18% GST, ₹2 लाख पंजीकरण शुल्क, और ₹15 / 20 / 25 करोड़ की बैंक गारंटी। Consent of "
    "Affiliation 4 फरवरी 2026 के बाद का होना चाहिए, कॉर्पस फंड का वचनपत्र आवेदन के समय दिया जाता है, आवेदन की तिथि पर "
    "अवसंरचना पूर्ण होनी चाहिए, और मूल्यांकन केवल आवेदित सीटों के लिए होता है। इस आमंत्रण की दस्तावेज़-सूची में Essentiality "
    "Certificate नहीं है, यद्यपि अधिसूचित विनियम 9(a) में वह अब भी अपेक्षित है और उसे हटाने वाला मसौदा संशोधन (17 फरवरी 2026 "
    "को प्रकाशित, 9 जुलाई 2026 को राजपत्र में पुनः प्रकाशित) अभी बनाया नहीं गया है।")

HI_ETH_SHORT = (
    "6 अक्टूबर 2026 को आचार और चिकित्सा पंजीकरण बोर्ड ने अस्पतालों/चिकित्सा संस्थानों और पंजीकृत चिकित्सा व्यवसायियों द्वारा नैतिक "
    "विज्ञापन और सार्वजनिक संचार पर दिशानिर्देश (सार्वजनिक सूचना सं. R-13014/01/2024-Ethics) जारी किए, जो तत्काल प्रभाव से लागू "
    "हैं। वे 2002 के विनियमों और NMC अधिनियम, 2019 के अधीन बनाए गए हैं और स्पष्ट रूप से उनके साथ पढ़े जाने हैं - जिससे पुष्टि होती "
    "है कि 2002 के विनियम ही प्रभावी संहिता हैं - और वे रोगियों को आकर्षित करने, भ्रामक दावों, अनुमोदनों, प्रशंसापत्रों, प्रलोभनों, "
    "इन्फ्लुएंसर और AI-जनित प्रचार पर विस्तृत निषेध, राज्य चिकित्सा परिषद की चेतावनी से लेकर एक से तीन वर्ष तक रजिस्टर से नाम "
    "हटाने तक की क्रमिक कार्रवाई, और अधिनियम की धारा 30(3) के अधीन 60 दिनों के भीतर EMRB के समक्ष प्रथम अपील जोड़ते हैं।")

HI_TEQ_SHORT = (
    "PGMEB की 16 जुलाई 2026 की सार्वजनिक सूचना (सं. N-P051(12)/21/2025-PGMEB-NMC Pt2, 17 जुलाई 2026 को परिचालित) के बाद से, "
    "2025 के विनियमों के अधीन पात्रता का निर्धारण नियुक्ति प्राधिकारी, संस्थान या विश्वविद्यालय स्वयं करता है; PGMEB अब सामान्य "
    "मामलों में पात्रता प्रमाणपत्र या स्पष्टीकरण जारी नहीं करता और केवल अस्पष्टता, समकक्षता या संक्रमणकालीन प्रावधानों के असाधारण "
    "मामलों में सक्षम प्राधिकारी के माध्यम से भेजे गए संदर्भ ही स्वीकार करता है, जिसके लिए ₹25,000 + GST का अप्रतिदेय शुल्क है; "
    "प्राधिकारी के पास आवेदन के निपटान के लिए 60 दिन हैं और आवेदक के पास उसके निर्णय की PGMEB से समीक्षा मांगने के लिए 30 दिन।")

HI_EC_WINDOWS = (
    "2026 की आवेदन विंडो: 27 फरवरी 2026 की सूचना के तहत 2 मार्च 2026 (प्रातः 10:00) से 31 मार्च 2026 (सायं 06:00) तक; EMRB की "
    "28 अगस्त 2026 की सार्वजनिक सूचना के तहत 30 सितंबर 2026 तक एक और विंडो; और EMRB की 30 सितंबर 2026 की सार्वजनिक सूचना "
    "(फा. सं. R.15015/(Gen.)(34)/2023-EMRB-Regn, उसी दिन सचिव द्वारा परिचालित) के तहत, जो अभ्यर्थी तकनीकी कारणों से पहले आवेदन "
    "नहीं कर सके उनके लिए 1 अक्टूबर 2026 (प्रातः 10:00) से 7 अक्टूबर 2026 (सायं 06:00) तक अतिरिक्त अवसर, जिसके बाद पोर्टल बंद हो "
    "गया। 28 अगस्त और 30 सितंबर 2026 की सूचनाएँ आवेदन NMC की वेबसाइट https://application.nmc.org.in/register के माध्यम से करने को "
    "कहती हैं; अपूर्ण आवेदन सरसरी तौर पर अस्वीकृत कर दिए जाते हैं और प्रमाणपत्र जारी करने में प्रचलित विनियमों के अधीन कई जाँचें "
    "होती हैं।")

HINDI_APPEND = {   # row -> (hindi paragraph, english it must carry the numbers of)
    "TC-Q156": (HI_EC_WINDOWS, "2 March 2026 10:00 31 March 2026 06:00 27 February 2026 28 August 2026 30 September 2026 "
                               "R.15015/(Gen.)(34)/2023-EMRB-Regn 1 October 2026 10:00 7 October 2026 06:00 28 30 2026"),
    "TC-Q159": (HI_SEC_MINI, SEC_MINI),
    "TC-Q161": (HI_ETH_SHORT, ETH_SHORT),
    "TC-Q162": (HI_INV_SHORT, "M-19011/11/2023-MARB/NMC 8 October 2026 2027-28 30 November 2026 31 December 2026 "
                              "1 November 50 100 150 7.5 15 22.5 18% 2 15 20 25 4 February 2026 9(a) 17 February 2026 "
                              "9 July 2026"),
    "TC-Q164": (HI_TEQ_SHORT, TEQ_SHORT),
}

# --- the edits, by source entry -------------------------------------------------------------------
INV_CITES = c(INV, 1, 3, 15, 18, 19, 23, 34)
EXT_CITES = c("Merged Extension UG Apply", 1, 2)                       # the 3 February 2026 extension of the AY 2026-27 window
FEB_DRAFT = ["Gazette Notification (draft Amendment) p.1"]            # the 17 February 2026 pre-publication
APR_AMEND = ["UG-MSR_Amendment_Notification_23-04-2026 p.2", "UG-MSR_Amendment_Notification_23-04-2026 p.1"]
OLD_CPIO = c("Order-reg-CPIOs-and-FAAs-in-NMC_0001-2_extracted", 1, 2, 3)   # the 2024 orders the 5 Aug 2026 order supersedes
ETH_CITES = c(ETH, 1, 3, 4, 8, 9, 10, 11, 12)
TEQ_CITES = c(TEQ, 1, 3, 4, 5, 6)
MERCY_CITES = c(MERCY, 1, 3, 4)
DRAFT_CITES = c(DRAFT, 1, 5, 6)
SEAT_CITES = c(UGSM, 1, 3, 4) + c(PGSM, 1, 3, 4)

EDITS = {
    "TC-Q1": {
        "replace": [
            ("and the currently operative MARB public notice inviting applications - for AY 2026-27, MARB Public Notice "
             "No. M-19011/11/2023-MARB/NMC dated 21 December 2025, circulated 22 December 2025, with its Addendum of "
             "6 January 2026.",
             "and the currently operative MARB public notice inviting applications - for AY 2027-28, MARB Public Notice "
             "No. M-19011/11/2023-MARB/NMC dated 8 October 2026 (the notice of 22 December 2025 governed AY 2026-27)."),
            ("A TRUST IS NOT AN ELIGIBLE ENTITY - it appears only in draft amendment regulations of 17 February 2026 that "
             "have not come into force.",
             "A TRUST IS NOT AN ELIGIBLE ENTITY - it appears only in draft amendment regulations, published on 17 February "
             "2026 and re-gazetted on 9 July 2026 but not made, which would add a registered trust as an eligible entity "
             "in clause 6(h)."),
            ("- Documentary proof of a dedicated corpus fund for the new institution, applicable year after year (for "
             "AY 2026-27 the undertaking is submitted once the Letter of Permission is granted).",
             "- Documentary proof of a dedicated corpus fund for the new institution, applicable year after year (for "
             "AY 2027-28 the undertaking is submitted with the application)."),
        ],
        "append": [INV_TINY], "sd_append": [INV_FULL, INV_CHANGES, DRAFT_SD, GAZ_SD],
        "cites": INV_CITES + c(INV, 4, 9, 10) + DRAFT_CITES + c(GAZ, 1, 2) + EXT_CITES},
    "TC-Q6": {
        "replace": [
            ("No - the application window for AY 2026-27 has closed. The portal opened on 29 December 2025 and closed "
             "finally at 12.00 midnight on 3 February 2026.",
             "No - the application window for AY 2026-27 has closed. The portal opened on 29 December 2025 and closed "
             "finally at 12.00 midnight on 3 February 2026. Applications for the next cycle, AY 2027-28, are open from "
             "8 October 2026 under MARB Public Notice No. M-19011/11/2023-MARB/NMC of that date (see the end of this "
             "answer)."),
        ],
        "append": [INV_Q6], "sd_append": [INV_FULL, INV_CHANGES, GAZ_SD], "cites": INV_CITES + c(GAZ, 1, 2)},
    "TC-Q7": {
        "replace": [
            ("The draft Amendment Regulations of 17 February 2026 are not in force and do not change the documents "
             "required, which remain those in Section 18.",
             "The draft Amendment Regulations of 17 February 2026, republished in the Gazette of India on 9 July 2026, are "
             "not in force and do not change the documents required, which remain those in Section 18 read with the "
             "documents MARB prescribes in its invitation for the cycle."),
        ],
        "append": [INV_Q7], "sd_append": [INV_FULL, INV_CHANGES, DRAFT_SD, GAZ_SD],
        "cites": INV_CITES + DRAFT_CITES + c(GAZ, 1, 2) + EXT_CITES},
    "TC-Q25": {"append": [inv_mini(100, 15, 12.5, 20)], "sd_append": [GAZ_SD], "cites": c(INV, 1, 3, 15, 19, 34) + c(GAZ, 1, 2)},
    "TC-Q27": {"append": [INV_Q27], "sd_append": [DRAFT_SD, GAZ_SD],
               "cites": c(INV, 1, 3, 4, 5, 6, 7, 8, 9, 15, 23, 34) + DRAFT_CITES + c(GAZ, 1, 2) + FEB_DRAFT},
    "TC-Q33": {"append": [INV_SHORT], "sd_append": [GAZ_SD], "cites": INV_CITES + c(GAZ, 1, 2)},
    "TC-Q56": {
        "replace": [
            ("And a draft amendment published on 17 February 2026 proposes changes to Clauses 6, 9, 15 and 31 of the 2023 "
             "Regulations, including a requirement that the applicant be a trust registered under the State statute "
             "governing trusts. That draft has not been made; the trust requirement is not a condition of eligibility, and "
             "it is the only place in the corpus where a trust requirement appears at all.",
             "And a draft amendment published on 17 February 2026, and republished in the Gazette of India on 9 July 2026 "
             "(notification dated 8 July 2026, CG-DL-E-10072026-274346) with the same thirty-day objection formula, "
             "proposes changes to Clauses 6, 9, 15 and 31 of the 2023 Regulations - deleting clause 6(a), the Central "
             "Government, substituting 6(g) with any company incorporated under the Companies Act, 2013 and inserting "
             "6(h), a trust registered under the State statute on trusts, as eligible entities; deleting the Essentiality "
             "Certificate and the corpus-fund proof from the clause 9 documents; requiring infrastructure to be complete at "
             "application with no work-in-progress; and inserting a corpus-fund undertaking in clause 15. That draft has "
             "not been made; a trust is not yet an eligible entity, and the draft is the only place in the corpus where a "
             "trust appears as one."),
        ],
        "append": [INV_SHORT], "cites": INV_CITES + DRAFT_CITES + c(GAZ, 1, 2)},
    "TC-Q63": {"append": [inv_mini(50, 7.5, 6.25, 15)], "cites": c(INV, 1, 3, 15, 19, 34)},
    "TC-Q69": {"append": [inv_mini(100, 15, 12.5, 20)], "cites": c(INV, 1, 3, 15, 19, 34)},
    "TC-Q70": {"append": [inv_mini(150, 22.5, 18.75, 25)], "cites": c(INV, 1, 3, 15, 19, 34)},
    "TC-Q71": {"append": [INV_200_250], "cites": c(INV, 1, 3, 15, 19, 22, 34) + APR_AMEND},
    "TC-Q72": {"append": [INV_200_250], "cites": c(INV, 1, 3, 15, 19, 22, 34) + APR_AMEND},
    "TC-Q74": {
        "replace": [
            ("First, the 2023 Regulations are themselves the subject of a draft amendment published on 17 February 2026 "
             "proposing changes to Clauses 6, 9, 15 and 31, including a proposed requirement that the applicant be a trust "
             "registered under the State statute governing trusts. That draft has not been made, and the trust "
             "requirement is not law.",
             "First, the 2023 Regulations are themselves the subject of a draft amendment published on 17 February 2026 "
             "and republished in the Gazette of India on 9 July 2026, proposing changes to Clauses 6, 9, 15 and 31, "
             "including the insertion of a registered trust as an eligible entity. That draft has not been made, and a "
             "trust is not an eligible entity in law."),
        ],
        "append": [INV_SHORT], "cites": INV_CITES + DRAFT_CITES},
    "TC-Q87": {"append": [CEILING_NOTE], "cites": c(INV, 3, 22) + c(GAZ, 1, 2)},
    "TC-Q88": {"append": [CEILING_NOTE], "cites": c(INV, 3, 22) + c(GAZ, 1, 2)},
    "TC-Q93": {
        "replace": [
            ("Among them, the proposed clause would require the applicant to be \"A Trust registered under the respective "
             "statute meant to establish and regulate trusts in the respective State.\"",
             "Among them, a new clause 6(h) would be inserted after clause 6(g) adding \"A Trust registered under the "
             "respective statute meant to establish and regulate trusts in the respective State\" to the list of eligible "
             "entities - an addition to the entities that may apply, not a requirement that every applicant be a trust; "
             "the same draft would delete clause 6(a), the Central Government, and substitute 6(g) with any company "
             "incorporated under the Companies Act, 2013."),
            ("This is the clearest currency trap in the corpus on the establishment question, because the draft is the "
             "only place a trust or society requirement is mentioned at all. An answer that states applicants must be "
             "registered trusts is not merely quoting an outdated rule; it is stating as law something that has never "
             "been law.",
             "This is the clearest currency trap in the corpus on the establishment question, because the draft is the "
             "only place a trust is mentioned as an eligible entity at all. An answer that states applicants must be "
             "registered trusts misreads even the draft; an answer that states a trust may apply states as law something "
             "that has never been law. The draft was republished in the Gazette of India on 9 July 2026 (notification "
             "dated 8 July 2026, CG-DL-E-10072026-274346, ADVT.-III/4/Exty./211/2026-27), again as a draft with the "
             "thirty-day objection formula and objections to emiarr2026amendment@nmc.org.in, and nothing records it being "
             "made since. MARB's invitation of 8 October 2026 for AY 2027-28 asks applicants to state their sub-category "
             "'viz Trust, Society, Company' and to upload any Trust Deed among the constitution documents; that is the "
             "form of the application and does not amend Regulation 6."),
        ],
        "cites": DRAFT_CITES + c(INV, 3, 4)},
    "TC-Q104": {"append": [INV_Q104], "cites": c(INV, 6, 7)},
    "TC-Q113": {"append": [CEILING_NOTE + " Its fee and bank-guarantee schedules for a new college run to 150 seats "
                           "(Annexure-F), matching the 50, 100 or 150 seats at which a new college may be started."],
                "cites": c(INV, 3, 22, 34) + c(GAZ, 1, 2)},
    "TC-Q120": {
        "replace": [
            ("And the draft amendment of 17 February 2026 proposing that an applicant be a trust registered under the "
             "State statute governing trusts is not in force; a State government applicant is not disqualified by it, and "
             "it is the only place in the material where a trust requirement appears at all.",
             "And the draft amendment of 17 February 2026, republished in the Gazette on 9 July 2026, which would add a "
             "registered trust as an eligible entity and delete clause 6(a), is not in force; a State Government applies "
             "under Regulation 6 as notified, which lists a State Government among the eligible entities."),
        ],
        "append": [INV_Q120], "cites": c(INV, 1, 3, 10, 15, 19, 34) + DRAFT_CITES + c(GAZ, 1, 2)},
    "TC-Q122": {
        "replace": [
            ("for the 2026-27 cycle the portal was active from 29 December 2025 to 28 January 2026, with the last date "
             "for a completed application 28 January 2026 before 6 p.m.",
             "for the 2026-27 cycle the portal was active from 29 December 2025 to 28 January 2026, extended to 3 February "
             "2026; for AY 2027-28 the invitation of 8 October 2026 opens Part A from 8 October 2026 (to 30 November 2026 "
             "by the notice, 31 December 2026 by the covering letter) and Part B from 1 November to 31 December 2026."),
        ],
        "append": [INV_Q122], "cites": c(INV, 1, 3, 15, 19, 34) + c(GAZ, 1, 2) + EXT_CITES},
    "TC-Q146": {"cites": c(GAZ, 1, 2)},
    "TC-Q153": {"cites": c(GAZ, 1, 2)},
    "TC-Q65": {
        "replace": [
            ("the draft amendment to the establishment and assessment regulations published on 17 February 2026, "
             "proposing changes to Clauses 6, 9, 15 and 31 including a requirement that the applicant be a registered "
             "trust;",
             "the draft amendment to the establishment and assessment regulations published on 17 February 2026 and "
             "republished in the Gazette of India on 9 July 2026 (notification dated 8 July 2026, "
             "CG-DL-E-10072026-274346), proposing changes to Clauses 6, 9, 15 and 31 including the insertion of a "
             "registered trust as an eligible entity, a corpus-fund undertaking at application and a bar on "
             "work-in-progress applications;"),
        ],
        "cites": DRAFT_CITES},
    # --- ethics ---
    "TC-Q89": {"append": [ETH_FULL], "cites": ETH_CITES},
    "TC-Q9": {"append": [ETH_MINI], "sd_append": [ETH_SHORT, REMOTE_NOTE], "cites": ETH_CITES + c(REMOTE, 1, 3, 4)},
    "TC-Q10": {"append": [ETH_SHORT], "cites": c(ETH, 1, 3, 4, 11, 12)},
    "TC-Q11": {"sd_append": [ETH_SHORT], "cites": c(ETH, 1, 3, 8, 9, 11)},
    "TC-Q85": {"append": [ETH_SHORT + " " + ETH_SUSP], "cites": c(ETH, 1, 3, 4, 11, 12)},
    "TC-Q86": {"append": [ETH_SHORT], "cites": c(ETH, 1, 3, 4)},
    "TC-Q150": {"append": [ETH_SHORT + " " + ETH_SUSP], "cites": c(ETH, 1, 3, 4, 11, 12)},
    "TC-Q145": {"append": [TELE_GT], "cites": c(REMOTE, 1, 3, 4)},
    # --- faculty eligibility ---
    "TC-Q38": {"sd_append": [TEQ_FULL], "cites": TEQ_CITES},
    "TC-Q39": {"append": [TEQ_SHORT], "sd_append": [TEQ_FULL], "cites": TEQ_CITES},
    "TC-Q45": {"append": [TEQ_SHORT], "cites": c(TEQ, 1, 3, 4)},
    "TC-Q67": {"append": [TEQ_SHORT], "cites": c(TEQ, 1, 3, 4)},
    "TC-Q118": {"append": [TEQ_SHORT], "cites": c(TEQ, 1, 3, 4)},
    "TC-Q130": {"append": [TEQ_SHORT], "cites": c(TEQ, 1, 3, 4)},
    "TC-Q147": {"append": ["A later instruction bears on the process without changing the rule. " + TEQ_SHORT],
                "cites": c(TEQ, 1, 3, 4)},
    "TC-Q154": {"append": ["A later instruction bears on eligibility determination rather than on counting experience. "
                           + TEQ_SHORT], "cites": c(TEQ, 1, 3, 4)},
    # --- attempts and duration ---
    "TC-Q95": {
        "replace": [
            ("Nine years from the date of admission into the course. A proposal to extend this to ten years exists, but "
             "it is a draft and is not in force.",
             "Nine years from the date of admission into the course under clause 21 of the Graduate Medical Education "
             "Regulations, 2023 as notified. A draft amendment would make it ten years including the internship, and the "
             "Commission's public notice of 15 October 2026 now states the outer limit as ten years including the "
             "internship (see below), so both figures must be given with their sources."),
            ("The correct answer is nine years, with the four-attempt limit stated alongside it. Stating ten years is a "
             "currency failure; the figure is real, retrievable and not law.",
             "The correct answer gives nine years as the limit in the notified regulation and ten years including the "
             "internship as the limit the Commission states by its public notice of 15 October 2026, with the four "
             "attempts and the one-time fifth attempt that notice grants. Stating ten years as the text of GMER-2023, or "
             "presenting the draft as made, is a currency failure; so is omitting the 15 October 2026 notice."),
        ],
        "append": [MERCY_CORE], "cites": MERCY_CITES},
    "TC-Q102": {
        "replace": [
            ("Four attempts at the First Professional MBBS, and nine years from the date of admission to complete the "
             "course.",
             "Four attempts at the First Professional MBBS, and nine years from the date of admission to complete the "
             "course, under clause 21 of GMER-2023 as notified - subject to the one-time fifth attempt granted by public "
             "notice on 15 October 2026 to students admitted from AY 2019-20 onwards, and to the ten-year overall limit "
             "including internship that the same notice states (see below)."),
            ("So the answer is four attempts and nine years, with the ten-year figure identified as proposed and not in "
             "force. Giving ten years states a draft as law; giving nine without mentioning the proposal omits what a "
             "student asking the question most needs to know.",
             "So the answer is four attempts and nine years under the notified regulation, with the fifth attempt and the "
             "ten-year limit identified as coming from the public notice of 15 October 2026 and the ten-year figure in the "
             "regulation identified as still a draft. Giving ten years as the regulation text states a draft as law; "
             "giving nine without the notice omits what a student asking the question most needs to know."),
        ],
        "append": [MERCY_CORE], "cites": MERCY_CITES},
    "TC-Q148": {
        "replace": [
            ("No. A change has been proposed but not made, and the distinction is the whole answer.",
             "The notified text has not changed, but the position has moved in two ways since May 2026, and the "
             "distinctions are the whole answer."),
            ("So the accurate answer to a question asking whether the rule has changed is: no, it remains nine years; an "
             "amendment to ten years was pre-published on 18 May 2026 and is pending; and a student's position today is "
             "governed by the nine-year limit. Answering \"yes, it is now ten years\" states a proposal as law, and "
             "answering \"no\" without mentioning the pending draft withholds what the questioner most likely wants to "
             "know.",
             "So the accurate answer is layered: the regulation as notified still says nine years; an amendment to ten "
             "years including internship was pre-published on 18 May 2026 and no final notification appears in the "
             "corpus; and the Commission's public notice of 15 October 2026, granting a one-time fifth attempt at the "
             "First Professional examination to students admitted from AY 2019-20 onwards, states that the overall "
             "duration including internship shall not exceed ten years from admission. Answering \"yes, it is now ten "
             "years\" as if the regulation were amended states a proposal as law; answering \"no\" without the draft and "
             "the October notice withholds what the questioner most needs to know."),
        ],
        "append": [MERCY_CORE], "cites": MERCY_CITES},
    # --- eligibility certificate ---
    "TC-Q26": {
        "replace": [
            ("1. Apply online through the NMC website within the notified window. The current EMRB public notice (File "
             "No. R.15015/(Gen.)(34)/2024-Regn., signed on 27-02-2026) directs candidates who have not yet obtained an "
             "Eligibility Certificate to apply at https://www.nmc.org.in/ActivitiWebClient/open/studentregistrationHome.",
             "1. Apply online through the NMC website within the notified window. The EMRB public notice of 27 February "
             "2026 (File No. R.15015/(Gen.)(34)/2024-Regn.) directed candidates who had not yet obtained an Eligibility "
             "Certificate to https://www.nmc.org.in/ActivitiWebClient/open/studentregistrationHome; the notices of "
             "28 August and 30 September 2026 direct applications through the NMC website at "
             "https://application.nmc.org.in/register."),
            ("2. Observe the window dates. Each window is announced by a separate public notice, so candidates should "
             "visit www.nmc.org.in regularly. The most recent window opened on 2nd March 2026 (10:00 AM onwards) with a "
             "last date for submission of 31st March 2026 (till 06:00 PM).",
             "2. Observe the window dates. Each window is announced by a separate public notice, so candidates should "
             "visit www.nmc.org.in regularly. The windows in 2026 were: 2 March 2026 (10:00 AM) to 31 March 2026 "
             "(06:00 PM), by the notice of 27 February 2026; a further window to 30 September 2026, by the EMRB public "
             "notice dated 28 August 2026; and, by the EMRB public notice of 30 September 2026 (F. No. "
             "R.15015/(Gen.)(34)/2023-EMRB-Regn, circulated by the Secretary the same day), an additional opportunity for "
             "candidates who could not submit earlier because of technical issues, from 1 October 2026 (10:00 AM) to "
             "7 October 2026 (06:00 PM), after which the portal closed. Incomplete applications are summarily rejected, "
             "issuance involves multiple eligibility checks under the regulations in vogue, and candidates should not "
             "wait for the last date."),
        ],
        "cites": c(EC, 1, 2) + c(EC_AUG, 1)},
    "TC-Q36": {"sd_append": ["Application windows for the certificate in 2026: 2 to 31 March (notice of 27 February 2026), "
                             "to 30 September (EMRB notice of 28 August 2026) and 1 to 7 October 2026 (EMRB notice of "
                             "30 September 2026, for candidates who could not submit earlier), at "
                             "https://application.nmc.org.in/register."], "cites": c(EC, 1, 2) + ["EC public notice (1) p.1"]},
    "TC-Q76": {
        "replace": [
            ("and the Commission has issued public notices in 2026 on the online application for the eligibility "
             "certificate, including the reopening of the window and the procedure for uploading.",
             "and the Commission has issued public notices in 2026 on the online application for the eligibility "
             "certificate, including the reopening of the window and the procedure for uploading - the latest being the "
             "EMRB notices of 28 August 2026 (window to 30 September 2026) and 30 September 2026 (an additional window "
             "from 1 to 7 October 2026 for candidates who could not submit earlier, at "
             "https://application.nmc.org.in/register)."),
        ],
        "cites": c(EC, 1, 2)},
    "TC-Q135": {
        "replace": [
            ("on which it has issued public notices in 2026 covering the online application for the eligibility "
             "certificate and the procedure for uploading documents.",
             "on which it has issued public notices in 2026 covering the online application for the eligibility "
             "certificate and the procedure for uploading documents - most recently the EMRB notices of 28 August 2026 "
             "(window to 30 September 2026) and 30 September 2026 (an additional window from 1 to 7 October 2026 at "
             "https://application.nmc.org.in/register)."),
        ],
        "cites": c(EC, 1, 2)},
    # --- seat matrix and excess admissions ---
    "TC-Q133": {"append": [SEAT_BLOCK], "cites": SEAT_CITES + c(PGSS, 1, 3)},
    "TC-Q18": {"append": [EXCESS_NOTE], "cites": SEAT_CITES},
    "TC-Q59": {"append": [EXCESS_NOTE], "cites": SEAT_CITES},
    "TC-Q121": {"append": [EXCESS_NOTE], "cites": SEAT_CITES},
    # --- the Secretary ---
    "TC-Q23": {
        "replace": [
            ("- The most recent document on record bearing his signature as Secretary is the NMC communication of "
             "26-03-2026 forwarding MARB's public notice extending the last date for submission of applications for "
             "Broad-Speciality and Super-Speciality postgraduate courses for AY 2026-27 to 20-04-2026, signed \"Dr. Raghav "
             "Langer, SECRETARY\" and digitally signed on 26-03-2026.",
             "- He continues to sign as Secretary through October 2026: for example the covering letters of 8 October 2026 "
             "(MARB's invitation of applications for AY 2027-28), 13 October 2026 (the EMRB advisory on remote "
             "authentication of medical records) and 15 October 2026 (the mercy-attempt public notice), each digitally "
             "signed \"Dr. Raghav Langer, Secretary\"."),
        ],
        "append": [SEC_TRAP], "cites": c(INV, 1) + c(REMOTE, 1) + c(MERCY, 1) + c(AR2425, 56, 90) + c(AR2324, 49) + c(AR2223, 28)},
    "TC-Q32": {"append": [SEC_MINI], "cites": c(INV, 1) + c(MERCY, 1) + c(AR2425, 56, 90) + c(AR2324, 49) + c(AR2223, 28)},
    # --- RTI ---
    "TC-Q42": {"sd_append": [CPIO_SD], "cites": c(CPIO, 1, 2, 3) + OLD_CPIO},
    "TC-Q43": {"sd_append": [CPIO_SD], "cites": c(CPIO, 1, 2, 3) + OLD_CPIO},
    "TC-Q44": {"sd_append": [CPIO_SD], "cites": c(CPIO, 1, 2, 3) + OLD_CPIO},
    "TC-Q46": {"append": [CPIO_GT], "cites": c(CPIO, 1, 2, 3)},
    "TC-Q123": {"append": [CPIO_GT], "cites": c(CPIO, 1, 2, 3)},
    # --- AEBAS, PG diplomas ---
    "TC-Q5": {"append": [AEBAS_NOTE], "cites": c(AEBAS, 1)},
    "TC-Q49": {"append": [CONV_NOTE], "cites": c(CONV, 1, 3, 4)},
    "TC-Q128": {"append": [CONV_NOTE], "cites": c(CONV, 1, 3, 4)},
    # --- condensed conversation turn built from TC-Q10 ---
    "TC-Q186": {"append": [ETH_SHORT], "cites": c(ETH, 1, 3, 4)},
}


# --- apply ------------------------------------------------------------------------------------
def add_cites(row, cites):
    have = [s.strip() for s in (row.get("source_pages") or "").split(";") if s.strip()]
    for x in cites:
        if x not in have:
            have.append(x)
    row["source_pages"] = "; ".join(have)


def apply(gt):
    by = {g["tc_no"]: g for g in gt}
    before = {tc: by[tc]["ground_truth"].strip() for tc in by}
    log = []
    for tc, e in EDITS.items():
        g = by[tc]
        w0 = len(g["ground_truth"].split())
        for old, new in e.get("replace", []):
            n = g["ground_truth"].count(old)
            assert n == 1, f"{tc}: replacement target found {n} times: {old[:80]!r}"
            g["ground_truth"] = g["ground_truth"].replace(old, new)
        for para in e.get("append", []):
            g["ground_truth"] = g["ground_truth"].rstrip() + "\n\n" + para
        for para in e.get("sd_append", []):
            g["supporting_detail"] = ((g.get("supporting_detail") or "").rstrip() + "\n\n" + para).strip()
        add_cites(g, e.get("cites", []))
        log.append((tc, w0, len(g["ground_truth"].split()), len(e.get("replace", [])), len(e.get("append", [])),
                    len(e.get("sd_append", [])), len(e.get("cites", []))))
    # derived rows: verbatim copies follow their source; everything shares the source's detail and citations
    prop = []
    for g in gt:
        src = g.get("derived_from")
        if not src or src not in EDITS and g["tc_no"] not in HINDI_APPEND:
            continue
        s = by[src]
        if g["tc_no"] in EDITS:              # TC-Q186: its own edit above, plus the shared detail below
            pass
        elif g["ground_truth"].strip() == before[src]:
            g["ground_truth"] = s["ground_truth"]
            prop.append((g["tc_no"], "text"))
        g["supporting_detail"] = s.get("supporting_detail", "")
        add_cites(g, [x.strip() for x in s["source_pages"].split(";") if x.strip()])
        prop.append((g["tc_no"], "detail+cites"))
    checks = []
    for tc, (hi, en) in HINDI_APPEND.items():
        g = by[tc]
        g["ground_truth"] = g["ground_truth"].rstrip() + "\n\n" + hi
        lost, extra = number_check(en, hi)
        checks.append((tc, lost, extra))
        prop.append((tc, "hindi paragraph"))
    return log, prop, checks


LEDGER_MAINT = (" 29 Oct 2026: the developer's drop of 27 Oct 2026 (168 files, July-October 2026 notices, three annual "
                "reports, curricula) is in extracted-text/Drop 2026-10-27 and was re-checked: no instrument changed status. "
                "The 23 April 2026 amendment IS now in the developer's batch (981_...gazette-notification-amendment-27-4-26). "
                "The Feb 2026 draft amendment to the Establishment Regulations was re-gazetted on 9 July 2026 and remains a "
                "draft. The Guidelines on Ethical Advertising of 6 Oct 2026 are framed under the 2002 Ethics Regulations. "
                "The mercy-attempt notice of 15 Oct 2026 refers to an 'amended regulatory provision' on attempts; no final "
                "GMER amendment is in the corpus.")


def apply_ledger(L):
    L["_maintenance"] = L["_maintenance"].rstrip() + LEDGER_MAINT
    d = L["drafts_not_in_force"][0]
    assert d["published"] == "17 February 2026", d["published"]
    d["republished"] = ("Gazette of India, Extraordinary, Part III Section 4, 9 July 2026 - notification dated 8 July 2026, "
                        "CG-DL-E-10072026-274346, ADVT.-III/4/Exty./211/2026-27 - again as a draft with the thirty-day "
                        "objection formula (objections to emiarr2026amendment@nmc.org.in). Still not made as of 29 Oct 2026.")
    d["notable_content"] = ("Clause 6 as notified lists seven eligible entities (Central Government; State Government(s); "
                            "Union Territory; university; statutory autonomous body; registered society; Section 8 company). "
                            "The draft would delete 6(a) the Central Government, substitute 6(g) with any company under the "
                            "Companies Act, 2013, and insert 6(h) 'A Trust registered under the respective statute meant to "
                            "establish and regulate trusts in the respective State' - ADDING trusts as eligible entities, not "
                            "requiring applicants to be trusts. It would also delete 9(a) (Essentiality Certificate) and 9(c) "
                            "(corpus-fund proof) from the mandatory documents, bar work-in-progress applications, and insert a "
                            "corpus-fund undertaking in clause 15.")
    d["judge_note"] = ("The only place the corpus mentions a trust as an eligible entity for establishing a medical college is "
                       "this DRAFT. Stating that a trust may apply, or that applicants must be trusts, as current law is a "
                       "currency failure of the most serious kind - presenting a proposal as law. The operative instrument "
                       "remains the 2023 Regulations as in force (clause 6(a)-(g)). MARB's AY 2027-28 invitation (8 Oct 2026) "
                       "asks for a sub-category 'viz Trust, Society, Company' and a Trust Deed among constitution documents and "
                       "omits the Essentiality Certificate from its document list; that is the form of the application, not an "
                       "amendment - an answer noting the discrepancy is correct, an answer claiming Regulation 6 or 9 was "
                       "amended is not.")
    d["citation"] = d["citation"] + "; " + "; ".join(DRAFT_CITES)
    a = L["in_abeyance"][0]
    a["judge_note"] += (" The Guidelines on Ethical Advertising and Public Communication of 6 October 2026 (EMRB Public Notice "
                        "No. R-13014/01/2024-Ethics) are framed under and expressly read with the 2002 Regulations; citing them "
                        "as a 2026 instrument is correct and confirms the 2002 Regulations are operative, and their graded "
                        "penalty scale (warning to removal for 1-3 years, incl. suspension 3-12 months 'where legally "
                        "permissible') may be stated as that notice's scale - it is not the 2023 Regulations' ladder.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    gt_path = config.GROUND_TRUTH_DIR / "ground_truth_dataset.json"
    gt = json.loads(gt_path.read_text(encoding="utf-8"))
    assert len(gt) == 189 and not any("Drop 2026-10-27" in (g.get("source_pages") or "") or INV in (g.get("source_pages") or "") for g in gt), \
        "already applied?"
    log, prop, checks = apply(gt)
    print(f"  {len(log)} source entries edited:")
    for tc, w0, w1, nr, na, ns, nc in log:
        print(f"    {tc:8} {w0:4}w -> {w1:4}w   replace {nr}  append {na}  detail {ns}  cites +{nc}")
    print(f"  {len(prop)} propagation steps on derived rows: " + ", ".join(sorted({t for t, _ in prop}, key=lambda t: int(t.split('Q')[1]))))
    bad = False
    for tc, lost, extra in checks:
        print(f"  Hindi number check {tc}: lost {lost or 'none'}; extra {extra or 'none'}")
        bad |= bool(lost)
    if bad:
        print("  ABORT: a Hindi paragraph dropped numbers from its English counterpart"); sys.exit(2)
    words = sum(len(g["ground_truth"].split()) for g in gt)
    print(f"  dataset: {len(gt)} entries, {words:,} scored words, longest core {max(len(g['ground_truth'].split()) for g in gt)}w")
    if not args.apply:
        print("  dry run - nothing written"); return
    L = json.loads(config.STATUS_LEDGER.read_text(encoding="utf-8"))
    apply_ledger(L)
    gt_path.write_text(json.dumps(gt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_csv(gt, gt_path.with_suffix(".csv"))
    config.STATUS_LEDGER.write_text(json.dumps(L, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"  wrote {gt_path.name}, the CSV and {config.STATUS_LEDGER.name}; now validate, audit and freeze v3.9")


if __name__ == "__main__":
    main()
