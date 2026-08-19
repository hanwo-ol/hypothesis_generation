from __future__ import annotations

from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

from .errors import ContractError
from .util import load_json


class SchemaRegistry:
    def __init__(self, repository_root: Path):
        self.schema_root = repository_root.resolve() / ".agents" / "schemas"
        if not self.schema_root.is_dir():
            raise ContractError(f"Schema directory not found: {self.schema_root}")
        self._cache: dict[str, dict[str, Any]] = {}

    def schema(self, name: str) -> dict[str, Any]:
        if name not in self._cache:
            path = self.schema_root / name
            if not path.is_file():
                raise ContractError(f"Schema not found: {path}")
            schema = load_json(path)
            Draft202012Validator.check_schema(schema)
            self._cache[name] = schema
        return self._cache[name]

    def validate(self, name: str, payload: Any) -> None:
        validator = Draft202012Validator(self.schema(name), format_checker=FormatChecker())
        errors = sorted(validator.iter_errors(payload), key=lambda item: list(item.absolute_path))
        if errors:
            summary = "; ".join(
                f"{'/'.join(map(str, error.absolute_path)) or '<root>'}: {error.message}"
                for error in errors[:5]
            )
            raise ContractError(f"{name} validation failed: {summary}")
