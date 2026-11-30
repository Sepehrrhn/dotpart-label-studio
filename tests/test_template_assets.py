import json
from pathlib import Path

from dotpart.templates import LabelElement, LabelTemplate, TemplateRepository


def test_template_image_assets_are_copied_and_survive_source_removal(tmp_path) -> None:
    source = tmp_path / "source" / "dotpart-logo.png"
    source.parent.mkdir(parents=True)
    source.write_bytes(b"fake image payload for repository test")

    repository = TemplateRepository(tmp_path / "templates")
    template = LabelTemplate(
        template_id="image-test",
        name="Image test",
        elements=[
            LabelElement(
                element_type="image",
                x_mm=1,
                y_mm=1,
                width_mm=10,
                height_mm=5,
                image_path=repository.import_image("image-test", source),
            )
        ],
    )
    template_path = repository.save(template)
    stored_json = json.loads(template_path.read_text(encoding="utf-8"))
    stored_image_path = Path(stored_json["elements"][0]["image_path"])

    assert not stored_image_path.is_absolute()
    assert (repository.root / stored_image_path).is_file()
    assert "assets/image-test" in stored_image_path.as_posix()

    source.unlink()
    loaded = repository.load("image-test")
    assert loaded.elements[0].image_path is not None
    assert Path(loaded.elements[0].image_path).is_file()

    assert repository.delete("image-test") is True
    assert not (repository.root / "assets" / "image-test").exists()


def test_same_image_name_with_different_content_is_kept_as_two_assets(tmp_path) -> None:
    repository = TemplateRepository(tmp_path / "templates")
    template_id = "asset-collision"
    source_a = tmp_path / "a" / "logo.png"
    source_b = tmp_path / "b" / "logo.png"
    source_a.parent.mkdir()
    source_b.parent.mkdir()
    source_a.write_bytes(b"first")
    source_b.write_bytes(b"second")

    asset_a = Path(repository.import_image(template_id, source_a))
    asset_b = Path(repository.import_image(template_id, source_b))
    assert asset_a != asset_b
    assert asset_a.is_file()
    assert asset_b.is_file()
