"""Validate and normalize Copilot-supplied form field edits.

Ensures that edits conform to the application's contracts and cannot corrupt
the complaint record with invalid data.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from app.schemas import ComplaintFormData
from app.services.normalize import (
    clean_str,
    coerce_enum,
    parse_date,
    parse_quantity,
)
from app.domain import (
    ComplaintSource,
    ComplaintType,
    Priority,
    ProductCategory,
    Severity,
)


# Allowlist of fields that can be edited via Copilot
EDITABLE_FIELDS = {
    "complaint_source",
    "customer_name",
    "product_name",
    "product_category",
    "product_strength",
    "batch_number",
    "manufacturing_date",
    "expiry_date",
    "quantity_affected",
    "quantity_uom",
    "complaint_type",
    "complaint_date",
    "description",
    "initial_severity",
    "priority",
}


def validate_and_normalize_edits(
    raw_edits: dict[str, Any] | None,
) -> tuple[dict[str, Any], dict[str, float]] | None:
    """
    Validate and normalize Copilot edits.

    Returns (cleaned_edits, confidence) or None if edits are empty/invalid.

    Applies the same normalization as the extraction pipeline:
    - Dates are parsed day-first and converted to ISO
    - Enums are coerced to vocabulary
    - Quantities are split into number + unit
    - Strings are trimmed
    - Unknown fields are dropped
    - Invalid values become None (preserving the field but leaving it blank)
    """
    if not raw_edits or not isinstance(raw_edits, dict):
        return None

    cleaned: dict[str, Any] = {}
    confidence: dict[str, float] = {}

    for field, value in raw_edits.items():
        # Only allow known fields
        if field not in EDITABLE_FIELDS:
            continue

        # Skip None/empty
        if value is None or value == "":
            continue

        normalized, conf = _normalize_field(field, value)
        if normalized is not None:
            cleaned[field] = normalized
            confidence[field] = conf
        elif field in raw_edits and raw_edits[field] is not None:
            # Field had a value but normalization failed
            # Drop it rather than silently corrupting
            pass

    return (cleaned, confidence) if cleaned else None


def _normalize_field(field: str, value: Any) -> tuple[Any, float]:
    """
    Normalize a single field value.

    Returns (normalized_value, confidence_0_to_1) where confidence is
    1.0 for unambiguous values, lower for interpreted/fuzzy ones.
    """

    # String fields: trim whitespace
    if field in ("customer_name", "product_name", "product_strength", "batch_number", "description"):
        text = clean_str(value)
        if text:
            return text, 0.95 if str(value).strip() == text else 0.85
        return None, 0.0

    # Complaint source enum
    if field == "complaint_source":
        result = coerce_enum(value, ComplaintSource, threshold=75)
        return (result, 0.95) if result else (None, 0.0)

    # Product category enum
    if field == "product_category":
        result = coerce_enum(value, ProductCategory, threshold=80)
        return (result, 0.95) if result else (None, 0.0)

    # Complaint type enum
    if field == "complaint_type":
        result = coerce_enum(value, ComplaintType, threshold=75)
        return (result, 0.9) if result else (None, 0.0)

    # Severity enum
    if field == "initial_severity":
        result = coerce_enum(value, Severity, threshold=80)
        return (result, 0.95) if result else (None, 0.0)

    # Priority enum
    if field == "priority":
        result = coerce_enum(value, Priority, threshold=80)
        return (result, 0.95) if result else (None, 0.0)

    # Date fields
    if field in ("manufacturing_date", "expiry_date", "complaint_date"):
        parsed = parse_date(value)
        if parsed:
            return parsed, 0.95 if isinstance(value, str) and "-" in value else 0.85
        return None, 0.0

    # Quantity handling
    if field == "quantity_affected":
        if isinstance(value, (int, float)):
            try:
                qty = float(value)
                if qty > 0:
                    return qty, 1.0
            except (ValueError, TypeError):
                pass
        else:
            text = clean_str(value)
            if text:
                qty, _ = parse_quantity(text)
                if qty and qty > 0:
                    return qty, 0.9
        return None, 0.0

    # Unit of measure
    if field == "quantity_uom":
        text = clean_str(value)
        if text:
            # Accept any reasonable UOM string
            if len(text) <= 16:  # Match model constraint
                return text, 0.95
        return None, 0.0

    return None, 0.0
