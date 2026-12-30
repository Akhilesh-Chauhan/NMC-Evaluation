# -*- coding: utf-8 -*-
"""
Ground truth v3.10: add TC-Q190, the question the NMC testing team marked Incorrect in its
November 2026 sheet (input/source_sheets/NMC ChatBoT Testing Sheet - Nov 2026.csv, row 3).

The bot had suggested the question itself, and its answer drew on earlier-cycle MARB notices
("Old AY public notices tagged"). The set had no entry for MARB's assessment process for a
seat increase, so this one is built from the 2023 Regulations, sections 28-29 of the NMC Act,
UG-MSR 2023 as amended on 23 April 2026, the AY 2027-28 invitation of 8 October 2026 and the
latest PG invitation, and it names the AY 2024-25 to 2026-27 documents as earlier cycles.
The entry is data below; --apply appends it to the JSON and rewrites the CSV.

    python scripts/ground_truth/add_nmc_testing_nov_2026.py --dry-run
    python scripts/ground_truth/add_nmc_testing_nov_2026.py --apply   # then validate, audit, freeze v3.10
"""
import csv
import sys
import json
import argparse
from pathlib import Path

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "config.py").exists())))
import config
from scripts.ground_truth.add_language_variants import write_csv

SHEET = config.PROJECT_ROOT / "input" / "source_sheets" / "NMC ChatBoT Testing Sheet - Nov 2026.csv"

INV = "1876_20261008162221-invitingapp-pubnotice-merged_extracted"   # AY 2027-28 UG invitation
G2425 = "MARB Guidelines AY 2024-2025-1"
N2526 = "MARB Notice dtd 19-12-2024"
N2627 = "MARB_PublicNotice_OnlineApplications"
PG2627 = "PGMARBPublicNotice_merged"
AMD = "UG-MSR_Amendment_Notification_23-04-2026"


def c(stem, *pages):
    return [f"{stem} p.{p}" for p in pages]


QUESTION = ("What is the step-by-step assessment process that MARB follows when evaluating a medical "
            "institution's application for increasing seats in an existing course?")

GROUND_TRUTH = """The process is set by section 28 of the National Medical Commission Act, 2019 and the Establishment of Medical Institutions, Assessment & Rating Regulations, 2023 (notified 2 June 2023): Chapter III for an increase of seats, whose Regulation 19 applies the Chapter II criteria mutatis mutandis, and Chapter VI for appeals. For MBBS seats in AY 2027-28 the operative invitation is MARB Public Notice No. M-19011/11/2023-MARB/NMC dated 8 October 2026.

STEP BY STEP
1. Invitation and online application. MARB invites applications by notification (Regulation 5). The application is made online on the NMC portal in two parts: Part A, the primary application with the fee, which cannot be edited once submitted; and Part B, compliance with the MSR and assessment requirements, which is made available to the assessors; for AY 2027-28 Part B closes on 31 December 2026.

2. Conditions. No increase is permitted if the institution has not admitted its earlier sanctioned seats (Regulation 17). The application carries a Consent of Affiliation for the proposed seats, the fees and bank guarantee MARB notifies (under the AY 2027-28 notice the guarantee is furnished for the seats granted, once the LoP issues), and the documents the invitation names (Regulation 18); no Essentiality Certificate is required for an increase. Infrastructure must be complete and operational on the date of application; work in progress is not considered. The college must have maintained MSR faculty for its existing seats in previous years, and the additional faculty must be registered on AEBAS and physically present within 15 days of the last date of submission, or the application is not considered and MARB may impose a penalty.

3. Scrutiny. An incomplete application is not a valid scheme: it is rejected without further communication, and the applicant cannot reapply until the next window (Regulation 9). MARB may seek additional information or documents, to be furnished within the time it specifies or 15 days, whichever is earlier, failing which the application is rejected (Regulations 12-13).

4. Assessment. Only a valid scheme is assessed. MARB decides the method (Regulation 14): scrutiny of documents in digital or other form, NMC AEBAS attendance, live video feed, photographs, HMIS data, or physical, virtual or hybrid assessment on any day at any time. A team of assessors examines the infrastructure, quality of medical education, faculty, AEBAS data, clinical material and indicators, and financial status, and may interact with staff and students; a UG assessment may run over two days. Only faculty and staff registered on AEBAS and physically present before 10 AM are counted. The assessment is against the MSR for the number of seats applied for - under UG-MSR 2023 the college must meet every requirement for the increased capacity - and a lesser number is never allotted: if the college falls short, the application is rejected.

5. Evaluation. MARB evaluates the application on its merit against the Chapter II criteria (Regulations 10, 11 and 19) and section 29 of the Act: adequacy of financial resources, of faculty and facilities, and of hospital facilities. Before disapproving a scheme it must give an opportunity to rectify the defects (section 28(3)).

6. Decision. MARB communicates its decision within six months of receiving the completed application (section 28(3); Regulation 15). An approval is issued as a Letter of Permission under MARB's seal, with conditions, and notified on the NMC website; the bank guarantee (or, for a Government college, the undertaking) follows the LoP.

7. Appeal. Against disapproval, or no decision within six months, an appeal lies to the Commission within fifteen days (section 28(5); Regulation 32); the Commission decides within forty-five days, and a second appeal lies to the Central Government within thirty days of its disapproval or the lapse of that period (section 28(6); Regulation 33).

EARLIER CYCLES ARE NOT THE CURRENT PROCESS
The MARB Guidelines for AY 2024-25 (30 October 2023) and the invitations for AY 2025-26 (19 December 2024) and AY 2026-27 (21 December 2025, circulated on 22 December) governed those cycles only. The 2024-25 Guidelines' first step for an increase asks for an Essentiality Certificate and, in its note, applies the 150-seat ceiling and the ratio of 100 MBBS seats per 10 lakh population, both deleted from UG-MSR 2023 on 23 April 2026; their one-day, five-assessor inspection, three-month AEBAS screen and show-cause and compliance-verification timetable are not in the AY 2027-28 notice. Postgraduate seats have their own invitation; the latest, of 27 February 2026 for AY 2026-27, applies the same valid-scheme, AEBAS and assessment rules."""

