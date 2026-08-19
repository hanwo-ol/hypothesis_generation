from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .errors import ContractError


_SCALAR = re.compile(r"^(?P<indent>\s*)(?P<key>[A-Za-z_][A-Za-z0-9_]*):(?:\s*(?P<value>.*))?$")


def _scalar(value: str) -> Any:
    value = value.strip()
    if value == "":
        return {}
    if value.startswith(('"', "'")) and value.endswith(value[0]):
        return value[1:-1]
    if value.lower() in {"true", "false"}:
        return value.lower() == "true"
    if value.lower() in {"null", "none"}:
        return None
    try:
        return float(value) if any(token in value for token in (".", "e", "E")) else int(value)
    except ValueError:
        return value


def load_mapping_yaml(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise ContractError(f"Harness config does not exist: {path}")
    root: dict[str, Any] = {}
    stack: list[tuple[int, dict[str, Any]]] = [(-1, root)]
    for number, raw_line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw_line.split("#", 1)[0].rstrip()
        if not line.strip():
            continue
        match = _SCALAR.match(line)
        if not match or "\t" in match.group("indent"):
            raise ContractError(f"Unsupported config syntax at line {number}")
        indent = len(match.group("indent"))
        while stack[-1][0] >= indent:
            stack.pop()
        parent = stack[-1][1]
        key = match.group("key")
        if key in parent:
            raise ContractError(f"Duplicate config key at line {number}: {key}")
        parsed = _scalar(match.group("value") or "")
        parent[key] = parsed
        if isinstance(parsed, dict):
            stack.append((indent, parsed))
    return root


def validate_harness_config(path: Path, target_override: str | None = None) -> dict[str, Any]:
    payload = load_mapping_yaml(path)
    try:
        study = payload["study"]
        thresholds = payload["thresholds"]
        orchestration = payload["orchestration"]
    except (KeyError, TypeError) as error:
        raise ContractError("Config must define study, orchestration, and thresholds mappings") from error
    disease = target_override if target_override is not None else study.get("target_disease")
    if not isinstance(disease, str) or not disease.strip():
        raise ContractError("study.target_disease must be non-empty or supplied by --target-disease")
    for name in ("max_retry_code_review", "max_retry_critic", "max_retry_performance"):
        if not isinstance(thresholds.get(name), int) or thresholds[name] < 1:
            raise ContractError(f"thresholds.{name} must be an integer >= 1")
    if not isinstance(orchestration.get("schema_version"), str) or not orchestration["schema_version"]:
        raise ContractError("orchestration.schema_version must be non-empty")
    study["target_disease"] = disease.strip()
    return payload
