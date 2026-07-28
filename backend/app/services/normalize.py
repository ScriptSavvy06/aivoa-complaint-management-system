"""Coerce free-form LLM output into the strict types the database expects.

The extraction prompt asks for ISO dates and exact vocabulary terms, and the
model usually complies -- but "usually" is not a contract. Everything the model
emits passes through here before it reaches the form, so a hallucinated
complaint type or a `12-Mar-26` date becomes either a valid value or an honest
null, never a silent corruption of the record.
"""

from __future__ import annotations

import logging
import re
from datetime import date, datetime

from dateutil import parser as date_parser
from rapidfuzz import fuzz, process

from app.config import settings
from app.domain import (
    ComplaintSource,
    ComplaintType,
    Priority,
    ProductCategory,
    Severity,
    StrEnum,
)

logger = logging.getLogger(__name__)

_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}")
_NULLISH = {"", "n/a", "na", "none", "null", "unknown", "not specified", "not provided",
            "not mentioned", "tbd", "-", "--", "awaiting ai extraction..."}


def clean_str(value: object) -> str | None:
    """Collapse the many ways a model says 'I don't know' into None."""
    if value is None:
        return None
    text = str(value).strip()
    if text.lower() in _NULLISH:
        return None
    return text or None


def parse_date(value: object) -> date | None:
    """Parse a date from anything a complaint document might contain.

    Ambiguous numeric dates are read day-first: pharmaceutical batch records in
    India and the EU write 03/06/2026 as 3 June, and reading it as 6 March would
    put an expiry date in the wrong quarter.
    """
    text = clean_str(value)
    if not text:
        return None

    if _ISO_DATE.match(text):
        try:
            return datetime.strptime(text[:10], "%Y-%m-%d").date()
        except ValueError:
            pass

    # "MM/YYYY" or "Mar-2026" -- common on expiry labels, which carry no day.
    # Convention on a pharma label is that the product is good through the end
    # of the stated month, so anchor to the first and let the reviewer confirm.
    try:
        parsed = date_parser.parse(text, dayfirst=True, default=datetime(2000, 1, 1))
        return parsed.date()
    except (ValueError, OverflowError, TypeError):
        logger.debug("Unparseable date: %r", text)
        return None


def parse_quantity(value: object) -> tuple[float | None, str | None]:
    """Split '250 kg' / '1,200 tablets' into a number and a unit of measure."""
    text = clean_str(value)
    if text is None:
        return None, None
    if isinstance(value, (int, float)):
        return float(value), None

    match = re.search(r"(\d[\d,]*\.?\d*)", text)
    if not match:
        return None, None
    try:
        quantity = float(match.group(1).replace(",", ""))
    except ValueError:
        return None, None

    unit = text[match.end() :].strip(" .,:;")
    unit = re.sub(r"^(of|x)\s+", "", unit, flags=re.I)
    return quantity, (unit[:16] or None)


def coerce_enum(value: object, enum_cls: type[StrEnum], threshold: int = 78) -> str | None:
    """Snap a model-supplied label onto the controlled vocabulary.

    Exact match first, then fuzzy -- so "OOS", "out-of-spec" and "Out of
    Specification" all land on the one term that trending reports group by.
    Below the threshold we return None rather than force a wrong category,
    because a mis-trended complaint is worse than a blank field a human fills in.
    """
    text = clean_str(value)
    if text is None:
        return None

    options = enum_cls.values()
    for option in options:
        if text.lower() == option.lower():
            return option

    # `processor` is required: token_set_ratio compares tokens literally, so
    # without folding case "foreign matter" and "Contamination - Foreign Matter"
    # share no tokens at all and score far below the threshold.
    match = process.extractOne(
        text, options, scorer=fuzz.token_set_ratio, processor=str.lower
    )
    if match and match[1] >= threshold:
        logger.debug("Coerced %r -> %r (score %s)", text, match[0], match[1])
        return match[0]

    logger.info("Dropped out-of-vocabulary value %r for %s", text, enum_cls.__name__)
    return None


