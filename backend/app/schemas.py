"""Pydantic request/response contracts."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


# --------------------------------------------------------------------------
# The form
# --------------------------------------------------------------------------
class ComplaintFormData(BaseModel):
    """Exactly the fields rendered in 'Log Customer Complaint'.

    This one model is reused three ways: it is what the LLM must emit, what the
    frontend posts, and what gets persisted -- so the extraction contract and the
    form can never silently drift apart.
    """

    complaint_source: str | None = None
    customer_name: str | None = None

    product_name: str | None = None
    product_category: str | None = None
    product_strength: str | None = None
    batch_number: str | None = None
    manufacturing_date: date | None = None
    expiry_date: date | None = None
    quantity_affected: float | None = None
    quantity_uom: str | None = "kg"

    complaint_type: str | None = None
    complaint_date: date | None = None
    description: str | None = None

    initial_severity: str | None = None
    priority: str | None = None


class ComplaintCreate(ComplaintFormData):
    status: str | None = None
    source_document_name: str | None = None
    source_text: str | None = None
    extraction_confidence: dict[str, Any] | None = None
    # When the intake assistant already produced an assessment, the client
    # hands it back on save so the AI work is persisted with the complaint
    # instead of being re-computed (and re-billed) server-side.
    assessment: dict[str, Any] | None = None


class ComplaintUpdate(ComplaintFormData):
    status: str | None = None


class AssessmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    risk_level: str | None = None
    risk_score: int | None = None
    risk_rationale: str | None = None
    patient_safety_impact: str | None = None
    gmp_impact: str | None = None
    regulatory_reportable: bool | None = None
    regulatory_rationale: str | None = None
    recall_consideration: str | None = None
    summary: str | None = None
    completeness: dict[str, Any] | None = None
    duplicates: list[Any] | None = None
    root_causes: list[Any] | None = None
    capa: dict[str, Any] | None = None
    investigation_questions: list[Any] | None = None
    models_used: dict[str, Any] | None = None
    latency_ms: int | None = None
    created_at: datetime


class ComplaintOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    complaint_number: str
    status: str

    complaint_source: str | None = None
    customer_name: str | None = None
    product_name: str | None = None
    product_category: str | None = None
    product_strength: str | None = None
    batch_number: str | None = None
    manufacturing_date: date | None = None
    expiry_date: date | None = None
    quantity_affected: float | None = None
    quantity_uom: str | None = None
    complaint_type: str | None = None
    complaint_date: date | None = None
    description: str | None = None
    initial_severity: str | None = None
    priority: str | None = None

    source_document_name: str | None = None
    extraction_confidence: dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime

    assessment: AssessmentOut | None = None


class ComplaintListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    complaint_number: str
    status: str
    customer_name: str | None = None
    product_name: str | None = None
    batch_number: str | None = None
    complaint_type: str | None = None
    complaint_date: date | None = None
    initial_severity: str | None = None
    priority: str | None = None
    created_at: datetime


# --------------------------------------------------------------------------
# Intake
# --------------------------------------------------------------------------
class IntakeTextRequest(BaseModel):
    text: str = Field(min_length=10)
    document_name: str | None = None


class CopilotRequest(BaseModel):
    question: str = Field(min_length=1)
    complaint_id: str | None = None
    # Un-saved form state from the UI, so the copilot can answer about a draft
    # that does not exist in the database yet.
    draft: dict[str, Any] | None = None
    source_text: str | None = None
    assessment: dict[str, Any] | None = None
    history: list[dict[str, str]] | None = None


class CopilotResponse(BaseModel):
    answer: str
    model: str
    edits: dict[str, Any] | None = None
    edit_confidence: dict[str, float] | None = None


# --------------------------------------------------------------------------
# SSE envelope
# --------------------------------------------------------------------------
class StreamEvent(BaseModel):
    """One server-sent event emitted while the LangGraph run progresses."""

    type: Literal["progress", "partial", "result", "error"]
    node: str | None = None
    progress: int | None = None
    message: str | None = None
    data: dict[str, Any] | None = None
