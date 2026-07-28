"""Complaint CRUD, audit trail and dashboard statistics.

Note there is no DELETE endpoint. A complaint file in a GxP system is a
regulated record -- 21 CFR 211.198 requires it to be retained and reviewable.
Records are superseded by status changes, never removed, and every write lands
in the audit trail with the actor that made it.
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.domain import ComplaintStatus
from app.models import AIAssessment, AuditLog, Complaint
from app.schemas import (
    ComplaintCreate,
    ComplaintListItem,
    ComplaintOut,
    ComplaintUpdate,
)
from app.services import dedupe

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/complaints", tags=["complaints"])

FORM_FIELDS = (
    "complaint_source", "customer_name", "product_name", "product_category",
    "product_strength", "batch_number", "manufacturing_date", "expiry_date",
    "quantity_affected", "quantity_uom", "complaint_type", "complaint_date",
    "description", "initial_severity", "priority",
)


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def next_complaint_number(db: Session) -> str:
    """Sequential, human-readable identifier: CMP-2026-0001."""
    year = datetime.now(timezone.utc).year
    prefix = f"CMP-{year}-"
    latest = db.execute(
        select(func.max(Complaint.complaint_number)).where(
            Complaint.complaint_number.like(f"{prefix}%")
        )
    ).scalar()
    sequence = int(latest.rsplit("-", 1)[1]) + 1 if latest else 1
    return f"{prefix}{sequence:04d}"


def audit(
    db: Session,
    entity_id: str | None,
    action: str,
    details: dict | None = None,
    actor: str = "qa.reviewer",
    actor_kind: str = "human",
    entity_type: str = "complaint",
) -> None:
    db.add(
        AuditLog(
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            actor=actor,
            actor_kind=actor_kind,
            details=details,
        )
    )


def _persist_assessment(db: Session, complaint: Complaint, payload: dict) -> AIAssessment:
    """Store one agent run against a complaint."""
    risk = payload.get("risk") or {}
    assessment = AIAssessment(
        complaint_id=complaint.id,
        risk_level=risk.get("risk_level"),
        risk_score=risk.get("risk_score"),
        risk_rationale=risk.get("rationale"),
        patient_safety_impact=risk.get("patient_safety_impact"),
        gmp_impact=risk.get("gmp_impact"),
        regulatory_reportable=risk.get("regulatory_reportable"),
        regulatory_rationale=risk.get("regulatory_rationale"),
        recall_consideration=risk.get("recall_consideration"),
        summary=payload.get("summary"),
        completeness=payload.get("completeness"),
        duplicates=payload.get("duplicates"),
        root_causes=payload.get("root_causes"),
        capa=payload.get("capa"),
        investigation_questions=payload.get("investigation_questions"),
        models_used=payload.get("models_used"),
        latency_ms=payload.get("latency_ms"),
    )
    db.add(assessment)
    return assessment


def _to_out(complaint: Complaint) -> ComplaintOut:
    out = ComplaintOut.model_validate(complaint)
    latest = complaint.latest_assessment
    if latest is not None:
        out.assessment = latest  # type: ignore[assignment]
    return out


def _get_or_404(db: Session, complaint_id: str) -> Complaint:
    complaint = db.get(Complaint, complaint_id)
    if complaint is None:
        raise HTTPException(status_code=404, detail="Complaint not found")
    return complaint


def _serialisable(value: Any) -> Any:
    return value.isoformat() if isinstance(value, (date, datetime)) else value


# ---------------------------------------------------------------------------
# routes
# ---------------------------------------------------------------------------
@router.post("", response_model=ComplaintOut, status_code=201)
def create_complaint(payload: ComplaintCreate, db: Session = Depends(get_db)) -> ComplaintOut:
    complaint = Complaint(
        complaint_number=next_complaint_number(db),
        status=payload.status or ComplaintStatus.PENDING_TRIAGE.value,
        source_document_name=payload.source_document_name,
        source_text=payload.source_text,
        extraction_confidence=payload.extraction_confidence,
        **{f: getattr(payload, f) for f in FORM_FIELDS},
    )
    db.add(complaint)
    db.flush()

    ai_fields = sorted((payload.extraction_confidence or {}).keys())
    audit(
        db,
        complaint.id,
        "complaint.created",
        {
            "complaint_number": complaint.complaint_number,
            "source_document": payload.source_document_name,
            "ai_populated_fields": ai_fields,
        },
    )
    if ai_fields:
        # Attribute the AI's contribution separately from the human's, so the
        # trail shows which values a reviewer accepted rather than authored.
        audit(
            db,
            complaint.id,
            "complaint.ai_prefill_accepted",
            {"fields": ai_fields},
            actor="langgraph.intake_agent",
            actor_kind="ai",
        )

    if payload.assessment:
        assessment = _persist_assessment(db, complaint, payload.assessment)
        db.flush()
        audit(
            db,
            complaint.id,
            "assessment.recorded",
            {
                "assessment_id": assessment.id,
                "risk_level": assessment.risk_level,
                "risk_score": assessment.risk_score,
                "models_used": assessment.models_used,
            },
            actor="langgraph.intake_agent",
            actor_kind="ai",
        )

    db.commit()
    db.refresh(complaint)
    return _to_out(complaint)


@router.get("", response_model=list[ComplaintListItem])
def list_complaints(
    db: Session = Depends(get_db),
    status: str | None = None,
    severity: str | None = None,
    search: str | None = None,
    limit: int = Query(50, le=200),
    offset: int = 0,
) -> list[ComplaintListItem]:
    stmt = select(Complaint)
    if status:
        stmt = stmt.where(Complaint.status == status)
    if severity:
        stmt = stmt.where(Complaint.initial_severity == severity)
    if search:
        like = f"%{search}%"
        stmt = stmt.where(
            Complaint.complaint_number.ilike(like)
            | Complaint.customer_name.ilike(like)
            | Complaint.product_name.ilike(like)
            | Complaint.batch_number.ilike(like)
        )
    stmt = stmt.order_by(Complaint.created_at.desc()).limit(limit).offset(offset)
    return list(db.execute(stmt).scalars())


@router.get("/stats")
def stats(db: Session = Depends(get_db)) -> dict:
    """Counters for the header strip."""
    total = db.execute(select(func.count(Complaint.id))).scalar() or 0

    by_status = dict(
        db.execute(
            select(Complaint.status, func.count(Complaint.id)).group_by(Complaint.status)
        ).all()
    )
    by_severity = dict(
        db.execute(
            select(Complaint.initial_severity, func.count(Complaint.id))
            .where(Complaint.initial_severity.is_not(None))
            .group_by(Complaint.initial_severity)
        ).all()
    )
    reportable = (
        db.execute(
            select(func.count(func.distinct(AIAssessment.complaint_id))).where(
                AIAssessment.regulatory_reportable.is_(True)
            )
        ).scalar()
        or 0
    )
    return {
        "total": total,
        "by_status": by_status,
        "by_severity": by_severity,
        "open": total - by_status.get(ComplaintStatus.CLOSED.value, 0),
        "regulatory_reportable": reportable,
    }


@router.post("/check-duplicates")
def check_duplicates(payload: dict, db: Session = Depends(get_db)) -> dict:
    """Live duplicate lookup, called while the reviewer is still typing."""
    draft = dict(payload or {})
    if isinstance(draft.get("complaint_date"), str):
        try:
            draft["complaint_date"] = date.fromisoformat(draft["complaint_date"])
        except ValueError:
            draft["complaint_date"] = None
    matches = dedupe.find_duplicates(db, draft, exclude_id=draft.get("id"))
    return {"duplicates": matches}


@router.get("/{complaint_id}", response_model=ComplaintOut)
def get_complaint(complaint_id: str, db: Session = Depends(get_db)) -> ComplaintOut:
    return _to_out(_get_or_404(db, complaint_id))


@router.patch("/{complaint_id}", response_model=ComplaintOut)
def update_complaint(
    complaint_id: str, payload: ComplaintUpdate, db: Session = Depends(get_db)
) -> ComplaintOut:
    complaint = _get_or_404(db, complaint_id)

    # Record the before/after of every field that actually moved. Storing the
    # diff rather than the whole record keeps the trail readable during an audit.
    changes: dict[str, dict] = {}
    for field, new_value in payload.model_dump(exclude_unset=True).items():
        old_value = getattr(complaint, field, None)
        if old_value != new_value:
            changes[field] = {
                "from": _serialisable(old_value),
                "to": _serialisable(new_value),
            }
            setattr(complaint, field, new_value)

    if changes:
        audit(db, complaint.id, "complaint.updated", {"changes": changes})
        db.commit()
        db.refresh(complaint)
    return _to_out(complaint)


@router.get("/{complaint_id}/audit")
def complaint_audit(complaint_id: str, db: Session = Depends(get_db)) -> list[dict]:
    _get_or_404(db, complaint_id)
    rows = db.execute(
        select(AuditLog)
        .where(AuditLog.entity_id == complaint_id)
        .order_by(AuditLog.created_at.asc())
    ).scalars()
    return [
        {
            "id": row.id,
            "action": row.action,
            "actor": row.actor,
            "actor_kind": row.actor_kind,
            "details": row.details,
            "created_at": row.created_at.isoformat(),
        }
        for row in rows
    ]


@router.post("/{complaint_id}/assessment", response_model=ComplaintOut)
def attach_assessment(
    complaint_id: str, payload: dict, db: Session = Depends(get_db)
) -> ComplaintOut:
    """Attach a fresh agent run to an existing complaint (re-assessment)."""
    complaint = _get_or_404(db, complaint_id)
    assessment = _persist_assessment(db, complaint, payload)
    db.flush()
    audit(
        db,
        complaint.id,
        "assessment.re_run",
        {"assessment_id": assessment.id, "risk_level": assessment.risk_level},
        actor="langgraph.intake_agent",
        actor_kind="ai",
    )
    db.commit()
    db.refresh(complaint)
    return _to_out(complaint)
