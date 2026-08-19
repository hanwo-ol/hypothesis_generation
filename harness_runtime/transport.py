from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .artifacts import ArtifactStore
from .errors import ContractError
from .schemas import SchemaRegistry
from .util import canonical_json_bytes, sha256_bytes


def parse_raw_json(data: bytes) -> dict[str, Any]:
    if data.startswith(b"\xef\xbb\xbf"):
        raise ContractError("Raw JSON must not contain a UTF-8 BOM")
    try:
        value = json.loads(data.decode("utf-8"), parse_constant=lambda token: (_ for _ in ()).throw(ValueError(f"non-finite value: {token}")))
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as error:
        raise ContractError(f"Input is not one strict raw JSON value: {error}") from error
    if not isinstance(value, dict):
        raise ContractError("Raw JSON transport requires one top-level object")
    return value


def ingest_antigravity_output(store: ArtifactStore, schemas: SchemaRegistry, data: bytes, expected_message_type: str | None = None) -> Path:
    envelope = parse_raw_json(data)
    schemas.validate("proposal_envelope.schema.json", envelope)
    payload = envelope["structured_output"]
    schemas.validate("handoff.schema.json", payload)
    if payload["run_id"] != store.run_id:
        raise ContractError("Proposal run_id does not match the active run")
    if expected_message_type and payload["message_type"] != expected_message_type:
        raise ContractError("Proposal message_type does not match the expected stage")
    encoded = canonical_json_bytes(payload)
    digest = sha256_bytes(encoded)
    return store.write_bytes_once(f"proposals/{payload['iteration']:03d}_{payload['message_type']}_{digest[:12]}.json", encoded)


def resume_snapshot(store: ArtifactStore) -> dict[str, Any]:
    state = store.load_state()
    if state["status"] == "completed":
        store.verify_manifest()
    return {
        "schema_version": "1.0.0",
        "message_type": "resume_context",
        "run_id": store.run_id,
        "status": state["status"],
        "current_state": state["current_state"],
        "retry_counters": state["retry_counters"],
        "last_checkpoint": state.get("last_checkpoint"),
        "artifact_root": state["artifact_root"],
    }
