from dotpart.templates.presets import create_default_board_template


def test_default_board_template_is_valid_and_uses_physical_size() -> None:
    template = create_default_board_template()
    template.validate()
    assert template.width_mm == 30
    assert template.height_mm == 20
    assert any(element.element_type == "qrcode" for element in template.elements)
    assert any("{{imei}}" in element.text for element in template.elements)
