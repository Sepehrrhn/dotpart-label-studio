from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from dotpart.core.paths import templates_dir
from dotpart.templates.models import LabelTemplate


class TemplateRepository:
    """Versioned JSON template storage in the current user's local data directory."""

    def __init__(self, root: str | Path | None = None) -> None:
        self.root = Path(root) if root is not None else templates_dir()
        self.root.mkdir(parents=True, exist_ok=True)

    def _path_for(self, template_id: str) -> Path:
        if not template_id or any(
            character not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-"
            for character in template_id
        ):
            raise ValueError("Invalid template identifier.")
        return self.root / f"{template_id}.json"

    def save(self, template: LabelTemplate) -> Path:
        payload = template.to_dict()
        destination = self._path_for(template.template_id)
        destination.parent.mkdir(parents=True, exist_ok=True)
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
            raise ValueError("Template JSON must contain an object.")
        template = LabelTemplate.from_dict(data)
        if template.template_id != template_id:
            raise ValueError("Template file name does not match its template_id.")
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
            return True
        except FileNotFoundError:
            return False
