"""Controlled vocabularies for the Customer Complaint module.

In a validated QMS these lists live in master data and are change-controlled --
free text here would break trending (21 CFR 211.198 requires complaint files to
be reviewable, and EU GMP Chapter 8 requires periodic complaint trending).
We therefore constrain the LLM to these exact values and reject anything else,
rather than letting the model invent a category that nothing can be trended on.
"""

from enum import Enum


class StrEnum(str, Enum):
    """str-backed enum so values serialise straight to JSON."""

    @classmethod
    def values(cls) -> list[str]:
        return [m.value for m in cls]


class ComplaintSource(StrEnum):
    EMAIL = "Email"
    PHONE = "Phone Call"
    CUSTOMER_PORTAL = "Customer Portal"
    DISTRIBUTOR = "Distributor"
    FIELD_SALES = "Field Sales Representative"
    REGULATORY = "Regulatory Authority"
    WRITTEN = "Written Letter"
    INTERNAL = "Internal Escalation"


class ProductCategory(StrEnum):
    """API = Active Pharmaceutical Ingredient, FDF = Finished Dosage Form."""

    API = "API"
    FDF = "FDF"
    INTERMEDIATE = "Intermediate"
    EXCIPIENT = "Excipient"


class ComplaintType(StrEnum):
    FOREIGN_MATTER = "Contamination - Foreign Matter"
    CROSS_CONTAMINATION = "Contamination - Cross Product"
    MICROBIAL = "Microbial Contamination"
    PARTICULATE = "Particulate Matter"
    OOS = "Out of Specification (OOS)"
    ASSAY_POTENCY = "Assay / Potency Failure"
    IMPURITY = "Impurity / Degradation Product"
    DISSOLUTION = "Dissolution Failure"
    APPEARANCE = "Appearance / Colour Change"
    ODOUR = "Odour Change"
    PHYSICAL_DEFECT = "Physical Defect (Chipping / Capping / Breakage)"
    PACKAGING = "Packaging Defect"
    LABELLING = "Labelling Error"
    CONTAINER_CLOSURE = "Container Closure Integrity"
    QUANTITY = "Short Shipment / Quantity Discrepancy"
    TRANSIT = "Transit / Shipping Damage"
    DOCUMENTATION = "Documentation / CoA Error"
    ADVERSE_EVENT = "Adverse Event Associated"
    EFFICACY = "Lack of Efficacy"
    OTHER = "Other"


class Severity(StrEnum):
    """Classification per ICH Q9 risk language, as used in complaint triage."""

    CRITICAL = "Critical"
    MAJOR = "Major"
    MINOR = "Minor"


class Priority(StrEnum):
    URGENT = "Urgent"
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"


class ComplaintStatus(StrEnum):
    DRAFT = "Draft"
    PENDING_TRIAGE = "Pending Triage"
    UNDER_INVESTIGATION = "Under Investigation"
    CAPA_INITIATED = "CAPA Initiated"
    PENDING_CLOSURE = "Pending Closure"
    CLOSED = "Closed"


class RiskLevel(StrEnum):
    CRITICAL = "Critical"
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"


# Fields the QA reviewer must have before a complaint can leave "Pending Triage".
# Derived from 21 CFR 211.198(b)(1): the written record must include the name and
# strength of the drug product, lot number, name of complainant, nature of the
# complaint, and the date the complaint was received.
MANDATORY_FIELDS: dict[str, str] = {
    "customer_name": "Customer Name",
    "product_name": "Product Name",
    "batch_number": "Batch / Lot Number",
    "complaint_type": "Complaint Type",
    "complaint_date": "Complaint Date",
    "description": "Detailed Complaint Description",
}

# Strongly recommended -- absence does not block triage but weakens the
# investigation, so the completeness checker flags them separately.
RECOMMENDED_FIELDS: dict[str, str] = {
    "complaint_source": "Complaint Source",
    "product_strength": "Product Strength / Grade",
    "manufacturing_date": "Manufacturing Date",
    "expiry_date": "Expiry Date",
    "quantity_affected": "Quantity Affected",
    "initial_severity": "Initial Severity",
    "priority": "Priority",
}


def default_priority_for(severity: str | None) -> str:
    """House rule used when the model gives a severity but no priority."""
    return {
        Severity.CRITICAL.value: Priority.URGENT.value,
        Severity.MAJOR.value: Priority.HIGH.value,
        Severity.MINOR.value: Priority.LOW.value,
    }.get(severity or "", Priority.MEDIUM.value)
