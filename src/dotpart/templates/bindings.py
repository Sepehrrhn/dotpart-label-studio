from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any


_TOKEN = re.compile(r"\{\{\s*([A-Za-z0-9_.-]+)\s*\}\}")


def resolve_binding_value(key: str, data: Mapping[str, Any]) -> str:
    """Resolve a single field without evaluating expressions or Python code."""
    value: Any = data
    for part in key.split("."):
        if isinstance(value, Mapping):
            value = value.get(part)
        else:
            value = getattr(value, part, None)
        if value is None:
            return ""
    return str(value)


def resolve_template_text(text: str, data: Mapping[str, Any]) -> str:
    """Replace {{field}} tokens with record values; unknown fields stay empty."""
    return _TOKEN.sub(lambda match: resolve_binding_value(match.group(1), data), text)
