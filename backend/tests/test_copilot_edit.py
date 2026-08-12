"""Tests for Copilot-assisted field edits via validate_and_normalize_edits.

These tests ensure that user corrections provided via the Copilot are validated,
normalized, and cannot corrupt the complaint record.
"""

from datetime import date

import pytest

from app.services.copilot_edit import validate_and_normalize_edits


class TestValidateAndNormalizeEdits:
    """Test the edit validation and normalization pipeline."""

    def test_empty_edits_returns_none(self):
        assert validate_and_normalize_edits(None) is None
        assert validate_and_normalize_edits({}) is None

    def test_unknown_field_ignored(self):
        """Unknown fields are dropped; only known fields are updated."""
        result = validate_and_normalize_edits(
            {"batch_number": "BMX24602", "unknown_field": "value"}
        )
        assert result is not None
        edits, conf = result
        assert "batch_number" in edits
        assert "unknown_field" not in edits

    def test_batch_number_extracted(self):
        """Simple string field: batch number."""
        result = validate_and_normalize_edits({"batch_number": "BMX24602"})
        assert result is not None
        edits, conf = result
        assert edits["batch_number"] == "BMX24602"
        assert conf["batch_number"] > 0.9

    def test_customer_name_trimmed(self):
        """String fields are trimmed."""
        result = validate_and_normalize_edits({"customer_name": "  Apollo Pharmacy  "})
        assert result is not None
        edits, conf = result
        assert edits["customer_name"] == "Apollo Pharmacy"

    def test_quantity_as_integer(self):
        """Quantity can be a plain number."""
        result = validate_and_normalize_edits({"quantity_affected": 48})
        assert result is not None
        edits, conf = result
        assert edits["quantity_affected"] == 48.0
        assert conf["quantity_affected"] == 1.0

    def test_quantity_as_text_split(self):
        """Quantity can be text like '48 capsules'."""
        result = validate_and_normalize_edits({"quantity_affected": "48 capsules"})
        assert result is not None
        edits, conf = result
        # quantity_affected is the number, not the text with unit
        # The text parsing should extract just the number
        assert edits["quantity_affected"] == 48.0

    def test_quantity_uom_extracted(self):
        """Unit of measure from edits."""
        result = validate_and_normalize_edits({"quantity_uom": "capsules"})
        assert result is not None
        edits, conf = result
        assert edits["quantity_uom"] == "capsules"

    def test_quantity_and_uom_together(self):
        """Both quantity and unit can be edited."""
        result = validate_and_normalize_edits(
            {"quantity_affected": 48, "quantity_uom": "capsules"}
        )
        assert result is not None
        edits, conf = result
        assert edits["quantity_affected"] == 48.0
        assert edits["quantity_uom"] == "capsules"

    def test_date_parsed_iso(self):
        """ISO date format accepted."""
        result = validate_and_normalize_edits(
            {"manufacturing_date": "2026-02-11"}
        )
        assert result is not None
        edits, conf = result
        assert edits["manufacturing_date"] == date(2026, 2, 11)

    def test_date_parsed_day_first(self):
        """Dates are parsed day-first (pharmacy convention)."""
        result = validate_and_normalize_edits(
            {"expiry_date": "03/06/2026"}
        )
        assert result is not None
        edits, conf = result
        # 03/06/2026 should be 3 June, not 6 March
        assert edits["expiry_date"] == date(2026, 6, 3)

    def test_enum_complaint_type_exact_match(self):
        """Complaint type enum: exact match."""
        result = validate_and_normalize_edits(
            {"complaint_type": "Contamination - Foreign Matter"}
        )
        assert result is not None
        edits, conf = result
        assert edits["complaint_type"] == "Contamination - Foreign Matter"

    def test_enum_complaint_type_fuzzy_match(self):
        """Complaint type enum: fuzzy match."""
        result = validate_and_normalize_edits(
            {"complaint_type": "Foreign Matter"}
        )
        assert result is not None
        edits, conf = result
        # Should be snapped to controlled vocabulary
        assert edits["complaint_type"] == "Contamination - Foreign Matter"

    def test_enum_severity_exact_match(self):
        """Severity enum: exact match."""
        result = validate_and_normalize_edits(
            {"initial_severity": "Critical"}
        )
        assert result is not None
        edits, conf = result
        assert edits["initial_severity"] == "Critical"

    def test_enum_priority_exact_match(self):
        """Priority enum: exact match."""
        result = validate_and_normalize_edits(
            {"priority": "Urgent"}
        )
        assert result is not None
        edits, conf = result
        assert edits["priority"] == "Urgent"

    def test_enum_product_category(self):
        """Product category enum."""
        result = validate_and_normalize_edits(
            {"product_category": "FDF"}
        )
        assert result is not None
        edits, conf = result
        assert edits["product_category"] == "FDF"

    def test_invalid_enum_dropped(self):
        """Invalid enum values are dropped."""
        result = validate_and_normalize_edits(
            {"complaint_type": "COMPLETELY_INVALID_TYPE_XYZ"}
        )
        # Should return None because only invalid edits
        assert result is None

    def test_mixed_valid_invalid_fields(self):
        """Valid fields are kept, invalid ones dropped."""
        result = validate_and_normalize_edits(
            {
                "batch_number": "BMX24602",
                "complaint_type": "INVALID_XXX",
            }
        )
        assert result is not None
        edits, conf = result
        assert "batch_number" in edits
        assert "complaint_type" not in edits

    def test_negative_quantity_rejected(self):
        """Negative quantity is rejected."""
        result = validate_and_normalize_edits(
            {"quantity_affected": -48}
        )
        assert result is None

    def test_zero_quantity_rejected(self):
        """Zero quantity is rejected."""
        result = validate_and_normalize_edits(
            {"quantity_affected": 0}
        )
        assert result is None

    def test_null_value_ignored(self):
        """Null values are ignored."""
        result = validate_and_normalize_edits(
            {"batch_number": None, "customer_name": "Acme"}
        )
        assert result is not None
        edits, conf = result
        assert "batch_number" not in edits
        assert "customer_name" in edits

    def test_empty_string_ignored(self):
        """Empty strings are ignored."""
        result = validate_and_normalize_edits(
            {"batch_number": "", "customer_name": "Acme"}
        )
        assert result is not None
        edits, conf = result
        assert "batch_number" not in edits
        assert "customer_name" in edits

    def test_confidence_tracking(self):
        """Confidence is tracked for each field."""
        result = validate_and_normalize_edits(
            {"batch_number": "BMX24602", "quantity_affected": 48}
        )
        assert result is not None
        edits, conf = result
        assert "batch_number" in conf
        assert "quantity_affected" in conf
        assert conf["batch_number"] > 0.9
        assert conf["quantity_affected"] == 1.0

    def test_description_text(self):
        """Description field accepts text."""
        result = validate_and_normalize_edits(
            {
                "description": "The product arrived discolored and in broken packaging."
            }
        )
        assert result is not None
        edits, conf = result
        assert "discolored" in edits["description"]

    def test_product_name_string(self):
        """Product name is a string."""
        result = validate_and_normalize_edits(
            {"product_name": "amoxicillin capsules"}
        )
        assert result is not None
        edits, conf = result
        assert edits["product_name"] == "amoxicillin capsules"

    def test_product_strength_string(self):
        """Product strength is a string."""
        result = validate_and_normalize_edits(
            {"product_strength": "500 mg"}
        )
        assert result is not None
        edits, conf = result
        assert edits["product_strength"] == "500 mg"

    def test_complaint_source_enum(self):
        """Complaint source enum."""
        result = validate_and_normalize_edits(
            {"complaint_source": "Email"}
        )
        assert result is not None
        edits, conf = result
        assert edits["complaint_source"] == "Email"

    def test_multiple_fields_at_once(self):
        """Realistic: user edits batch, quantity, and unit together."""
        result = validate_and_normalize_edits(
            {
                "batch_number": "BMX24602",
                "quantity_affected": 48,
                "quantity_uom": "capsules",
            }
        )
        assert result is not None
        edits, conf = result
        assert edits["batch_number"] == "BMX24602"
        assert edits["quantity_affected"] == 48.0
        assert edits["quantity_uom"] == "capsules"
        assert len(edits) == 3
        assert len(conf) == 3

    def test_does_not_allow_arbitrary_database_columns(self):
        """Only complaint form fields can be edited; database fields rejected."""
        result = validate_and_normalize_edits(
            {
                "batch_number": "BMX24602",
                "id": "HACKED_ID",
                "complaint_number": "CMP-2099-9999",
            }
        )
        assert result is not None
        edits, conf = result
        assert "batch_number" in edits
        assert "id" not in edits
        assert "complaint_number" not in edits
