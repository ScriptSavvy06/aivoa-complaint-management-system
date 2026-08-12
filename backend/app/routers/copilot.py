"""AI Copilot chat -- the 'Ask me anything about this complaint' panel."""

from __future__ import annotations

import json
import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent.prompts import copilot_prompt
from app.database import get_db
from app.models import ChatMessage, Complaint
from app.schemas import CopilotRequest, CopilotResponse
from app.services.llm import LLMUnavailable, chat, extract_json_object
from app.services.copilot_edit import validate_and_normalize_edits

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/copilot", tags=["copilot"])

MAX_HISTORY_TURNS = 6


def _context_from_complaint(complaint: Complaint) -> str:
    fields = {
        "Complaint Number": complaint.complaint_number,
        "Status": complaint.status,
        "Source": complaint.complaint_source,
        "Customer": complaint.customer_name,
        "Product": complaint.product_name,
        "Category": complaint.product_category,
        "Strength/Grade": complaint.product_strength,
        "Batch/Lot": complaint.batch_number,
        "Manufactured": complaint.manufacturing_date,
        "Expiry": complaint.expiry_date,
        "Quantity Affected": complaint.quantity_affected,
        "Complaint Type": complaint.complaint_type,
        "Complaint Date": complaint.complaint_date,
        "Severity": complaint.initial_severity,
        "Priority": complaint.priority,
        "Description": complaint.description,
    }
    lines = [f"{k}: {v}" for k, v in fields.items() if v not in (None, "")]

    assessment = complaint.latest_assessment
    if assessment:
        lines.append("\n=== AI ASSESSMENT ON FILE ===")
        lines.append(f"Risk: {assessment.risk_level} ({assessment.risk_score}/100)")
        if assessment.risk_rationale:
            lines.append(f"Rationale: {assessment.risk_rationale}")
        if assessment.patient_safety_impact:
            lines.append(f"Patient safety: {assessment.patient_safety_impact}")
        if assessment.regulatory_reportable is not None:
            lines.append(f"Regulatory reportable: {assessment.regulatory_reportable}")
            if assessment.regulatory_rationale:
                lines.append(f"  -> {assessment.regulatory_rationale}")
        if assessment.root_causes:
            lines.append("Root cause hypotheses:")
            for cause in assessment.root_causes[:4]:
                if isinstance(cause, dict):
                    lines.append(
                        f"  - [{cause.get('likelihood')}] {cause.get('hypothesis')} "
                        f"({cause.get('category')})"
                    )
        if assessment.capa:
            lines.append(f"CAPA: {json.dumps(assessment.capa, default=str)}")
        if assessment.duplicates:
            lines.append(f"Related complaints: {json.dumps(assessment.duplicates, default=str)}")

    return "\n".join(lines)


def _context_from_draft(request: CopilotRequest) -> str:
    lines = []
    if request.draft:
        lines.append("=== UNSAVED DRAFT (not yet in the database) ===")
        lines += [
            f"{k.replace('_', ' ').title()}: {v}"
            for k, v in request.draft.items()
            if v not in (None, "", [])
        ]
    if request.assessment:
        lines.append("\n=== AI ASSESSMENT ===")
        lines.append(json.dumps(request.assessment, indent=2, default=str)[:6000])
    if request.source_text:
        lines.append("\n=== ORIGINAL COMPLAINT TEXT ===")
        lines.append(request.source_text[:5000])
    return "\n".join(lines)


@router.post("", response_model=CopilotResponse)
def ask(request: CopilotRequest, db: Session = Depends(get_db)) -> CopilotResponse:
    complaint: Complaint | None = None
    if request.complaint_id:
        complaint = db.get(Complaint, request.complaint_id)
        if complaint is None:
            raise HTTPException(status_code=404, detail="Complaint not found")

    context = (
        _context_from_complaint(complaint) if complaint else _context_from_draft(request)
    )
    if not context.strip():
        context = (
            "(No complaint has been loaded yet. Answer general pharmaceutical QMS "
            "questions, and say clearly that no complaint is currently open.)"
        )

    # Only the last few turns -- a side-panel Q&A does not need the whole
    # transcript, and trimming keeps latency and token spend predictable.
    history = ""
    for turn in (request.history or [])[-MAX_HISTORY_TURNS:]:
        role = "Reviewer" if turn.get("role") == "user" else "Copilot"
        history += f"{role}: {turn.get('content', '')}\n"

    user_message = (
        f"=== COMPLAINT CONTEXT ===\n{context}\n\n"
        + (f"=== RECENT CONVERSATION ===\n{history}\n" if history else "")
        + f"=== REVIEWER'S QUESTION ===\n{request.question}"
    )

    try:
        answer, model, _ = chat(
            copilot_prompt(), user_message, tier="heavy", temperature=0.3
        )
    except LLMUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    # Try to extract structured edits from the response
    edits = None
    edit_confidence = None
    answer_text = answer

    # First, try to parse as JSON (if the model returned structured format)
    parsed = extract_json_object(answer)
    if parsed and isinstance(parsed, dict) and "edits" in parsed:
        # Model returned structured format
        answer_text = parsed.get("answer", answer).strip()
        raw_edits = parsed.get("edits")
        if raw_edits:
            result = validate_and_normalize_edits(raw_edits)
            if result:
                edits, edit_confidence = result

    if complaint is not None:
        db.add(ChatMessage(complaint_id=complaint.id, role="user", content=request.question))
        db.add(ChatMessage(complaint_id=complaint.id, role="assistant", content=answer_text))
        db.commit()

    return CopilotResponse(
        answer=answer_text,
        model=model,
        edits=edits,
        edit_confidence=edit_confidence,
    )


@router.get("/history/{complaint_id}")
def history(complaint_id: str, db: Session = Depends(get_db)) -> list[dict]:
    rows = db.execute(
        select(ChatMessage)
        .where(ChatMessage.complaint_id == complaint_id)
        .order_by(ChatMessage.created_at.asc())
    ).scalars()
    return [
        {"role": r.role, "content": r.content, "created_at": r.created_at.isoformat()}
        for r in rows
    ]
