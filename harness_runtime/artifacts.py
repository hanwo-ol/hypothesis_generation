from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .errors import ArtifactError, ContractError
from .schemas import SchemaRegistry
from .util import atomic_write, canonical_json_bytes, ensure_relative_path, sha256_file


class ArtifactStore:
    def __init__(self, project_root: Path, run_id: str, schemas: SchemaRegistry, create: bool = False):
        self.project_root = project_root.resolve()
        self.run_id = run_id
        self.schemas = schemas
        self.run_root = self.project_root / "artifacts" / run_id
        if create:
            if self.run_root.exists():
                raise ArtifactError(f"Run already exists: {self.run_root}")
            self.run_root.mkdir(parents=True)
        elif not self.run_root.is_dir():
            raise ArtifactError(f"Run not found: {self.run_root}")

    def path(self, relative: str | Path) -> Path:
        try:
            return ensure_relative_path(self.run_root, relative)
        except ValueError as error:
            raise ArtifactError(str(error)) from error

    def write_bytes_once(self, relative: str | Path, data: bytes) -> Path:
        target = self.path(relative)
        if target.exists():
            raise ArtifactError(f"Immutable artifact already exists: {target}")
        atomic_write(target, data)
        return target

    def write_json_once(self, relative: str | Path, value: Any, schema_name: str | None = None) -> Path:
        if schema_name:
            self.schemas.validate(schema_name, value)
        return self.write_bytes_once(relative, canonical_json_bytes(value))

    def write_text_once(self, relative: str | Path, value: str) -> Path:
        return self.write_bytes_once(relative, value.encode("utf-8"))

    def write_state(self, state: dict[str, Any]) -> Path:
        self.schemas.validate("run_state.schema.json", state)
        history_root = self.path("state/history")
        history_root.mkdir(parents=True, exist_ok=True)
        sequence = len(list(history_root.glob("*.json")))
        history_path = self.write_json_once(
            f"state/history/{sequence:03d}_{state['current_state']}.json", state, "run_state.schema.json"
        )
        atomic_write(self.path("state/run_state.json"), canonical_json_bytes(state))
        return history_path

    def load_state(self) -> dict[str, Any]:
        state_path = self.path("state/run_state.json")
        if not state_path.is_file():
            raise ArtifactError("Current run state does not exist")
        state = json.loads(state_path.read_text(encoding="utf-8"))
        self.schemas.validate("run_state.schema.json", state)
        return state

    def append_decision(self, event: dict[str, Any]) -> None:
        self.schemas.validate("auxiliary.schema.json", event)
        path = self.path("decision_log.jsonl")
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n")

    def write_receipt(self, receipt: dict[str, Any]) -> Path:
        self.schemas.validate("stage_receipt.schema.json", receipt)
        return self.write_json_once(
            f"receipts/{receipt['sequence']:03d}_{receipt['stage']}.json",
            receipt,
            "stage_receipt.schema.json",
        )

    def require_validated_receipt(self, stage: str) -> Path:
        receipts = sorted(self.path("receipts").glob(f"*_{stage}.json")) if self.path("receipts").exists() else []
        if not receipts:
            raise ContractError(f"Validated receipt missing for stage: {stage}")
        receipt = json.loads(receipts[-1].read_text(encoding="utf-8"))
        self.schemas.validate("stage_receipt.schema.json", receipt)
        if receipt["status"] != "validated" or not all(receipt["validators"].values()):
            raise ContractError(f"Receipt is not fully validated: {receipts[-1]}")
        for relative, expected in receipt["output_hashes"].items():
            path = self.path(relative)
            if not path.is_file() or sha256_file(path) != expected:
                raise ContractError(f"Receipt output hash mismatch: {relative}")
        return receipts[-1]

    def finalize_manifest(self) -> Path:
        manifest = self.path("manifest.sha256")
        if manifest.exists():
            raise ArtifactError("Manifest already finalized")
        entries: list[str] = []
        for path in sorted(item for item in self.run_root.rglob("*") if item.is_file()):
            if path == manifest:
                continue
            relative = path.relative_to(self.run_root).as_posix()
            entries.append(f"{sha256_file(path)}  {relative}")
        if not entries:
            raise ArtifactError("Cannot finalize an empty run")
        return self.write_text_once("manifest.sha256", "\n".join(entries) + "\n")

    def verify_manifest(self) -> int:
        manifest = self.path("manifest.sha256")
        if not manifest.is_file():
            raise ArtifactError("Manifest is missing")
        count = 0
        for line in manifest.read_text(encoding="utf-8").splitlines():
            expected, relative = line.split("  ", 1)
            path = self.path(relative)
            if not path.is_file() or sha256_file(path) != expected:
                raise ArtifactError(f"Manifest mismatch: {relative}")
            count += 1
        return count