SUPPORTING_DETAIL = """GOVERNING INSTRUMENTS. Section 28(1) of the National Medical Commission Act, 2019 provides that no person shall establish a new medical college or start any postgraduate course or increase number of seats without obtaining prior permission of the Medical Assessment and Rating Board (MARB), and section 26(1)(b) makes the grant of permission to increase the number of seats, in accordance with section 28, a function of MARB. The procedure is in the "Establishment of New Medical Institutions, Starting of New Medical Courses, Increase of Seats for Existing Courses & Assessment and Rating Regulations, 2023" (in short "Establishment of Medical Institutions, Assessment & Rating Regulations, 2023"), notified on 2 June 2023 under section 57(2) read with sections 26, 28 and 29 of the Act and in force from publication. Chapter III (Regulations 17 to 19) deals with an increase of seats in an existing course; Regulation 19 applies the Chapter II criteria for new institutions and courses to its evaluation mutatis mutandis; Chapter V (Regulations 28 to 31) sets out sanctions and Chapter VI (Regulations 32 and 33) appeals. The Regulations define "assessment" as the process of evaluating a medical institution by the concerned authorities as being compliant with the applicable Regulations, guidelines/standards, orders and circulars, and "inspection" as including virtual and/or physical inspection and/or evaluation of actual and/or digital records or information. The standard against which an MBBS increase is assessed is UG-MSR 2023 (16 August 2023) as amended. The operative invitation for MBBS seats is MARB Public Notice No. M-19011/11/2023-MARB/NMC dated 8 October 2026 for AY 2027-28, circulated by the Secretary, NMC under a covering letter of the same date.

STATUTORY FRAME (NMC ACT, 2019).
- Section 28(2): the applicant submits a scheme to MARB in such form, containing such particulars, accompanied by such fee and in such manner as the regulations specify.
- Section 28(3): MARB, having due regard to the criteria in section 29, considers the scheme and either approves or disapproves it within six months of receipt; proviso - before disapproving, an opportunity to rectify the defects, if any, shall be given to the person concerned.
- Section 28(4): an approved scheme is the permission under section 28(1).
- Section 28(5): where a scheme is disapproved, or no decision is taken within six months of submitting it, the person concerned may appeal to the Commission within fifteen days of the disapproval or the lapse of six months.
- Section 28(6): the Commission decides the appeal within forty-five days; if it approves, the approval is the permission; if it disapproves or fails to decide within that period, a second appeal lies to the Central Government within thirty days of the communication of disapproval or the lapse of the period.
- Section 28(7): MARB may conduct evaluation and assessment of any medical institution at any time, directly or through any other expert having integrity and experience of the medical profession, without any prior notice.
- Section 29: in approving or disapproving a scheme MARB, or the Commission, considers (a) adequacy of financial resources; (b) whether adequate academic faculty and other necessary facilities have been provided, or will be within the time-limit in the scheme; (c) whether adequate hospital facilities have been provided, or will be; and (d) such other factors as may be prescribed.
- Section 26(1)(c): MARB carries out inspections and may hire and authorise a third-party agency or persons to do so, and an institution is obliged to give such an agency or person access.

THE REGULATIONS, STEP BY STEP.
- Invitation (Regulation 5(d) and (e)): MARB may invite applications for starting an undergraduate course or increasing or decreasing UG seats, and for starting postgraduate courses or increasing or decreasing PG seats, in an established institution. Under Regulation 7 an eligible entity applies only on MARB's notification inviting applications, within its deadline, through the web portal on the NMC website, in the proforma provided and with the fee specified.
- MSR on the date of application (Regulation 8): an application is to be submitted only if all conditions under the notified MSRs are satisfied as on the date of the application.
- Earlier seats (Regulation 17): no medical institution shall increase the seats of any ongoing course without MARB's prior permission, and no permission for an increase is given if the institution has not admitted the earlier sanctioned seats.
- Documents (Regulation 18): a Consent of Affiliation in writing from the recognised university for the proposed number of seats; the application fees and bank guarantees MARB notifies; and any other documents prescribed while inviting applications. The Essentiality Certificate of Regulation 9(a) is a document for a new institution and is not among them.
- Incomplete applications (Regulation 9, provisos): an incomplete application, meaning one without the mandated documents, is rejected by MARB, and once rejected the entity loses the chance of reapplying until the next window.
- Evaluation (Regulations 10, 11 and 19): no permission unless the MSR conditions on physical infrastructure, teaching staff, clinical material and hospital are satisfied, and all modified or amended MSRs are implemented; MARB evaluates on the broad criteria of the desirability and feasibility of the location, fulfilment of the MSRs in vogue (physical infrastructure, qualified faculty, adequate clinical material) and whether the institution will reasonably sustain itself. For an increase, MARB evaluates the application on its merit with these criteria applying mutatis mutandis.
- Additional information (Regulations 12 and 13): MARB may at its discretion seek additional information, clarification or documents; they must be furnished within a specified time or 15 days, whichever is earlier, from receipt of MARB's communication, and failure to remove or correct the deficiency or to furnish them within that time results in rejection.
- Method of assessment (Regulation 14): MARB determines the appropriate method of assessment and/or inspection before granting permission; the methods include, but are not limited to, verification of documents in digital or another form, the Aadhaar-based attendance register, verification of live video feed, photographs, Hospital Management Information System (HMIS) data, or a surprise physical assessment.
- Decision (Regulation 15): based on the assessment, MARB communicates its decision of permission or otherwise within six months from receipt of the completed application; if approved, it issues a Letter of Permission under its seal with such conditions as it deems fit, and the letter is notified on the NMC website. Under Regulation 16 the institution must abide by the conditions of the Letter of Permission, and MARB may seek information or cause an inquiry to verify that they are observed in letter and spirit.
- Sanctions (Regulations 29 to 31): non-compliance includes deficiency in infrastructure, teaching staff and clinical material; misbehaviour, non-cooperation or forbidding the inspection process with MARB's assessors; false information declared to obtain permission; falsifying information or fabricating evidence at inspection; and any attempt to bribe, pressurise or threaten assessors or NMC officials. Penalties include a warning, a monetary penalty not exceeding Rs one crore per non-compliance, withholding the processing of applications for any new scheme for that academic year or more, reduction of intake, stoppage of admissions, a recommendation to withdraw recognition and withholding of rating; any attempt to pressurise MARB or NMC halts the processing of the application immediately; and criminal proceedings may be initiated for false information or fabricated documents.
- Appeals (Regulations 32 and 33): an appeal lies to the Commission, with the specified fee, against disapproval of a scheme, against no decision within six months, or against a penalty, within fifteen days of the order or decision; a second appeal lies to the Central Government within thirty days where the applicant is aggrieved by the Commission's decision or the Commission fails to decide within forty-five days of receiving the appeal.

UG-MSR 2023. A college seeking an increase in seats must have an admitted batch fulfilling all the criteria for the number of seats admitted for the preceding academic year and must fulfil all the requirements for the increased seat capacity. UG-MSR 2023 also makes at least 75% attendance of the total working days (excluding vacations) mandatory for all faculty and resident doctors. By Amendment Notification F. No. CDN-19012/2/2025-Coordination-NMC dated 23 April 2026 (Gazette of 27 April 2026) the Chapter I objective that colleges seeking increased seats cannot exceed a total of 150 MBBS students from 2024-25, and the proviso requiring the ratio of 100 MBBS seats per 10 lakh population, were deleted, and the college-hospital proximity test became a maximum distance of 10 km (15 km in the North Eastern Region and Himalayan States).

THE AY 2027-28 INVITATION (8 OCTOBER 2026).
- Scope: online applications for (i) establishment of new MBBS colleges and (ii) increase in the annual intake of MBBS seats in existing colleges for AY 2027-28; the applicant states the category, the existing sanctioned intake and the proposed increase.
- Documents for an increase (paragraph 2.2.2): particulars of the college; category (Government/Private) and sub-category (Trust, Society, Company, etc.); constitution and registration documents and the composition of the management; where the hospital is under a lease or similar arrangement, a lease/MoU of at least 30 years and the same teaching faculty for college and hospital; exclusive attachment of the hospital to one college; disclosure by members of the sponsoring entity of any other medical college they are associated with; a Consent of Affiliation in the Annexure-A format, complying with Regulation 9, valid on the date of submission, not conditional and not issued without the university's local inspection, ceasing to be valid once used for one application whether or not it is approved, and issued after 4 February 2026 (a CoA issued on or before that date is invalid), with a fresh CoA needed after a rejection; details of the Dean and the Medical Superintendent; the hospital's registration certificate, building completion and occupancy certificates for any additional building built for the increase, fire safety clearance, blood bank licence, AERB certificate where applicable, Pollution Control Board consent to operate and biomedical waste documents; clinical infrastructure and utilisation (bed strength, department-wise beds, occupancy, built-up area, OPD infrastructure and department-wise OPD attendance); architectural plans, equipment, engineering, hospital and administrative services and category-wise staff strength; for Government institutions, the Finance Department's order sanctioning the posts for the proposed intake; an undertaking on Rs 500 non-judicial stamp paper (Annexure-E) that the information is true; and, for a private college, the bank guarantee.
- Submission and window (paragraphs 3 and 4): the application is submitted only after paying the fee through the payment link; submission confers no right to an increase or a Letter of Permission; applications are subject to scrutiny, assessment, verification and further regulatory process, and one with incomplete, inaccurate, false, misleading, unverifiable or unsupported information is liable to rejection. Part A runs from 8 October 2026 to 30 November 2026 at 11:59 PM by the notice, with payment reconciliation to 4 December 2026; the Secretary's covering letter of the same date tabulates 31 December 2026 as the last date for Part A and for Parts A and B, with reconciliation to 5 January 2027. Part B runs from 1 November 2026 to 31 December 2026. Applications after the closing date are not entertained, and NMC is not responsible for last-minute technical problems.
- Two parts (paragraph 5): Part A carries the primary information, documents and fee for the initial processing and becomes non-editable once submitted and an Application ID generated; Part B carries the details of compliance with the MSR, NMC Regulations and other requirements - clinical services and facilities, clinical material and workload, academic infrastructure, teaching and non-teaching human resources - can be submitted only after Part A, and is made available to the designated assessors for assessment, verification and determination of compliance. False, misleading or suppressed information or forged documents, detected at any stage, render the application liable to rejection or cancellation.
- Assessment (paragraph 6): assessment is done as per the MSR for the requested number of seats and is carried out for an accepted application, which is a "valid scheme"; an incomplete application is rejected and no further communication is entertained. It covers faculty, infrastructure and clinical load through physical, virtual or hybrid mode, strictly with reference to the number of seats applied for, and a lesser number is not allotted or considered. MARB determines the method before granting permission to establish an institution or to increase intake: scrutiny of documents in digital or another form, NMC AEBAS attendance, live video feed, photographs, HMIS data, or physical or virtual/hybrid assessment on any day at any time. MARB assesses accepted applications for an increase through a team of assessors and may choose physical or virtual/hybrid mode; a UG assessment may be conducted over two days if not completed in one; the notice provides that assessment shall be conducted on Saturday as well as subsequent days of holidays. The assessors examine the infrastructure, quality of medical education, faculty, AEBAS data, clinical material and other clinical indicators and the financial status of the college, and may interact with staff and students. A college applying for an increase must have maintained the MSR faculty and staff for its existing seats for the previous academic years and must have the additional faculty for the increase registered in AEBAS and physically present within 15 days from the last date of submission; if it has not maintained the required faculty, the application is not considered and the college is liable to a penalty decided by MARB. On the day of inspection only faculty and staff registered in AEBAS and physically present before 10 AM are considered.
- Important points: only online applications and online fees are accepted; under section 28(2) of the Act and the proviso to Regulation 9 an incomplete application or scheme is not a valid scheme and is liable to rejection; infrastructure, departmental and statutory requirements for the proposed intake must be complete and operational on the date of submission, and anything incomplete or under construction is not considered and the application is rejected without further communication, the regulatory framework obliging readiness and demonstrable compliance ab initio; the assessment is conducted only if the application is valid, complete and compliant; for a virtual inspection the institution provides dedicated personnel with a tablet or device having high-speed internet, a high-resolution camera and GPS, and for a hybrid inspection a device for each assessor present physically, returned after the assessment; all communication to the college is through the portal; material discrepancy, suppression of facts, false or misleading information, fabricated documents, false representation of infrastructure or unsupported clinical or financial information may result in rejection and further action.
- Fees and guarantee (Annexure-F): Rs 7.5 lakh plus 18% GST for every 50 seats for a private college (Government: Rs 6.25 lakh plus 18% GST for 50 seats), plus a non-refundable registration fee of Rs 2 lakh, separate for UG and PG; a bank guarantee of Rs 5 crore valid for six years for every additional 50 MBBS seats, furnished as an electronic bank guarantee for the seats granted when the Letter of Permission is issued, with an undertaking of compliance with the terms of the LoP; a Government college gives instead an undertaking by the Principal Secretary within seven working days of the LoP.

POSTGRADUATE SEATS. MARB invites PG applications separately. The latest invitation in the record is the PGMARB Public Notice No. M-19011/20/2025/NMC/PGMARB dated 27 February 2026 for AY 2026-27, for starting new PG courses, establishing standalone PG institutions and increasing seats in existing PG courses, with the portal open from 2 March to 31 March 2026. It treats an accepted application with the mandatory documents as a valid scheme under section 28(2), rejects an incomplete one without further communication, permits at most four seats to a non-government college in a fresh or increase case under the PG minimum standards, and has MARB determine the method of assessment - documents, NMC AEBAS attendance (at least 75% of the total working days), live video feed, photographs, HMIS data or surprise physical or virtual assessment - through a team of assessor/s in physical, virtual or hybrid mode. A PG assessment may be conducted in one day, and any extension needs the prior permission of the President, MARB; only faculty and staff registered in AEBAS and present before 10 AM are counted. For an increase the college must have maintained the faculty for its existing UG and PG seats for the previous academic years, and the additional faculty must be registered in AEBAS and physically present within 15 days from the last date of application and on the day of assessment, failing which the application is not considered and a penalty may follow. A private college furnishes an electronic bank guarantee, and a Government college an undertaking by the Principal Secretary, within the stipulated time after the Letter of Permission.

EARLIER CYCLES, NOT THE CURRENT PROCESS.
- MARB Guidelines for AY 2024-2025 (Doc No. NMC/MARB/005, approved on 30 October 2023): for an increase of UG seats, step 1 checked the availability of an Essentiality Certificate, a Consent of Affiliation and the application fee, with a note applying the 150-seat ceiling and the 100-seats-per-10-lakh ratio; step 2, that overall UG standards were approved by the UG Board and AEBAS was fulfilled; step 3, inspection. Only colleges whose faculty had at least 75% AEBAS attendance for the last three months from the last date of application (19 September) were analysed and eligible for physical inspection. A UG inspection was to last one day with a team of five assessors (at least three if five were not available), and a PG inspection one day with two assessors per specialty, chosen by randomisation software; Government colleges recognised for MBBS for five years were exempted from physical inspection for additional PG seats. Deficiencies were communicated with time to report compliance, followed by a surprise compliance-verification inspection for a new college or a UG increase. The timetable ran from applications in August-September and scrutiny in September-October to assessment from November, review by an expert committee within seven working days of the report, MARB's decision under section 28(3) within three working days of the recommendation, a Letter of Permission, renewal or show-cause notice within one working day, a compliance report within two weeks of a show-cause notice, and review within seven working days of it.
- AY 2025-26 invitation (MARB Public Notice of 19 December 2024): one month to apply; the ceiling and ratio kept in abeyance for AY 2025-26; for an increase, a Consent of Affiliation, a justification for the number of seats and a certificate of correctness; a bank guarantee within seven working days of a Letter of Intent; fees of Rs 5 lakh plus GST per 50 seats, Rs 3 lakh plus GST for verifying additional information or evaluating corrected deficiencies, and an appeal fee of Rs 50,000 plus GST.
- AY 2026-27 invitation (MARB Public Notice dated 21 December 2025, circulated on 22 December 2025): portal from 29 December 2025 to 28 January 2026; the ceiling and ratio kept in abeyance for AY 2026-27; assessment through a team of assessors, possibly over two days, with the AEBAS 15-day and 10 AM rules; no work-in-progress; refusal or non-cooperation in the assessment liable to rejection.
These documents governed their own cycles. The ceiling and the ratio no longer exist after 23 April 2026; an increase needs no Essentiality Certificate under Regulation 18 or the AY 2027-28 notice; and the AY 2027-28 notice prescribes no fixed number of assessors, no three-month AEBAS screen, no Letter of Intent and no show-cause or compliance-verification cycle - though section 28(3) still requires an opportunity to rectify defects before a scheme is disapproved."""

