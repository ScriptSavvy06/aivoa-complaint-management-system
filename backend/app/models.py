"""SQLAlchemy ORM models."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone

from sqlalchemy import JSON, Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.domain import ComplaintStatus


def _uuid() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Complaint(Base):
    """One customer complaint record -- mirrors the 'Log Customer Complaint' form."""

    __tablename__ = "complaints"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    complaint_number: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    status: Mapped[str] = mapped_column(
        String(32), default=ComplaintStatus.PENDING_TRIAGE.value, index=True
    )

    # 1. Origin & customer details
    complaint_source: Mapped[str | None] = mapped_column(String(64))
    customer_name: Mapped[str | None] = mapped_column(String(255), index=True)

    # 2. Product & batch identification
    product_name: Mapped[str | None] = mapped_column(String(255), index=True)
    product_category: Mapped[str | None] = mapped_column(String(32))
    product_strength: Mapped[str | None] = mapped_column(String(128))
    batch_number: Mapped[str | None] = mapped_column(String(128), index=True)
    manufacturing_date: Mapped[date | None] = mapped_column(Date)
    expiry_date: Mapped[date | None] = mapped_column(Date)
    quantity_affected: Mapped[float | None] = mapped_column(Float)
    quantity_uom: Mapped[str | None] = mapped_column(String(16), default="kg")

    # 3. Complaint details
    complaint_type: Mapped[str | None] = mapped_column(String(96), index=True)
    complaint_date: Mapped[date | None] = mapped_column(Date, index=True)
    description: Mapped[str | None] = mapped_column(Text)

    # 4. Initial assessment & priority
    initial_severity: Mapped[str | None] = mapped_column(String(16), index=True)
    priority: Mapped[str | None] = mapped_column(String(16), index=True)

    # Provenance -- what the AI saw, so a reviewer can trace any extracted value
    # back to its source (ALCOA+ "Attributable" and "Original").
    source_document_name: Mapped[str | None] = mapped_column(String(255))
    source_text: Mapped[str | None] = mapped_column(Text)
    extraction_confidence: Mapped[dict | None] = mapped_column(JSON)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_now, onupdate=_now
    )

    assessments: Mapped[list[AIAssessment]] = relationship(
        back_populates="complaint",
        cascade="all, delete-orphan",
        order_by="AIAssessment.created_at.desc()",
    )
    messages: Mapped[list[ChatMessage]] = relationship(
        back_populates="complaint", cascade="all, delete-orphan"
    )

    @property
    def latest_assessment(self) -> AIAssessment | None:
        return self.assessments[0] if self.assessments else None


class AIAssessment(Base):
    """Output of one full LangGraph run against a complaint.

    Stored as an append-only series rather than overwritten so that a re-run
    never destroys the assessment a reviewer may already have acted on.
    """

    __tablename__ = "ai_assessments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    complaint_id: Mapped[str] = mapped_column(
        ForeignKey("complaints.id", ondelete="CASCADE"), index=True
    )

    risk_level: Mapped[str | None] = mapped_column(String(16))
    risk_score: Mapped[int | None] = mapped_column(Integer)  # 0-100
    risk_rationale: Mapped[str | None] = mapped_column(Text)
    patient_safety_impact: Mapped[str | None] = mapped_column(Text)
    gmp_impact: Mapped[str | None] = mapped_column(Text)

    regulatory_reportable: Mapped[bool | None] = mapped_column()
    regulatory_rationale: Mapped[str | None] = mapped_column(Text)
    recall_consideration: Mapped[str | None] = mapped_column(Text)

    summary: Mapped[str | None] = mapped_column(Text)
    completeness: Mapped[dict | None] = mapped_column(JSON)
    duplicates: Mapped[list | None] = mapped_column(JSON)
    root_causes: Mapped[list | None] = mapped_column(JSON)
    capa: Mapped[dict | None] = mapped_column(JSON)
    investigation_questions: Mapped[list | None] = mapped_column(JSON)

    models_used: Mapped[dict | None] = mapped_column(JSON)
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    complaint: Mapped[Complaint] = relationship(back_populates="assessments")


class ChatMessage(Base):
    """Copilot conversation, scoped to a complaint when one exists."""

    __tablename__ = "chat_messages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    complaint_id: Mapped[str | None] = mapped_column(
        ForeignKey("complaints.id", ondelete="CASCADE"), index=True
    )
    session_id: Mapped[str | None] = mapped_column(String(64), index=True)
    role: Mapped[str] = mapped_column(String(16))  # user | assistant
    content: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    complaint: Mapped[Complaint | None] = relationship(back_populates="messages")


class AuditLog(Base):
    """Append-only audit trail.

    A pharma QMS has to answer "who changed what, when, and why" (21 CFR Part 11
    / EU GMP Annex 11). Every write goes through here, and AI-authored values are
    attributed to the model that produced them rather than to a human.
    """

    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    entity_type: Mapped[str] = mapped_column(String(32), index=True)
    entity_id: Mapped[str | None] = mapped_column(String(36), index=True)
    action: Mapped[str] = mapped_column(String(64))
    actor: Mapped[str] = mapped_column(String(128), default="qa.reviewer")
    actor_kind: Mapped[str] = mapped_column(String(16), default="human")  # human | ai
    details: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
