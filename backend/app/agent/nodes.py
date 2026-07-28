"""LangGraph node implementations.

Each node is a pure-ish function of the state: it does one thing, returns only
the keys it owns, and records a log entry that the SSE layer turns into the
progress bar the user sees. Errors are captured into `state["errors"]` rather
than raised, so one failing analysis step degrades the result instead of losing
the extraction the user was actually waiting for.
"""

from __future__ import annotations

import json
import logging
from datetime import date

from app.agent import prompts
from app.agent.state import IntakeState
from app.database import SessionLocal
from app.domain import (
    MANDATORY_FIELDS,
    RECOMMENDED_FIELDS,
    RiskLevel,
    default_priority_for,
)
from app.services import dedupe
from app.services.llm import LLMUnavailable, chat_json
from app.services.normalize import coerce_enum, normalize_form

logger = logging.getLogger(__name__)

# Character budgets. gemma2-9b-it has an 8k context window, so the extraction
# call gets the tighter budget; the 70B reasoning calls can afford more.
EXTRACT_CHAR_LIMIT = 8000
CONTEXT_CHAR_LIMIT = 6000


def _log(node: str, progress: int, message: str) -> dict:
    return {"log": [{"node": node, "progress": progress, "message": message}]}


def _truncate(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[:limit] + "\n\n[... document truncated for model context ...]"


def _render_form(form: dict) -> str:
    """Render the current form state as readable key: value lines for a prompt."""
    lines = []
    for key, value in form.items():
        if value in (None, "", []):
            continue
        label = key.replace("_", " ").title()
        if isinstance(value, date):
            value = value.isoformat()
        lines.append(f"{label}: {value}")
    return "\n".join(lines) or "(no fields captured)"


def _complaint_context(state: IntakeState, include_source: bool = True) -> str:
    parts = ["=== COMPLAINT RECORD ===", _render_form(state.get("form", {}))]

    if state.get("duplicates"):
        parts.append("\n=== PRIOR RELATED COMPLAINTS ON FILE ===")
        for dup in state["duplicates"]:
            parts.append(
                f"- {dup['complaint_number']} ({dup['label']}, {dup['score']}% match, "
                f"status {dup['status']}): {dup['complaint_type']} on batch "
                f"{dup['batch_number']} dated {dup['complaint_date']}"
            )

    completeness = state.get("completeness") or {}
    if completeness.get("missing_mandatory"):
        parts.append(
            "\n=== MISSING MANDATORY FIELDS ===\n"
            + ", ".join(completeness["missing_mandatory"])
        )

    if include_source and state.get("source_text"):
        parts.append("\n=== ORIGINAL COMPLAINT TEXT ===")
        parts.append(_truncate(state["source_text"], CONTEXT_CHAR_LIMIT))

    return "\n".join(parts)


# ---------------------------------------------------------------------------
# 1. Extraction
# ---------------------------------------------------------------------------
def extract_fields(state: IntakeState) -> dict:
    """Pull structured form fields out of the raw complaint text."""
    source = state.get("source_text", "")
    if len(source.strip()) < 20:
        return {
            "errors": ["The supplied text is too short to extract a complaint from."],
            **_log("extract", 100, "No usable complaint text supplied."),
        }

    try:
        data, model, latency = chat_json(
            prompts.extraction_prompt(),
            f"COMPLAINT DOCUMENT:\n\n{_truncate(source, EXTRACT_CHAR_LIMIT)}",
            tier="fast",
        )
    except LLMUnavailable as exc:
        logger.exception("Extraction failed")
        return {
            "errors": [f"Field extraction failed: {exc}"],
            **_log("extract", 30, "Field extraction failed."),
        }

    confidence = data.pop("confidence", {}) or {}
    evidence = data.pop("evidence", {}) or {}
    filled = sum(1 for v in data.values() if v not in (None, "", []))

    return {
        "raw_extraction": data,
        "confidence": {k: float(v) for k, v in confidence.items() if isinstance(v, (int, float))},
        "evidence": {k: str(v) for k, v in evidence.items() if v},
        "models_used": {"extraction": model},
        "total_latency_ms": latency,
        **_log("extract", 32, f"Extracted {filled} fields from the document."),
    }


# ---------------------------------------------------------------------------
# 2. Normalisation
# ---------------------------------------------------------------------------
def normalize(state: IntakeState) -> dict:
    """Validate and coerce the extraction, then merge it under any human input."""
    raw = state.get("raw_extraction") or {}
    form, warnings = normalize_form(raw)

    # A severity without a priority is a half-triaged complaint; apply the
    # site's standing rule rather than leaving the reviewer to derive it.
    if form.get("initial_severity") and not form.get("priority"):
        form["priority"] = default_priority_for(form["initial_severity"])
        warnings.append(
            f"Priority defaulted to {form['priority']} from severity "
            f"{form['initial_severity']}."
        )

    # Anything the reviewer already typed wins. The assistant fills blanks; it
    # does not overwrite a human's entry.
    overridden = []
    for key, value in (state.get("prefilled") or {}).items():
        if value not in (None, "", []) and key in form:
            if form.get(key) not in (None, "", []) and str(form[key]) != str(value):
                overridden.append(key)
            form[key] = value
    if overridden:
        warnings.append(
            "Kept your existing values for: " + ", ".join(sorted(overridden))
        )

    dropped = [
        k for k in ("complaint_type", "complaint_source", "initial_severity")
        if raw.get(k) and not form.get(k)
    ]
    if dropped:
        warnings.append(
            "These values were outside the approved vocabulary and were left "
            "blank for manual selection: " + ", ".join(dropped)
        )

    populated = sum(1 for v in form.values() if v not in (None, "", []))
    return {
        "form": form,
        "warnings": warnings,
        **_log("normalize", 42, f"Validated and normalised {populated} fields."),
    }


# ---------------------------------------------------------------------------
# 3a. Completeness (parallel branch)
# ---------------------------------------------------------------------------
def completeness_check(state: IntakeState) -> dict:
    """Deterministic mandatory-field check, plus an LLM judgement on the narrative."""
    form = state.get("form") or {}

    missing_mandatory = [
        label for key, label in MANDATORY_FIELDS.items()
        if form.get(key) in (None, "", [])
    ]
    missing_recommended = [
        label for key, label in RECOMMENDED_FIELDS.items()
        if form.get(key) in (None, "", [])
    ]

    total = len(MANDATORY_FIELDS) + len(RECOMMENDED_FIELDS)
    present = total - len(missing_mandatory) - len(missing_recommended)
    score = round(present / total * 100)

    result = {
        "score": score,
        "missing_mandatory": missing_mandatory,
        "missing_recommended": missing_recommended,
        "ready_for_investigation": not missing_mandatory,
        "narrative_quality": None,
        "gaps": [],
        "customer_follow_up": [],
    }

    payload = {"models_used": {}, "total_latency_ms": 0}
    try:
        judgement, model, latency = chat_json(
            prompts.completeness_prompt(),
            _complaint_context(state)
            + "\n\n=== DETERMINISTIC CHECK ===\nMissing mandatory fields: "
            + (", ".join(missing_mandatory) or "none"),
            tier="fast",
        )
        result["narrative_quality"] = judgement.get("narrative_quality")
        result["gaps"] = judgement.get("gaps") or []
        result["customer_follow_up"] = judgement.get("customer_follow_up") or []
        # The hard check has the final say: an LLM cannot declare a record ready
        # while a field required by 21 CFR 211.198 is still blank.
        result["ready_for_investigation"] = bool(
            judgement.get("ready_for_investigation")
        ) and not missing_mandatory
        payload = {"models_used": {"completeness": model}, "total_latency_ms": latency}
    except LLMUnavailable as exc:
        logger.warning("Completeness judgement unavailable: %s", exc)
        payload["errors"] = [f"Narrative completeness review unavailable: {exc}"]

    message = (
        f"Completeness {score}% - all mandatory fields present."
        if not missing_mandatory
        else f"Completeness {score}% - {len(missing_mandatory)} mandatory field(s) missing."
    )
    return {"completeness": result, **payload, **_log("check_completeness", 58, message)}


# ---------------------------------------------------------------------------
# 3b. Duplicate detection (parallel branch)
# ---------------------------------------------------------------------------
def duplicate_scan(state: IntakeState) -> dict:
    """Search existing complaint files for the same event."""
    form = state.get("form") or {}
    db = SessionLocal()
    try:
        matches = dedupe.find_duplicates(
            db, form, exclude_id=state.get("existing_complaint_id")
        )
    except Exception as exc:  # noqa: BLE001 -- never block intake on this
        logger.exception("Duplicate scan failed")
        return {
            "duplicates": [],
            "errors": [f"Duplicate scan failed: {exc}"],
            **_log("scan_duplicates", 58, "Duplicate scan unavailable."),
        }
    finally:
        db.close()

    if matches:
        top = matches[0]
        message = (
            f"{len(matches)} related complaint(s) on file - "
            f"closest is {top['complaint_number']} at {top['score']}%."
        )
    else:
        message = "No duplicate or related complaints found."

    return {"duplicates": matches, **_log("scan_duplicates", 62, message)}


# ---------------------------------------------------------------------------
# 4. Risk assessment (fan-in)
# ---------------------------------------------------------------------------
def risk_assessment(state: IntakeState) -> dict:
    """Classify risk, using duplicate history as an aggravating factor."""
    try:
        data, model, latency = chat_json(
            prompts.risk_prompt(), _complaint_context(state), tier="heavy",
            temperature=0.15,
        )
    except LLMUnavailable as exc:
        logger.exception("Risk assessment failed")
        return {
            "risk": {},
            "errors": [f"Risk assessment failed: {exc}"],
            **_log("assess_risk", 78, "Risk assessment unavailable."),
        }

    level = coerce_enum(data.get("risk_level"), RiskLevel) or RiskLevel.MEDIUM.value

    score = data.get("risk_score")
    try:
        score = max(0, min(100, int(score)))
    except (TypeError, ValueError):
        score = {"Critical": 90, "High": 72, "Medium": 50, "Low": 20}[level]

    # Keep the score and the label consistent. The label is the one a human acts
    # on, so when the model contradicts itself the band wins over the number.
    bands = {"Critical": (85, 100), "High": (65, 84), "Medium": (35, 64), "Low": (0, 34)}
    low, high = bands[level]
    if not low <= score <= high:
        score = (low + high) // 2

    data["risk_level"] = level
    data["risk_score"] = score

    return {
        "risk": data,
        "models_used": {"risk": model},
        "total_latency_ms": latency,
        **_log("assess_risk", 80, f"Risk classified as {level} ({score}/100)."),
    }


# ---------------------------------------------------------------------------
# 5. Root cause + CAPA
# ---------------------------------------------------------------------------
def root_cause_capa(state: IntakeState) -> dict:
    """Propose ranked root cause hypotheses and a CAPA skeleton."""
    risk = state.get("risk") or {}
    context = _complaint_context(state)
    if risk:
        context += (
            "\n\n=== RISK ASSESSMENT ===\n"
            f"Level: {risk.get('risk_level')} ({risk.get('risk_score')}/100)\n"
            f"Rationale: {risk.get('rationale')}\n"
            f"GMP impact: {risk.get('gmp_impact')}"
        )

    try:
        data, model, latency = chat_json(
            prompts.rca_capa_prompt(), context, tier="heavy", temperature=0.25
        )
    except LLMUnavailable as exc:
        logger.exception("Root cause / CAPA failed")
        return {
            "root_causes": [],
            "capa": {},
            "errors": [f"Root cause and CAPA recommendation failed: {exc}"],
            **_log("rca_capa", 92, "Root cause analysis unavailable."),
        }

    causes = data.get("root_causes") or []
    return {
        "root_causes": causes,
        "capa": data.get("capa") or {},
        "investigation_questions": data.get("investigation_questions") or [],
        "models_used": {"root_cause_capa": model},
        "total_latency_ms": latency,
        **_log("rca_capa", 92, f"Proposed {len(causes)} root cause hypotheses and a CAPA plan."),
    }


# ---------------------------------------------------------------------------
# 6. Summary
# ---------------------------------------------------------------------------
def summarize(state: IntakeState) -> dict:
    """Write the management summary that heads the complaint file."""
    risk = state.get("risk") or {}
    context = (
        _complaint_context(state, include_source=False)
        + "\n\n=== ASSESSMENT ===\n"
        + json.dumps(
            {
                "risk_level": risk.get("risk_level"),
                "risk_score": risk.get("risk_score"),
                "rationale": risk.get("rationale"),
                "patient_safety_impact": risk.get("patient_safety_impact"),
                "regulatory_reportable": risk.get("regulatory_reportable"),
                "immediate_actions": risk.get("immediate_actions"),
                "top_root_cause": (state.get("root_causes") or [{}])[0].get("hypothesis"),
            },
            indent=2,
            default=str,
        )
    )

    try:
        data, model, latency = chat_json(
            prompts.summary_prompt(), context, tier="fast", temperature=0.2
        )
    except LLMUnavailable as exc:
        logger.warning("Summary failed: %s", exc)
        return {
            "summary": "",
            "errors": [f"Summary generation failed: {exc}"],
            **_log("summarize", 100, "Analysis complete (summary unavailable)."),
        }

    return {
        "summary": (data.get("summary") or "").strip(),
        "models_used": {"summary": model},
        "total_latency_ms": latency,
        **_log("summarize", 100, "Analysis complete."),
    }
