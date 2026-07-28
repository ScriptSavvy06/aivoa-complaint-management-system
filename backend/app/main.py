"""FastAPI application entry point."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import init_db
from app.domain import (
    ComplaintSource,
    ComplaintStatus,
    ComplaintType,
    Priority,
    ProductCategory,
    Severity,
)
from app.routers import complaints, copilot, intake

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-8s %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    logger.info("Database ready")
    if not settings.groq_api_key or settings.groq_api_key.startswith("gsk_replace"):
        logger.warning(
            "GROQ_API_KEY is not configured -- AI endpoints will return 503. "
            "Copy backend/.env.example to backend/.env and add your key."
        )
    else:
        logger.info(
            "Model routing: fast=%s heavy=%s",
            settings.groq_model_fast,
            settings.groq_model_heavy,
        )
    yield


app = FastAPI(
    title="AIVOA QMS - Customer Complaint Management",
    description=(
        "AI-powered customer complaint intake for pharmaceutical (API & FDF) "
        "manufacturing. FastAPI + LangGraph + Groq."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(complaints.router)
app.include_router(intake.router)
app.include_router(copilot.router)


@app.get("/api/health", tags=["meta"])
def health() -> dict:
    return {
        "status": "ok",
        "llm_configured": bool(
            settings.groq_api_key and not settings.groq_api_key.startswith("gsk_replace")
        ),
        "models": {
            "fast": settings.groq_model_fast,
            "heavy": settings.groq_model_heavy,
        },
    }


@app.get("/api/vocabularies", tags=["meta"])
def vocabularies() -> dict:
    """Drive the form's dropdowns from the same lists the agent is bound to.

    The UI never hardcodes these. If a new complaint type is added to the
    controlled vocabulary, the dropdown and the LLM prompt both pick it up
    without a frontend change -- they cannot drift apart.
    """
    return {
        "complaint_source": ComplaintSource.values(),
        "product_category": ProductCategory.values(),
        "complaint_type": ComplaintType.values(),
        "initial_severity": Severity.values(),
        "priority": Priority.values(),
        "status": ComplaintStatus.values(),
    }
