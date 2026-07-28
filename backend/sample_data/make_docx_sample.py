"""Generate a DOCX complaint sample.

Deliberately puts the product and batch details in a TABLE rather than in
paragraphs, because that is how a customer's own complaint form usually arrives
and it is the case a naive `\\n`.join of `document.paragraphs` silently drops.

Run with:  python sample_data/make_docx_sample.py
"""

from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt

OUT = Path(__file__).parent / "complaint_form_cefpodoxime.docx"

DETAILS = [
    ("Complaint reference", "GHD/QA/CC/2026/0291"),
    ("Date of complaint", "26/07/2026"),
    ("Complainant", "Greenfield Hospital Distribution Ltd"),
    ("Contact", "Ms. Adaeze Okonkwo, Procurement Quality Lead"),
    ("Product", "Cefpodoxime Proxetil Tablets IP 200 mg"),
    ("Batch / Lot No.", "CPD-2602-317"),
    ("Manufacturing date", "04/02/2026"),
    ("Expiry date", "31/01/2028"),
    ("Pack size", "10 x 6 blister carton"),
    ("Quantity received", "4,800 tablets"),
    ("Quantity affected", "420 tablets"),
    ("Storage at our facility", "Air-conditioned store, 22-25 C, RH 55%"),
]


def main() -> None:
    doc = Document()

    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(10.5)

    title = doc.add_paragraph("GREENFIELD HOSPITAL DISTRIBUTION LTD")
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.runs[0].bold = True
    title.runs[0].font.size = Pt(14)

    sub = doc.add_paragraph("Quality Assurance Department · Lagos, Nigeria")
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER

    doc.add_paragraph()
    heading = doc.add_paragraph("PRODUCT QUALITY COMPLAINT NOTIFICATION")
    heading.runs[0].bold = True

    doc.add_paragraph(
        "This complaint is raised against the consignment detailed below and is "
        "submitted for your investigation under clause 9 of our supply agreement."
    )

    # The identifying data lives here, not in prose -- this is the case the
    # document parser has to handle by walking table cells.
    table = doc.add_table(rows=0, cols=2)
    table.style = "Table Grid"
    for label, value in DETAILS:
        row = table.add_row().cells
        row[0].text = label
        row[1].paragraphs[0].add_run(value)
        row[0].paragraphs[0].runs[0].bold = True

    doc.add_paragraph()
    nature = doc.add_paragraph("Nature of the complaint")
    nature.runs[0].bold = True

    doc.add_paragraph(
        "On opening seven cartons from the consignment on 24 July 2026, our "
        "warehouse QA officer found that the blister foil had separated from the "
        "PVC base web along one edge in a large number of strips. The tablets in "
        "the affected pockets were loose and could be shaken out of the blister "
        "without pressing through the foil."
    )
    doc.add_paragraph(
        "Approximately 420 tablets across 70 strips are affected. The tablets "
        "themselves appear intact, with no discolouration, chipping or visible "
        "contamination. No unusual odour was noted."
    )
    doc.add_paragraph(
        "The outer shippers showed no crush damage or evidence of impact. The "
        "consignment was received on 11 July 2026 and has been held in our "
        "air-conditioned store since arrival. Ambient conditions in Lagos during "
        "transit reached 34 C."
    )
    doc.add_paragraph(
        "No product from the affected cartons has been supplied onward to any "
        "hospital or pharmacy. The entire consignment has been placed on hold in "
        "our quarantine area pending your response."
    )

    doc.add_paragraph()
    requested = doc.add_paragraph("Action requested")
    requested.runs[0].bold = True
    for item in (
        "Written acknowledgement within five working days.",
        "Confirmation of whether other batches share the same foil lot.",
        "Collection of samples, which are held under seal in quarantine.",
        "Credit note or replacement for the affected quantity.",
    ):
        doc.add_paragraph(item, style="List Number")

    doc.add_paragraph()
    doc.add_paragraph("Submitted by: A. Okonkwo, Procurement Quality Lead")

    doc.save(OUT)
    print(f"  wrote {OUT.name}")


if __name__ == "__main__":
    print("Generating DOCX sample...")
    main()
    print("Done.")
