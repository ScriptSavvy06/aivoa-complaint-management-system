"""Tests for the JSON extractor that guards every structured LLM call.

Small instruct models wrap their output in prose and code fences, and a naive
`find('{')` / `rfind('}')` slice breaks the moment a complaint description
itself contains a brace. These are the exact shapes gemma2-9b-it produces.
"""

from app.services.llm import extract_json_object


def test_bare_object():
    assert extract_json_object('{"batch_number": "MF-2426-088"}') == {
        "batch_number": "MF-2426-088"
    }


def test_markdown_fence():
    raw = '```json\n{"risk_level": "Critical", "risk_score": 92}\n```'
    assert extract_json_object(raw) == {"risk_level": "Critical", "risk_score": 92}


def test_prose_before_and_after():
    raw = 'Sure! Here is the extraction:\n{"customer_name": "Aurex"}\nLet me know if you need more.'
    assert extract_json_object(raw) == {"customer_name": "Aurex"}


def test_nested_objects_are_balanced_correctly():
    raw = '{"capa": {"corrective_actions": ["a"], "nested": {"deep": 1}}, "ok": true}'
    parsed = extract_json_object(raw)
    assert parsed["capa"]["nested"]["deep"] == 1
    assert parsed["ok"] is True


def test_braces_inside_a_string_do_not_end_the_object():
    raw = '{"description": "Operator wrote {see annexure} on the record", "n": 2}'
    parsed = extract_json_object(raw)
    assert parsed["description"] == "Operator wrote {see annexure} on the record"
    assert parsed["n"] == 2


def test_escaped_quote_inside_a_string():
    raw = '{"description": "Label read \\"200 mg\\" incorrectly", "n": 1}'
    assert extract_json_object(raw)["n"] == 1


def test_trailing_object_after_the_first_is_ignored():
    raw = '{"first": 1}\n{"second": 2}'
    assert extract_json_object(raw) == {"first": 1}


def test_no_json_returns_none():
    assert extract_json_object("I am unable to process this request.") is None


def test_malformed_json_returns_none_rather_than_raising():
    assert extract_json_object('{"unclosed": "value"') is None
