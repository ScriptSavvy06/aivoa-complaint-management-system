"""Generate realistic complaint letter PDFs for demonstration.

The brief allows self-created sample documents. These are written as genuine
letters -- letterhead, reference numbers, prose that buries the batch number in
a paragraph -- because a PDF where every field sits on its own tidy line proves
nothing about the extractor.

Run with:  python sample_data/make_pdf_samples.py
"""

from __future__ import annotations

from pathlib import Path

from reportlab.lib.enums import TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

OUT_DIR = Path(__file__).parent

styles = getSampleStyleSheet()
BODY = ParagraphStyle(
    "Body", parent=styles["Normal"], fontName="Helvetica", fontSize=10.5,
    leading=15, alignment=TA_JUSTIFY, spaceAfter=8,
)
HEAD = ParagraphStyle(
    "Head", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=13,
    leading=17, spaceAfter=2,
)
SUB = ParagraphStyle(
    "Sub", parent=styles["Normal"], fontName="Helvetica-Oblique", fontSize=9,
    leading=12, textColor="#444444", spaceAfter=14,
)
LABEL = ParagraphStyle(
    "Label", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=10.5,
    leading=15, spaceAfter=6, spaceBefore=6,
)


def build(filename: str, blocks: list[tuple[str, str]]) -> None:
    path = OUT_DIR / filename
    doc = SimpleDocTemplate(
        str(path), pagesize=A4,
        leftMargin=22 * mm, rightMargin=22 * mm,
        topMargin=20 * mm, bottomMargin=20 * mm,
        title=filename,
    )
    story = []
    for kind, text in blocks:
        if kind == "head":
            story.append(Paragraph(text, HEAD))
        elif kind == "sub":
            story.append(Paragraph(text, SUB))
        elif kind == "label":
            story.append(Paragraph(text, LABEL))
        elif kind == "gap":
            story.append(Spacer(1, 6 * mm))
        else:
            story.append(Paragraph(text, BODY))
    doc.build(story)
    print(f"  wrote {path.name}")


GLASS_PARTICLE_LETTER = [
    ("head", "ST. ANDREW&#39;S REGIONAL HOSPITAL"),
    ("sub", "Department of Pharmacy &middot; 14 Wellington Road, Auckland 1023, New Zealand<br/>"
            "Tel +64 9 623 4400 &middot; pharmacy@standrewsregional.nz"),
    ("", "Ref: SARH/PH/COMP/2026/117<br/>Date: 21 July 2026"),
    ("", "The Head of Quality Assurance<br/>AIVOA Pharmaceuticals Limited<br/>"
         "Quality Assurance Department"),
    ("label", "Subject: Formal product quality complaint &ndash; glass particulate in "
              "Levetiracetam Oral Solution, with associated patient event"),
    ("", "Dear Sir or Madam,"),
    ("", "I am writing to formally notify you of a serious product quality defect "
         "identified in our pharmacy on 20 July 2026, and of an associated patient "
         "event that occurred the same day."),
    ("", "At approximately 09:15 on 20 July 2026, a ward pharmacist preparing a dose of "
         "Levetiracetam Oral Solution 100 mg/mL for a paediatric patient observed "
         "glistening fragments in the base of the bottle when the bottle was inverted. "
         "On examination under the dispensary light, the fragments were consistent in "
         "appearance with fine glass. A dose of 5 mL had already been administered to "
         "the patient from the same bottle at 21:00 on the previous evening."),
    ("", "The patient, a seven-year-old, was reviewed immediately by the attending "
         "paediatrician. The child reported discomfort on swallowing overnight. No "
         "injury has been confirmed at the time of writing and the child remains under "
         "observation. An incident report has been filed with our clinical governance "
         "team and the event has been notified to Medsafe."),
    ("label", "Product particulars"),
    ("", "The affected product is Levetiracetam Oral Solution 100 mg/mL, supplied in "
         "300 mL amber glass bottles, bearing batch number LEV-2604-219 with a stated "
         "manufacturing date of 27 April 2026 and an expiry date of April 2028. The "
         "bottle in question came from a carton of twelve received into our stores on "
         "02 June 2026 against purchase order SARH-2026-1180. On inspection of the "
         "remaining eleven bottles from the same carton, two further bottles were found "
         "to contain similar fragments. Three bottles are therefore confirmed affected "
         "and the entire carton of twelve has been quarantined pending your response."),
    ("", "The outer shipper showed no evidence of impact or crush damage. The bottles "
         "have been stored in our controlled pharmacy store at 18&ndash;22&nbsp;&deg;C "
         "throughout. The tamper-evident seal on the affected bottle was intact prior to "
         "first opening on 19 July 2026."),
    ("label", "Actions requested"),
    ("", "We require: (a) acknowledgement of this complaint within 24 hours given the "
         "patient exposure; (b) immediate confirmation of whether other bottles from "
         "batch LEV-2604-219 have been distributed to other institutions in New Zealand; "
         "(c) arrangements for collection of the three affected bottles, which are held "
         "under seal and under chain of custody in our pharmacy; and (d) a written "
         "investigation report."),
    ("", "Given that a patient has been exposed, we consider this complaint to warrant "
         "the highest priority and expect that you will notify the relevant regulatory "
         "authority in accordance with your obligations."),
    ("gap", ""),
    ("", "Yours faithfully,"),
    ("gap", ""),
    ("", "<b>Dr. Helen Moorcroft, MPharm, MRPharmS</b><br/>Chief Pharmacist<br/>"
         "St. Andrew&#39;s Regional Hospital"),
]

