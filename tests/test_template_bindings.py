from dotpart.templates.bindings import resolve_binding_value, resolve_template_text


def test_resolve_template_text_uses_record_fields_without_expression_evaluation() -> None:
    data = {
        "device_name": "iPhone 14 Pro",
        "region": "LL/A",
        "board": {"imei": "001234567890123"},
    }
    assert resolve_template_text(
        "{{device_name}} | {{region}} | {{board.imei}}", data
    ) == "iPhone 14 Pro | LL/A | 001234567890123"
    assert resolve_template_text("{{missing}}", data) == ""


def test_resolve_binding_value_preserves_leading_zeroes() -> None:
    assert resolve_binding_value("imei", {"imei": "000123"}) == "000123"
