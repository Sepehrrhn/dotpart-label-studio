from __future__ import annotations

import json
import os
import shutil
import tempfile
from pathlib import Path

from dotpart.core.paths import templates_dir
from dotpart.templates.models import LabelTemplate


class TemplateRepository:
    """Versioned JSON templates with self-contained image assets per template."""

    def __init__(self, root: str | Path | None = None) -> None:
        self.root = Path(root) if root is not None else templates_dir()
        self.root.mkdir(parents=True, exist_ok=True)

    def _validate_id(self, template_id: str) -> str:
        if not template_id or any(
            character not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-"
            for character in template_id
        ):
            raise ValueError("Invalid template identifier.")
        return template_id

    def _path_for(self, template_id: str) -> Path:
        return self.root / f"{self._validate_id(template_id)}.json"

    def _asset_dir(self, template_id: str) -> Path:
        return self.root / "assets" / self._validate_id(template_id)

    def import_image(self, template_id: str, source_path: str | Path) -> str:
        """Copy an image into the template's managed asset folder and return its absolute path."""
        self._validate_id(template_id)
        source = Path(source_path).expanduser().resolve()
        if not source.is_file():
            raise FileNotFoundError(f"Image file does not exist: {source}")
        allowed_extensions = {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".gif"}
        if source.suffix.lower() not in allowed_extensions:
            raise ValueError("Supported image formats are PNG, JPG, JPEG, BMP, WEBP and GIF.")

        destination_dir = self._asset_dir(template_id)
        destination_dir.mkdir(parents=True, exist_ok=True)
        destination = destination_dir / source.name
        if source != destination.resolve():
            if destination.exists() and destination.stat().st_size != source.stat().st_size:
                destination = destination_dir / f"{source.stem}_{source.stat().st_size}{source.suffix}"
            if source != destination.resolve():
                shutil.copy2(source, destination)
        return str(destination.resolve())

    def _portable_payload(self, template: LabelTemplate) -> dict:
        payload = template.to_dict()
        for element in payload["elements"]:
            source_value = element.get("image_path")
            if not source_value:
                continue
            source = Path(source_value).expanduser()
            if not source.is_absolute():
                source = (self.root / source).resolve()
            if not source.is_file():
                raise FileNotFoundError(f"Image asset is missing: {source}")

            destination_dir = self._asset_dir(template.template_id)
            destination_dir.mkdir(parents=True, exist_ok=True)
            destination = destination_dir / source.name
            if source.resolve() != destination.resolve():
                if destination.exists() and destination.stat().st_size != source.stat().st_size:
                    destination = destination_dir / f"{source.stem}_{source.stat().st_size}{source.suffix}"
                if source.resolve() != destination.resolve():
                    shutil.copy2(source, destination)
            relative = destination.relative_to(self.root)
            element["image_path"] = relative.as_posix()
        return payload

    def save(self, template: LabelTemplate) -> Path:
        payload = self._portable_payload(template)
        destination = self._path_for(template.template_id)
        descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".{template.template_id}.",
            suffix=".tmp",
            dir=destination.parent,
            text=True,
        )
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
                json.dump(payload, stream, ensure_ascii=False, indent=2)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary_name, destination)
        except Exception:
            try:
                os.unlink(temporary_name)
            except OSError:
                pass
            raise
        return destination

    def load(self, template_id: str) -> LabelTemplate:
        path = self._path_for(template_id)
        with path.open("r", encoding="utf-8") as stream:
            data = json.load(stream)
        if not isinstance(data, dict):
            raise TypeError("Template JSON must contain an object.")
        template = LabelTemplate.from_dict(data)
        if template.template_id != template_id:
            raise ValueError("Template file name does not match its template_id.")

        for element in template.elements:
            if element.image_path:
                asset = Path(element.image_path)
                if not asset.is_absolute():
                    asset = self.root / asset
                element.image_path = str(asset.resolve())
        return template

    def list_templates(self) -> list[LabelTemplate]:
        templates: list[LabelTemplate] = []
        for path in sorted(self.root.glob("*.json"), key=lambda item: item.name.lower()):
            templates.append(self.load(path.stem))
        return templates

    def delete(self, template_id: str) -> bool:
        path = self._path_for(template_id)
        try:
            path.unlink()
        except FileNotFoundError:
            return False
        shutil.rmtree(self._asset_dir(template_id), ignore_errors=True)
        return True
