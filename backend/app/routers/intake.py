"""AI Complaint Intake Assistant endpoints.

Two steps rather than one, on purpose:

  POST /api/intake/document  -> reads the file, returns the text immediately
  POST /api/intake/analyze   -> runs the LangGraph pipeline, streams progress

Splitting them means the user gets confirmation that their 8-page PDF was read
in ~200ms instead of staring at a spinner for the whole agent run, and the
"paste text" path reuses the identical analysis endpoint with no branching.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Iterator
from typing import Any

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.agent.graph import PIPELINE, intake_graph
from app.config import settings
from app.services.document import UnsupportedDocument, extract_text

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/intake", tags=["intake"])


class AnalyzeRequest(BaseModel):
    text: str
    document_name: str | None = None
    # Whatever the reviewer has already typed into the form. Sent so the agent
    # can fill only the blanks and leave human entries untouched.
    prefilled: dict[str, Any] | None = None
    existing_complaint_id: str | None = None


def _sse(payload: dict) -> str:
    """Encode one Server-Sent Event. `default=str` handles date objects."""
    return f"data: {json.dumps(payload, default=str)}\n\n"


@router.post("/document")
async def read_document(file: UploadFile = File(...)) -> dict:
    """Extract plain text from an uploaded complaint document."""
    data = await file.read()
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds the {settings.max_upload_mb} MB limit.",
        )
    try:
        text = extract_text(file.filename or "upload", data)
    except UnsupportedDocument as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return {
        "document_name": file.filename,
        "text": text,
        "characters": len(text),
        "size_bytes": len(data),
    }


def _stream_analysis(request: AnalyzeRequest) -> Iterator[str]:
    """Drive the graph and translate each superstep into progress events.

    Uses `stream_mode="values"`, which hands back the full accumulated state
    after every superstep. New entries in `state["log"]` are exactly the nodes
    that just finished, so the progress bar is driven by the graph itself rather
    than by a timer pretending to be one.
    """
    yield _sse({"type": "pipeline", "stages": PIPELINE})
    yield _sse({"type": "progress", "progress": 6, "message": "Starting AI intake pipeline..."})

    initial = {
        "source_text": request.text,
        "document_name": request.document_name,
        "prefilled": request.prefilled or {},
        "existing_complaint_id": request.existing_complaint_id,
        "log": [],
        "warnings": [],
        "errors": [],
        "models_used": {},
        "total_latency_ms": 0,
    }

    final: dict[str, Any] = {}
    seen_logs = 0
    highest = 6

    try:
        for state in intake_graph.stream(initial, stream_mode="values"):
            final = state
            entries = state.get("log") or []
            for entry in entries[seen_logs:]:
                # Parallel branches finish in arbitrary order, so clamp the bar
                # to be monotonic -- a progress bar that goes backwards reads as
                # a bug even when the run is healthy.
                highest = max(highest, int(entry.get("progress", highest)))
                yield _sse(
                    {
                        "type": "progress",
                        "node": entry.get("node"),
                        "progress": highest,
                        "message": entry.get("message"),
                    }
                )
            seen_logs = len(entries)
    except Exception as exc:  # noqa: BLE001
        logger.exception("Intake graph failed")
        yield _sse({"type": "error", "message": f"Analysis failed: {exc}"})
        return

    form = final.get("form") or {}
    result = {
        "type": "result",
        "data": {
            "form": form,
            "confidence": final.get("confidence") or {},
            "evidence": final.get("evidence") or {},
            "warnings": final.get("warnings") or [],
            "errors": final.get("errors") or [],
            "source_text": request.text,
            "document_name": request.document_name,
            "assessment": {
                "completeness": final.get("completeness") or {},
                "duplicates": final.get("duplicates") or [],
                "risk": final.get("risk") or {},
                "root_causes": final.get("root_causes") or [],
                "investigation_questions": final.get("investigation_questions") or [],
                "capa": final.get("capa") or {},
                "summary": final.get("summary") or "",
                "models_used": final.get("models_used") or {},
                "latency_ms": final.get("total_latency_ms") or 0,
            },
        },
    }
    yield _sse(result)
    yield _sse({"type": "done"})


@router.post("/analyze")
def analyze(request: AnalyzeRequest) -> StreamingResponse:
    """Run the intake agent, streaming progress as Server-Sent Events."""
    if len(request.text.strip()) < 20:
        raise HTTPException(
            status_code=422,
            detail="Please provide at least 20 characters of complaint text.",
        )
    return StreamingResponse(
        _stream_analysis(request),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            # Stops nginx from buffering the stream into one lump on deploy.
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/pipeline")
def pipeline() -> dict:
    """The stage list, so the UI can render the checklist before a run starts."""
    return {"stages": PIPELINE}
