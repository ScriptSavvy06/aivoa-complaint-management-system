"""Seed the complaint file with realistic historical records.

Duplicate detection is only demonstrable against a populated database, so this
loads six complaints spanning API and FDF products, several defect categories
and every severity band. CMP-2026-0003 is deliberately the same product and
batch as `sample_data/complaint_email_metformin.eml`, so running that sample
through the intake assistant reproduces a real-world scenario: a second customer
reporting the same defect on a lot that is already under investigation.

Run with:  python -m app.seed
"""

from __future__ import annotations

from datetime import date

from app.database import SessionLocal, init_db
from app.models import AIAssessment, AuditLog, Complaint

SEED_COMPLAINTS = [
    {
        "complaint_number": "CMP-2026-0001",
        "status": "Closed",
        "complaint_source": "Distributor",
        "customer_name": "Zenith Healthcare Distributors Pvt Ltd",
        "product_name": "Paracetamol Tablets IP 650 mg",
        "product_category": "FDF",
        "product_strength": "650 mg",
        "batch_number": "PC-2512-114",
        "manufacturing_date": date(2025, 12, 8),
        "expiry_date": date(2028, 11, 30),
        "quantity_affected": 240,
        "quantity_uom": "tablets",
        "complaint_type": "Packaging Defect",
        "complaint_date": date(2026, 3, 14),
        "description": (
            "Distributor reported 24 blister strips with incomplete seal on the "
            "lower edge across two shippers. No tablet damage or discolouration "
            "observed. Remaining stock at the depot was quarantined."
        ),
        "initial_severity": "Minor",
        "priority": "Low",
    },
    {
        "complaint_number": "CMP-2026-0002",
        "status": "Under Investigation",
        "complaint_source": "Email",
        "customer_name": "Nordwind Pharma GmbH",
        "product_name": "Atorvastatin Calcium API",
        "product_category": "API",
        "product_strength": "USP Grade, micronised",
        "batch_number": "ATC-2601-007",
        "manufacturing_date": date(2026, 1, 19),
        "expiry_date": date(2029, 1, 18),
        "quantity_affected": 25,
        "quantity_uom": "kg",
        "complaint_type": "Out of Specification (OOS)",
        "complaint_date": date(2026, 5, 2),
        "description": (
            "Customer's incoming QC reported assay of 97.2% against a "
            "specification of 98.0-102.0% on receipt. Two independent "
            "determinations agreed. Customer has placed the drum on hold and "
            "requested our retention sample result."
        ),
        "initial_severity": "Major",
        "priority": "High",
        "assessment": {
            "risk_level": "High",
            "risk_score": 71,
            "risk_rationale": (
                "Confirmed out-of-specification assay on a distributed API lot. "
                "No patient exposure yet as the material has not been formulated, "
                "but the lot has been released and further drums are in the market."
            ),
            "patient_safety_impact": (
                "No direct exposure. Sub-potent API would carry through to a "
                "sub-potent finished product if formulated."
            ),
            "gmp_impact": "Analytical method transfer, retention sample integrity, blending uniformity.",
            "regulatory_reportable": False,
            "regulatory_rationale": (
                "Contained at the customer's incoming QC before formulation; no "
                "distributed finished product is affected, so no Field Alert "
                "Report obligation is triggered at this stage."
            ),
            "recall_consideration": "Evaluate remaining drums from lot ATC-2601-007 pending retention sample retest.",
            "summary": (
                "Nordwind Pharma GmbH reported an assay result of 97.2% on 25 kg of "
                "Atorvastatin Calcium API, batch ATC-2601-007, against a 98.0-102.0% "
                "specification. The lot is on hold at the customer site and has not "
                "been formulated. Assessed as High risk pending retention sample "
                "retest and a review of blend uniformity data for the batch."
            ),
        },
    },
    {
        "complaint_number": "CMP-2026-0003",
        "status": "Under Investigation",
        "complaint_source": "Customer Portal",
        "customer_name": "Aurex Pharma Distribution Ltd",
        "product_name": "Metformin Hydrochloride Tablets IP 500 mg",
        "product_category": "FDF",
        "product_strength": "500 mg",
        "batch_number": "MF-2426-088",
        "manufacturing_date": date(2026, 2, 11),
        "expiry_date": date(2028, 1, 31),
        "quantity_affected": 60,
        "quantity_uom": "tablets",
        "complaint_type": "Contamination - Foreign Matter",
        "complaint_date": date(2026, 7, 9),
        "description": (
            "Pharmacy reported dark grey specks embedded in the surface of six "
            "tablets from a single 10x10 blister carton. Specks did not dislodge "
            "on gentle brushing. Affected carton returned to the depot."
        ),
        "initial_severity": "Major",
        "priority": "High",
    },
    {
        "complaint_number": "CMP-2026-0004",
        "status": "Pending Triage",
        "complaint_source": "Email",
        "customer_name": "MedSupply Kenya Ltd",
        "product_name": "Amoxicillin Trihydrate API",
        "product_category": "API",
        "product_strength": "Compacted, EP grade",
        "batch_number": "AMX-2559-021",
        "manufacturing_date": date(2025, 11, 26),
        "expiry_date": date(2027, 11, 25),
        "quantity_affected": 50,
        "quantity_uom": "kg",
        "complaint_type": "Appearance / Colour Change",
        "complaint_date": date(2026, 6, 21),
        "description": (
            "Two of four drums showed a pale yellow tint against the usual off-white "
            "on opening. Container seals were intact. Customer noted the consignment "
            "was held at the port for eleven days during a heatwave."
        ),
        "initial_severity": "Major",
        "priority": "Medium",
    },
    {
        "complaint_number": "CMP-2026-0005",
        "status": "CAPA Initiated",
        "complaint_source": "Regulatory Authority",
        "customer_name": "Continental Rx Wholesale",
        "product_name": "Cefixime Dispersible Tablets 200 mg",
        "product_category": "FDF",
        "product_strength": "200 mg",
        "batch_number": "CFX-2603-142",
        "manufacturing_date": date(2026, 3, 30),
        "expiry_date": date(2028, 3, 29),
        "quantity_affected": 1200,
        "quantity_uom": "tablets",
        "complaint_type": "Labelling Error",
        "complaint_date": date(2026, 6, 5),
        "description": (
            "Cartons of 200 mg strength found bearing 100 mg strength labels on the "
            "outer carton while the blister foil correctly stated 200 mg. Identified "
            "during a routine market surveillance inspection."
        ),
        "initial_severity": "Critical",
        "priority": "Urgent",
        "assessment": {
            "risk_level": "Critical",
            "risk_score": 92,
            "risk_rationale": (
                "Strength mislabelling on distributed product creates a direct "
                "overdose pathway: a patient or dispenser following the carton "
                "would administer double the intended dose."
            ),
            "patient_safety_impact": (
                "Potential two-fold overdose in a paediatric dispersible presentation. "
                "Credible risk of serious harm."
            ),
            "gmp_impact": "Packaging line clearance, label reconciliation, artwork change control.",
            "regulatory_reportable": True,
            "regulatory_rationale": (
                "Mislabelling of strength on distributed finished product is a "
                "reportable quality defect and meets the Field Alert Report "
                "criteria under 21 CFR 314.81(b)(1)(ii)."
            ),
            "recall_consideration": "Class I / Class II recall of lot CFX-2603-142 to be evaluated immediately.",
            "summary": (
                "A market surveillance inspection identified cartons of Cefixime "
                "Dispersible Tablets 200 mg, batch CFX-2603-142, bearing 100 mg "
                "strength labels while the blister foil stated the correct strength. "
                "Approximately 1,200 tablets are affected. Assessed as Critical with "
                "a credible two-fold overdose pathway; the batch is reportable and a "
                "recall decision is under evaluation."
            ),
        },
    },
    {
        "complaint_number": "CMP-2026-0006",
        "status": "Under Investigation",
        "complaint_source": "Phone Call",
        "customer_name": "HealthFirst Hospitals Group",
        "product_name": "Ondansetron Injection IP 2 mg/mL",
        "product_category": "FDF",
        "product_strength": "2 mg/mL, 2 mL ampoule",
        "batch_number": "OND-2531-055",
        "manufacturing_date": date(2025, 10, 14),
        "expiry_date": date(2027, 10, 13),
        "quantity_affected": 18,
        "quantity_uom": "ampoules",
        "complaint_type": "Particulate Matter",
        "complaint_date": date(2026, 7, 2),
        "description": (
            "Hospital pharmacy observed floating white particulate on visual "
            "inspection of ampoules prior to administration. Eighteen ampoules from "
            "one carton affected. No product was administered to any patient."
        ),
        "initial_severity": "Critical",
        "priority": "Urgent",
    },
]


def seed() -> None:
    init_db()
    db = SessionLocal()
    try:
        existing = {c.complaint_number for c in db.query(Complaint).all()}
        created = 0

        for record in SEED_COMPLAINTS:
            data = dict(record)
            assessment_data = data.pop("assessment", None)
            if data["complaint_number"] in existing:
                continue

            complaint = Complaint(**data)
            db.add(complaint)
            db.flush()

            if assessment_data:
                db.add(
                    AIAssessment(
                        complaint_id=complaint.id,
                        models_used={"seed": "historical record"},
                        **assessment_data,
                    )
                )
            db.add(
                AuditLog(
                    entity_type="complaint",
                    entity_id=complaint.id,
                    action="complaint.created",
                    actor="system.seed",
                    actor_kind="human",
                    details={"complaint_number": complaint.complaint_number},
                )
            )
            created += 1

        db.commit()
        total = db.query(Complaint).count()
        print(f"Seeded {created} new complaint(s). {total} on file.")
        if created == 0:
            print("(Database already contained the seed records -- nothing to do.)")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