CROSS_CONTAMINATION_LETTER = [
    ("head", "VERTEX BIOSCIENCES SA"),
    ("sub", "Incoming Quality Control &middot; Route de l&#39;Industrie 27, 1580 Avenches, Switzerland<br/>"
            "qc.incoming@vertexbio.ch &middot; +41 26 675 2200"),
    ("", "Our reference: VBS/IQC/NC/2026/0442<br/>Your consignment: DN-88213<br/>"
         "Date: 15 July 2026"),
    ("", "AIVOA Pharmaceuticals Limited<br/>Attn: Head of Quality Assurance"),
    ("label", "Subject: Supplier quality notification &ndash; unidentified peak in "
              "Losartan Potassium API, lot LSK-2603-061"),
    ("", "Dear Colleagues,"),
    ("", "This notification is raised under clause 6.2 of the Quality Agreement between "
         "our organisations dated 14 March 2024."),
    ("", "During routine incoming analysis of Losartan Potassium API, lot LSK-2603-061, "
         "our laboratory recorded an unidentified peak at relative retention time 0.62 "
         "in the related substances chromatogram, at an area of 0.28% against an "
         "individual unspecified impurity limit of 0.10%. The result was confirmed on a "
         "second preparation from an independent sample of the same drum. The peak is "
         "not present in our reference chromatogram for this material and does not "
         "correspond to any of the specified impurities in the monograph."),
    ("", "Preliminary LC-MS characterisation performed on 14 July 2026 returned a "
         "protonated molecular ion at m/z 421, which is not consistent with any known "
         "degradation product of Losartan Potassium. We are unable to exclude carryover "
         "from a structurally unrelated compound at this stage."),
    ("", "The consignment comprised 120 kg in six 20 kg drums, manufactured 09 March 2026 "
         "with a retest date of 08 March 2028, and was received at our site on 06 July "
         "2026. Two drums, numbers 2 and 4, have been sampled; the affected quantity is "
         "therefore reported as 40 kg pending testing of the remainder. The full "
         "consignment is under quarantine and no material has been released to "
         "manufacturing. No finished product is affected."),
    ("", "Your certificate of analysis for this lot, reference QC/LSK/2603/061, reports "
         "total impurities of 0.11% and does not record any unspecified peak above the "
         "reporting threshold."),
    ("", "We request the campaign and cleaning records for the equipment train used for "
         "lot LSK-2603-061, including the identity of the product manufactured "
         "immediately prior, together with the associated cleaning validation swab "
         "results. Please confirm receipt within three working days."),
    ("gap", ""),
    ("", "Kind regards,"),
    ("gap", ""),
    ("", "<b>Isabelle Ferrand</b><br/>Head of Incoming Quality Control<br/>"
         "Vertex Biosciences SA"),
]


if __name__ == "__main__":
    print("Generating sample complaint PDFs...")
    build("complaint_letter_levetiracetam_critical.pdf", GLASS_PARTICLE_LETTER)
    build("complaint_letter_losartan_api.pdf", CROSS_CONTAMINATION_LETTER)
    print("Done.")
