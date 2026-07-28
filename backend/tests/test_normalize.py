"""Tests for the layer that stands between the LLM and the database.

These matter more than they look. Everything here is a case where a plausible
model output would otherwise become a wrong value in a regulated record.
"""

from datetime import date

import pytest

from app.domain import ComplaintType, Severity
from app.services.normalize import (
    _is_own_organisation,
    clean_str,
    coerce_enum,
    normalize_form,
    parse_date,
    parse_quantity,
)


class TestCleanStr:
    @pytest.mark.parametrize(
        "value", ["", "N/A", "none", "NULL", "not specified", "  unknown  ", "-"]
    )
    def test_nullish_becomes_none(self, value):
        assert clean_str(value) is None

    def test_real_value_survives_with_whitespace_trimmed(self):
        assert clean_str("  MF-2426-088 ") == "MF-2426-088"


class TestParseDate:
    def test_iso(self):
        assert parse_date("2026-02-11") == date(2026, 2, 11)

    def test_numeric_dates_are_day_first(self):
        # 03/06/2026 is 3 June on an Indian or EU batch record, not 6 March.
        assert parse_date("03/06/2026") == date(2026, 6, 3)

    def test_written_month(self):
        assert parse_date("21 July 2026") == date(2026, 7, 21)
        assert parse_date("11-Feb-2026") == date(2026, 2, 11)

    def test_month_year_only_anchors_to_first(self):
        assert parse_date("April 2028") == date(2028, 4, 1)

    @pytest.mark.parametrize("value", ["sometime last month", "", None, "N/A"])
    def test_unparseable_returns_none_rather_than_guessing(self, value):
        assert parse_date(value) is None


class TestParseQuantity:
    @pytest.mark.parametrize(
        "text,expected",
        [
            ("250 kg", (250.0, "kg")),
            ("1,200 tablets", (1200.0, "tablets")),
            ("18 ampoules", (18.0, "ampoules")),
            ("75", (75.0, None)),
        ],
    )
    def test_splits_number_and_unit(self, text, expected):
        assert parse_quantity(text) == expected

    def test_no_number_returns_nones(self):
        assert parse_quantity("several drums") == (None, None)


class TestCoerceEnum:
    def test_exact_match(self):
        assert (
            coerce_enum("Out of Specification (OOS)", ComplaintType)
            == ComplaintType.OOS.value
        )

    def test_case_insensitive(self):
        assert coerce_enum("critical", Severity) == "Critical"

    def test_fuzzy_variant_snaps_to_vocabulary(self):
        assert coerce_enum("Foreign matter contamination", ComplaintType) == (
            ComplaintType.FOREIGN_MATTER.value
        )

    def test_out_of_vocabulary_is_dropped_not_forced(self):
        # A hallucinated category must not be coerced onto an unrelated real one:
        # a mis-trended complaint is worse than a blank field.
        assert coerce_enum("Customer was rude on the phone", ComplaintType) is None


class TestNormalizeForm:
    def test_full_extraction_is_typed_correctly(self):
        form, warnings = normalize_form(
            {
                "customer_name": "Meridian Healthcare",
                "product_name": "Metformin Hydrochloride Tablets IP 500 mg",
                "batch_number": "MF-2426-088",
                "manufacturing_date": "11/02/2026",
                "expiry_date": "2028-01-31",
                "quantity_affected": "11 tablets",
                "complaint_type": "foreign matter",
                "initial_severity": "Major",
            }
        )
        assert form["manufacturing_date"] == date(2026, 2, 11)
        assert form["expiry_date"] == date(2028, 1, 31)
        assert form["quantity_affected"] == 11.0
        assert form["quantity_uom"] == "tablets"
        assert form["complaint_type"] == ComplaintType.FOREIGN_MATTER.value
        assert warnings == []

    def test_expiry_before_manufacture_clears_both_and_warns(self):
        form, warnings = normalize_form(
            {"manufacturing_date": "2028-01-31", "expiry_date": "2026-02-11"}
        )
        assert form["manufacturing_date"] is None
        assert form["expiry_date"] is None
        assert any("not before expiry" in w for w in warnings)

    def test_future_complaint_date_is_cleared(self):
        form, warnings = normalize_form({"complaint_date": "2099-01-01"})
        assert form["complaint_date"] is None
        assert any("future" in w for w in warnings)

    def test_our_own_name_is_never_accepted_as_the_customer(self):
        # Complaint letters are addressed to the manufacturer, so the model
        # regularly returns the addressee. The site cannot be its own
        # complainant, so the value is cleared for the reviewer to supply.
        form, warnings = normalize_form(
            {"customer_name": "AIVOA Pharmaceuticals Limited"}
        )
        assert form["customer_name"] is None
        assert any("addressed to us" in w for w in warnings)

    def test_a_genuine_customer_is_not_cleared(self):
        form, warnings = normalize_form({"customer_name": "Vertex Biosciences SA"})
        assert form["customer_name"] == "Vertex Biosciences SA"
        assert warnings == []


class TestOwnOrganisationGuard:
    @pytest.mark.parametrize(
        "name", ["AIVOA Pharmaceuticals Limited", "AIVOA Pharmaceuticals Ltd", "Aivoa Pharma"]
    )
    def test_matches_our_own_name_through_legal_suffix_variation(self, name):
        assert _is_own_organisation(name) is True

    @pytest.mark.parametrize(
        "name",
        [
            "Vertex Biosciences SA",
            "Meridian Healthcare Retail Chain",
            "Baltic Formulations OU",
            "Nordwind Pharma GmbH",
            # The shared words here are all legal suffixes and industry noise;
            # stripping them is what stops this matching.
            "Zenith Healthcare Distributors Pvt Ltd",
        ],
    )
    def test_does_not_over_match_unrelated_companies(self, name):
        assert _is_own_organisation(name) is False
