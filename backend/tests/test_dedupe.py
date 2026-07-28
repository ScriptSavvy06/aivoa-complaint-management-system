"""Tests for duplicate complaint detection.

Runs against an in-memory SQLite database rather than the real PostgreSQL, so
the scoring logic is verified without a container. The queries used by
`find_duplicates` (ilike, order_by, limit) are portable across both.
"""

from datetime import date

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import Complaint
from app.services.dedupe import find_duplicates

EXISTING = {
    "complaint_number": "CMP-2026-0003",
    "status": "Under Investigation",
    "customer_name": "Aurex Pharma Distribution Ltd",
    "product_name": "Metformin Hydrochloride Tablets IP 500 mg",
    "batch_number": "MF-2426-088",
    "complaint_type": "Contamination - Foreign Matter",
    "complaint_date": date(2026, 7, 9),
    "description": (
        "Pharmacy reported dark grey specks embedded in the surface of six "
        "tablets from a single blister carton."
    ),
}


@pytest.fixture
def db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    session.add(Complaint(**EXISTING))
    session.commit()
    yield session
    session.close()


def test_same_batch_and_defect_is_a_likely_duplicate(db):
    matches = find_duplicates(
        db,
        {
            "product_name": "Metformin Hydrochloride Tablets IP 500 mg",
            "batch_number": "MF-2426-088",
            "complaint_type": "Contamination - Foreign Matter",
            "description": "Dark grey to black specks embedded on the surface of tablets.",
            "complaint_date": date(2026, 7, 24),
        },
    )
    assert len(matches) == 1
    assert matches[0]["label"] == "Likely duplicate"
    assert matches[0]["score"] >= 82
    assert any("Identical batch" in reason for reason in matches[0]["matched_on"])


def test_batch_formatting_differences_still_match(db):
    # 'mf2426088' and 'MF-2426-088' are the same lot to a human, and must be to
    # the matcher too -- customers rarely transcribe the separators faithfully.
    matches = find_duplicates(
        db,
        {
            "product_name": "Metformin Hydrochloride Tablets IP 500 mg",
            "batch_number": "mf2426088",
            "complaint_type": "Contamination - Foreign Matter",
        },
    )
    assert matches and matches[0]["complaint_number"] == "CMP-2026-0003"


def test_different_product_and_batch_is_not_reported(db):
    matches = find_duplicates(
        db,
        {
            "product_name": "Cefixime Dispersible Tablets 200 mg",
            "batch_number": "CFX-2603-142",
            "complaint_type": "Labelling Error",
            "description": "Cartons bearing the wrong strength on the outer label.",
        },
    )
    assert matches == []


def test_exclude_id_prevents_a_record_matching_itself(db):
    existing = db.query(Complaint).one()
    matches = find_duplicates(
        db,
        {
            "product_name": existing.product_name,
            "batch_number": existing.batch_number,
            "complaint_type": existing.complaint_type,
            "description": existing.description,
        },
        exclude_id=existing.id,
    )
    assert matches == []
