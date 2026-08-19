from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .artifacts import ArtifactStore
from .errors import ContractError
from .schemas import SchemaRegistry
from .util import load_json
from .validators import (
    exact_mann_whitney_two_sided,
    validate_features,
    validate_literature_evidence,
    validate_model_and_predictions,
    validate_report,
    validate_review_evidence,
    validate_split_manifest,
)


def validate_completed_run(repository_root: Path, project_root: Path, run_id: str) -> dict[str, Any]:
    schemas = SchemaRegistry(repository_root)
    store = ArtifactStore(project_root, run_id, schemas)
    state = store.load_state()
    if state["status"] != "completed" or state["current_state"] != "completed":
        raise ContractError("Run is not completed")
    for stage in ("bootstrap", "preprocessing", "engineering", "review", "execution", "critic", "writer"):
        store.require_validated_receipt(stage)
    manifest_entries = store.verify_manifest()

    request = load_json(store.path("inputs/runtime_request.json"))
    raw_path = Path(request["raw_data_path"])
    literature_path = Path(request["literature_path"])
    if not raw_path.is_file() or not literature_path.is_file():
        raise ContractError("Committed input provenance is no longer readable")
    raw = pd.read_csv(raw_path)
    cleaned = pd.read_csv(store.path("data/cleaned.csv"))
    if len(raw) != len(cleaned):
        raise ContractError("Cleaned row count differs from raw input")
    target = request["metadata"]["target_column"]
    patient = request["metadata"]["patient_id_column"]
    time_column = request["metadata"]["time_column"]
    partition = request["partition_column"]
    validate_split_manifest(
        store.path("data/split_manifest.json"), cleaned, partition, patient, time_column, schemas
    )

    feature_manifest = load_json(store.path("data/feature_manifest.json"))
    feature_names = feature_manifest["features"]
    features = pd.read_csv(store.path("data/features.csv"))
    validate_features(features, cleaned, patient, target, partition, feature_names)
    if time_column not in features.columns:
        raise ContractError("Patient feature table is missing time provenance")

    validate_review_evidence(store.path("review/review_evidence.json"), store.path("code/modeling_executor.py"))
    modeling = load_json(store.path("handoffs/modeling_result.json"))
    schemas.validate("handoff.schema.json", modeling)
    selection = features[features[partition].eq("model_selection")].copy()
    recomputed_auc, recomputed_f1 = validate_model_and_predictions(
        store.path("models/model.json"),
        selection,
        store.path("predictions/model_selection.csv"),
        patient,
        target,
        modeling["performance_metrics"]["auc"],
    )
    if abs(recomputed_f1 - modeling["performance_metrics"].get("f1_score", recomputed_f1)) > 1e-12:
        raise ContractError("Stored F1 does not match recomputed F1")

    critic = load_json(store.path("handoffs/critic_result.json"))
    schemas.validate("handoff.schema.json", critic)
    inference = features[features[partition].eq("inference")].copy()
    verified_sources = validate_literature_evidence(literature_path, minimum=2)
    verified_ids = {(item["identifier_type"], item["identifier"]) for item in verified_sources}
    family_size = len(modeling["selected_features"])
    if family_size == 0:
        raise ContractError("Critic correction family is empty")
    for feature in modeling["selected_features"]:
        cases = inference.loc[inference[target].eq(1), feature].to_numpy(dtype=float)
        controls = inference.loc[inference[target].eq(0), feature].to_numpy(dtype=float)
        _, raw_pvalue = exact_mann_whitney_two_sided(cases, controls)
        corrected = min(raw_pvalue * family_size, 1.0)
        if abs(raw_pvalue - critic["raw_pvalues"].get(feature, -1.0)) > 1e-15:
            raise ContractError(f"Critic raw p-value mismatch: {feature}")
        if abs(corrected - critic["corrected_pvalues"].get(feature, -1.0)) > 1e-15:
            raise ContractError(f"Critic corrected p-value mismatch: {feature}")
        if feature in critic["passed_biomarkers"]:
            observed_ids = {
                (item["identifier_type"], item["identifier"])
                for item in critic["evidence_by_biomarker"].get(feature, [])
                if item.get("verified") is True and item.get("independent_cohort") is True
            }
            if len(observed_ids) < 2 or not observed_ids.issubset(verified_ids):
                raise ContractError(f"Critic evidence mismatch: {feature}")

    writer = load_json(store.path("handoffs/writer_result.json"))
    schemas.validate("handoff.schema.json", writer)
    report = store.path("reports/final_report.md")
    expected = [
        *critic["passed_biomarkers"],
        f"{recomputed_auc:.6f}",
        *[
            item["identifier"]
            for feature in critic["passed_biomarkers"]
            for item in critic["evidence_by_biomarker"].get(feature, [])
        ],
    ]
    validate_report(report, expected)
    return {
        "run_id": run_id,
        "status": "valid",
        "manifest_entries": manifest_entries,
        "recomputed_auc": recomputed_auc,
        "recomputed_f1": recomputed_f1,
        "semantic_revalidation": True,
    }