def _is_own_organisation(name: str) -> bool:
    """True when a name refers to the site running this QMS.

    Compared on the distinctive words only: legal suffixes (Limited, GmbH, Pvt,
    Ltd) are shared by half the pharmaceutical industry, so leaving them in
    makes every company look like a partial match for every other.
    """
    site = clean_str(settings.site_organisation)
    if not site:
        return False

    noise = {"limited", "ltd", "llc", "inc", "plc", "pvt", "private", "gmbh",
             "sa", "ag", "bv", "nv", "oy", "ou", "as", "co", "company",
             "pharmaceuticals", "pharma", "laboratories", "labs", "healthcare"}

    def core(value: str) -> str:
        words = re.findall(r"[a-z0-9]+", value.lower())
        distinctive = [w for w in words if w not in noise]
        return " ".join(distinctive or words)

    site_core, name_core = core(site), core(name)
    if not site_core or not name_core:
        return False
    return fuzz.token_set_ratio(site_core, name_core) >= 90


def normalize_form(raw: dict) -> tuple[dict, list[str]]:
    """Normalise a raw extraction dict. Returns (clean_fields, warnings)."""
    warnings: list[str] = []
    out: dict = {}

    out["complaint_source"] = coerce_enum(raw.get("complaint_source"), ComplaintSource)

    # A complaint letter is addressed to the manufacturer, so the model
    # regularly returns the addressee -- us -- as the complainant. Prompting
    # against it is unreliable; the invariant is not. Blank it and let the
    # completeness check pull the reviewer's attention to the field.
    out["customer_name"] = clean_str(raw.get("customer_name"))
    if out["customer_name"] and _is_own_organisation(out["customer_name"]):
        warnings.append(
            f"Extracted customer name '{out['customer_name']}' matches this site "
            "and was cleared -- the complaint is addressed to us, not from us. "
            "Please enter the complaining organisation."
        )
        out["customer_name"] = None

    out["product_name"] = clean_str(raw.get("product_name"))
    out["product_category"] = coerce_enum(raw.get("product_category"), ProductCategory)
    out["product_strength"] = clean_str(raw.get("product_strength"))
    out["batch_number"] = clean_str(raw.get("batch_number"))

    out["manufacturing_date"] = parse_date(raw.get("manufacturing_date"))
    out["expiry_date"] = parse_date(raw.get("expiry_date"))
    out["complaint_date"] = parse_date(raw.get("complaint_date"))

    quantity, unit = parse_quantity(raw.get("quantity_affected"))
    out["quantity_affected"] = quantity
    out["quantity_uom"] = clean_str(raw.get("quantity_uom")) or unit or "kg"

    out["complaint_type"] = coerce_enum(raw.get("complaint_type"), ComplaintType)
    out["description"] = clean_str(raw.get("description"))
    out["initial_severity"] = coerce_enum(raw.get("initial_severity"), Severity)
    out["priority"] = coerce_enum(raw.get("priority"), Priority)

    # --- cross-field sanity checks -----------------------------------------
    mfg, exp = out["manufacturing_date"], out["expiry_date"]
    if mfg and exp and mfg >= exp:
        warnings.append(
            f"Manufacturing date ({mfg}) is not before expiry date ({exp}); "
            "both were cleared for manual entry."
        )
        out["manufacturing_date"] = out["expiry_date"] = None

    today = date.today()
    if out["complaint_date"] and out["complaint_date"] > today:
        warnings.append(
            f"Complaint date ({out['complaint_date']}) is in the future; cleared."
        )
        out["complaint_date"] = None

    if exp and mfg and (exp - mfg).days > 365 * 10:
        warnings.append("Shelf life exceeds 10 years -- please verify the dates.")

    return out, warnings
