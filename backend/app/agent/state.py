"""Shared state for the intake graph.

Keys written by more than one node need an explicit reducer, because
`completeness` and `duplicate_scan` run as parallel branches -- without a
reducer LangGraph rejects the concurrent write instead of merging it.
"""

from __future__ import annotations

import operator
from typing import Annotated, Any

# Pydantic requires typing_extensions.TypedDict on Python < 3.12 -- the stdlib
# version does not carry enough runtime field metadata for schema generation,
# and LangGraph builds a pydantic model from this state class.
from typing_extensions import TypedDict


def merge_dicts(left: dict, right: dict) -> dict:
    return {**(left or {}), **(right or {})}


class LogEntry(TypedDict):
    node: str
    progress: int
    message: str


class IntakeState(TypedDict, total=False):
    # --- input ---------------------------------------------------------
    source_text: str
    document_name: str | None
    existing_complaint_id: str | None
    # A partially filled form from the UI. The agent treats human-entered
    # values as authoritative and never overwrites them.
    prefilled: dict[str, Any]

    # --- extraction ----------------------------------------------------
    raw_extraction: dict[str, Any]
    form: dict[str, Any]
    confidence: dict[str, float]
    evidence: dict[str, str]

    # --- analysis ------------------------------------------------------
    completeness: dict[str, Any]
    duplicates: list[dict[str, Any]]
    risk: dict[str, Any]
    root_causes: list[dict[str, Any]]
    investigation_questions: list[str]
    capa: dict[str, Any]
    summary: str

    # --- telemetry (written by several nodes -> reducers required) ------
    log: Annotated[list[LogEntry], operator.add]
    warnings: Annotated[list[str], operator.add]
    errors: Annotated[list[str], operator.add]
    models_used: Annotated[dict[str, str], merge_dicts]
    total_latency_ms: Annotated[int, operator.add]
