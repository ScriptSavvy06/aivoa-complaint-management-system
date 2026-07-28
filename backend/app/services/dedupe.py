"""Duplicate complaint detection.

Intentionally *not* an LLM call. Duplicate detection has to be deterministic and
explainable -- a QA reviewer needs to see "same batch number, same defect,
filed 4 days apart", not "the model felt these were similar". It also has to be
cheap, because it runs on every intake.

The scoring is additive and weighted by how much each signal actually implies a
duplicate. Batch number dominates: two complaints on the same lot of the same
product are the same investigation until proven otherwise.
"""

from __future__ import annotations

import re
from datetime import date

from rapidfuzz import fuzz
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import Complaint

# Score contribution per signal. Tuned so that batch + product alone reaches the
# "possible" band, and batch + product + same defect type reaches "likely".
W_BATCH = 45
W_PRODUCT = 18
W_CUSTOMER = 10
W_TYPE = 12
W_DESCRIPTION = 20
W_RECENCY = 5

REPORT_THRESHOLD = 55
LIKELY = 82
POSSIBLE = 68


def _norm(value: str | None) -> str:
    """Strip formatting noise so 'BN-2026/0451' and 'bn20260451' compare equal."""
    return re.sub(r"[^a-z0-9]", "", (value or "").lower())


def _label(score: int) -> str:
    if score >= LIKELY:
        return "Likely duplicate"
    if score >= POSSIBLE:
        return "Possible duplicate"
    return "Related complaint"


def _candidates(db: Session, draft: dict, exclude_id: str | None) -> list[Complaint]:
    """Narrow the search before scoring, so this stays O(candidates) not O(table)."""
    filters = []
    if draft.get("batch_number"):
        filters.append(Complaint.batch_number.ilike(f"%{draft['batch_number']}%"))
    if draft.get("product_name"):
        filters.append(Complaint.product_name.ilike(f"%{draft['product_name']}%"))
    if draft.get("customer_name"):
        filters.append(Complaint.customer_name.ilike(f"%{draft['customer_name']}%"))

    stmt = select(Complaint)
    if filters:
        stmt = stmt.where(or_(*filters))
    if exclude_id:
        stmt = stmt.where(Complaint.id != exclude_id)
    stmt = stmt.order_by(Complaint.created_at.desc()).limit(200)

    rows = list(db.execute(stmt).scalars())
    if rows or not filters:
        return rows

    # Nothing matched on identifiers -- fall back to a recent window so a
    # re-worded complaint about the same defect can still surface.
    fallback = select(Complaint).order_by(Complaint.created_at.desc()).limit(100)
    if exclude_id:
        fallback = fallback.where(Complaint.id != exclude_id)
    return list(db.execute(fallback).scalars())


def _score(draft: dict, existing: Complaint) -> tuple[int, list[str]]:
    score = 0
    matched: list[str] = []

    draft_batch, existing_batch = _norm(draft.get("batch_number")), _norm(existing.batch_number)
    if draft_batch and draft_batch == existing_batch:
        score += W_BATCH
        matched.append(f"Identical batch/lot {existing.batch_number}")

    if draft.get("product_name") and existing.product_name:
        if fuzz.token_set_ratio(draft["product_name"], existing.product_name) >= 85:
            score += W_PRODUCT
            matched.append(f"Same product ({existing.product_name})")

    if draft.get("customer_name") and existing.customer_name:
        if fuzz.token_set_ratio(draft["customer_name"], existing.customer_name) >= 85:
            score += W_CUSTOMER
            matched.append(f"Same customer ({existing.customer_name})")

    if draft.get("complaint_type") and draft["complaint_type"] == existing.complaint_type:
        score += W_TYPE
        matched.append(f"Same complaint type ({existing.complaint_type})")

    if draft.get("description") and existing.description:
        similarity = round(fuzz.token_set_ratio(draft["description"], existing.description))
        if similarity >= 60:
            score += round(W_DESCRIPTION * (similarity / 100))
            matched.append(f"Narrative similarity {similarity}%")

    draft_date, existing_date = draft.get("complaint_date"), existing.complaint_date
    if isinstance(draft_date, date) and existing_date:
        if abs((draft_date - existing_date).days) <= 30:
            score += W_RECENCY
            matched.append("Filed within 30 days")

    return min(score, 100), matched


def find_duplicates(
    db: Session, draft: dict, exclude_id: str | None = None, limit: int = 3
) -> list[dict]:
    """Return the strongest duplicate candidates, highest score first."""
    results = []
    for existing in _candidates(db, draft, exclude_id):
        score, matched = _score(draft, existing)
        if score < REPORT_THRESHOLD or not matched:
            continue
        results.append(
            {
                "complaint_id": existing.id,
                "complaint_number": existing.complaint_number,
                "score": score,
                "label": _label(score),
                "status": existing.status,
                "product_name": existing.product_name,
                "batch_number": existing.batch_number,
                "complaint_type": existing.complaint_type,
                "complaint_date": existing.complaint_date.isoformat()
                if existing.complaint_date
                else None,
                "matched_on": matched,
            }
        )

    results.sort(key=lambda r: r["score"], reverse=True)
    return results[:limit]
