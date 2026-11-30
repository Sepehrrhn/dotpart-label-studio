import pytest

from dotpart.templates import LabelElement, LabelTemplate, TemplateRepository


def test_template_round_trip_preserves_physical_dimensions_and_elements(tmp_path) -> None:
    template = LabelTemplate(
        template_id="dotpart-board-30x20",
        name="Board small",
        width_mm=30,
        height_mm=20,
        elements=[
            LabelElement(
                element_id="model",
                element_type="text",
                x_mm=1,
                y_mm=1,
                width_mm=20,
                height_mm=4,
                text="{{device_name}}",
                font_size_pt=8,
            ),
            LabelElement(
                element_id="imei-qr",
                element_type="qrcode",
                x_mm=22,
                y_mm=1,
                width_mm=7,
                height_mm=7,
                field="imei",
            ),
        ],
    )
    repository = TemplateRepository(tmp_path)
    saved_path = repository.save(template)
    loaded = repository.load(template.template_id)

    assert saved_path.exists()
    assert loaded.width_mm == 30
    assert loaded.height_mm == 20
    assert loaded.elements[0].text == "{{device_name}}"
    assert loaded.elements[1].element_type == "qrcode"


def test_template_rejects_elements_outside_physical_page() -> None:
    template = LabelTemplate(
        width_mm=30,
        height_mm=20,
        elements=[
            LabelElement(
                element_type="text",
                x_mm=29,
                y_mm=1,
                width_mm=5,
                height_mm=4,
            )
        ],
    )
    with pytest.raises(ValueError, match="right edge"):
        template.validate()


def test_template_rejects_path_traversal_ids(tmp_path) -> None:
    repository = TemplateRepository(tmp_path)
    template = LabelTemplate(template_id="../outside")
    with pytest.raises(ValueError, match="template_id"):
        repository.save(template)


def test_template_repository_lists_and_deletes(tmp_path) -> None:
    repository = TemplateRepository(tmp_path)
    one = LabelTemplate(template_id="one", name="One")
    two = LabelTemplate(template_id="two", name="Two")
    repository.save(one)
    repository.save(two)

    assert [item.template_id for item in repository.list_templates()] == ["one", "two"]
    assert repository.delete("one") is True
    assert repository.delete("one") is False