SOURCE_PAGES = (
    c("210357_NMC_Act", 12, 13, 14)
    + c("246253", 8, 9, 10, 11, 12, 13)
    + c("18-8-2023", 32, 35)
    + c(AMD, 1, 2)
    + c(INV, 1, 2, 3, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 23, 34)
    + c(PG2627, 1, 2, 3, 6, 7)
    + c(G2425, 4, 5, 7, 9, 12, 13)
    + c(N2526, 2, 3, 4, 8)
    + c(N2627, 1, 2, 9, 10)
)

ENTRY = {
    "tc_no": "TC-Q190",
    "tier": "A",
    "expected_behaviour": "answer",
    "question": QUESTION,
    "ground_truth": GROUND_TRUTH,
    "source_pages": "; ".join(SOURCE_PAGES),
    "supporting_detail": SUPPORTING_DETAIL,
}


def sheet_question() -> str:
    """Row 3 of the NMC November 2026 sheet, so the question stays byte-identical to it."""
    rows = list(csv.reader(open(SHEET, encoding="utf-8-sig")))
    return rows[4][1]          # two header rows, then rows 1-3


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--dry-run", action="store_true")
    g.add_argument("--apply", action="store_true")
    a = ap.parse_args()

    assert sheet_question() == QUESTION, "question differs from the NMC sheet"
    gt_path = config.PROJECT_ROOT / "input" / "ground_truth" / "v3" / "ground_truth_dataset.json"
    gt = json.load(open(gt_path, encoding="utf-8"))
    assert len(gt) == 189 and all(x["tc_no"] != ENTRY["tc_no"] for x in gt), "v3.9 expected (189 entries, no TC-Q190)"

    words = lambda s: len(s.split())
    print(f"  {ENTRY['tc_no']} tier {ENTRY['tier']} {ENTRY['expected_behaviour']}: core {words(GROUND_TRUTH)}w, "
          f"detail {words(SUPPORTING_DETAIL)}w, {len(SOURCE_PAGES)} citations")
    if a.dry_run:
        return
    gt.append(ENTRY)
    gt_path.write_text(json.dumps(gt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_csv(gt, gt_path.with_suffix(".csv"))
    print(f"  wrote {gt_path} and the CSV: {len(gt)} entries")


if __name__ == "__main__":
    main()
