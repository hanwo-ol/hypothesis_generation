from __future__ import annotations

import json
import math
import pickle
from datetime import datetime
from itertools import combinations
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import pandas as pd

from .errors import ContractError
from .schemas import SchemaRegistry
from .util import load_json, sha256_file


REQUIRED_REVIEW_CHECKS = {
    "fit_on_train_only",
    "group_isolation",
    "time_order",
    "overlap_purge",
    "target_exclusion",
}


def auc(y: Iterable[int], score: Iterable[float]) -> float:
    y_series = pd.Series(list(y), dtype=int)
    score_series = pd.Series(list(score), dtype=float)
    if len(y_series) != len(score_series) or y_series.nunique() != 2:
        raise ContractError("AUC requires equal-length binary labels and scores")
    ranks = score_series.rank(method="average")
    n_positive = int(y_series.sum())
    n_negative = len(y_series) - n_positive
    return float(
        (ranks[y_series.eq(1)].sum() - n_positive * (n_positive + 1) / 2)
        / (n_positive * n_negative)
    )


def f1_score(y: Iterable[int], predicted: Iterable[int]) -> float:
    truth = np.asarray(list(y), dtype=int)
    prediction = np.asarray(list(predicted), dtype=int)
    true_positive = int(((truth == 1) & (prediction == 1)).sum())
    false_positive = int(((truth == 0) & (prediction == 1)).sum())
    false_negative = int(((truth == 1) & (prediction == 0)).sum())
    denominator = 2 * true_positive + false_positive + false_negative
    return 0.0 if denominator == 0 else 2 * true_positive / denominator


def exact_mann_whitney_two_sided(x: np.ndarray, y: np.ndarray) -> tuple[float, float]:
    if len(x) == 0 or len(y) == 0:
        raise ContractError("Mann-Whitney requires two non-empty groups")
    combined = np.concatenate([x.astype(float), y.astype(float)])
    ranks = pd.Series(combined).rank(method="average").to_numpy()
    n_x, n_y = len(x), len(y)
    if len(combined) > 22:
        raise ContractError("Exact permutation guard exceeded; use an audited statistical backend")
    constant = n_x * (n_x + 1) / 2
    observed_u = float(ranks[:n_x].sum() - constant)
    mean_u = n_x * n_y / 2.0
    observed_distance = abs(observed_u - mean_u)
    extreme = 0
    total = 0
    for selected in combinations(range(n_x + n_y), n_x):
        permuted_u = float(ranks[list(selected)].sum() - constant)
        if abs(permuted_u - mean_u) >= observed_distance - 1e-12:
            extreme += 1
        total += 1
    return observed_u, extreme / total


def validate_split_manifest(
    manifest_path: Path,
    raw: pd.DataFrame,
    partition_column: str,
    patient_column: str,
    time_column: str,
    schemas: SchemaRegistry,
) -> None:
    manifest = load_json(manifest_path)
    schemas.validate("split_manifest.schema.json", manifest)
    expected_purposes = ["discovery", "model_selection", "inference"]
    by_purpose = {item["purpose"]: item for item in manifest["partitions"]}
    if set(by_purpose) != set(expected_purposes):
        raise ContractError("Split manifest must contain exactly discovery, model_selection, and inference")
    actual_sets: list[set[str]] = []
    previous_end: datetime | None = None
    for purpose in expected_purposes:
        frame = raw[raw[partition_column].eq(purpose)]
        if frame.empty:
            raise ContractError(f"Partition is empty: {purpose}")
        actual_hashes = {
            __import__("hashlib").sha256(str(value).encode("utf-8")).hexdigest()
            for value in frame[patient_column].unique()
        }
        declared = set(by_purpose[purpose]["patient_id_hashes"])
        if actual_hashes != declared:
            raise ContractError(f"Patient hashes do not match raw partition: {purpose}")
        if int(by_purpose[purpose]["row_count"]) != len(frame):
            raise ContractError(f"Row count does not match raw partition: {purpose}")
        actual_start = pd.to_datetime(frame[time_column], utc=True).min().to_pydatetime()
        actual_end = pd.to_datetime(frame[time_column], utc=True).max().to_pydatetime()
        declared_start = datetime.fromisoformat(by_purpose[purpose]["start_time"].replace("Z", "+00:00"))
        declared_end = datetime.fromisoformat(by_purpose[purpose]["end_time"].replace("Z", "+00:00"))
        if actual_start != declared_start or actual_end != declared_end:
            raise ContractError(f"Time bounds do not match raw partition: {purpose}")
        if previous_end is not None and not previous_end < actual_start:
            raise ContractError(f"Partition time order violated at: {purpose}")
        previous_end = actual_end
        actual_sets.append(actual_hashes)
    if any(actual_sets[i] & actual_sets[j] for i in range(3) for j in range(i + 1, 3)):
        raise ContractError("Patient overlap detected across partitions")
    if manifest["purge_gap_seconds"] < manifest["window_size_seconds"] * (1 - manifest["window_overlap_pct"]):
        raise ContractError("Purge gap is smaller than the overlapping window stride")


def validate_features(
    features: pd.DataFrame,
    raw: pd.DataFrame,
    patient_column: str,
    target_column: str,
    partition_column: str,
    feature_names: list[str],
) -> None:
    required = {patient_column, target_column, partition_column, *feature_names}
    if not required.issubset(features.columns):
        raise ContractError(f"Feature table missing columns: {sorted(required - set(features.columns))}")
    if features[patient_column].duplicated().any():
        raise ContractError("Feature analysis unit must be one row per patient")
    truth = raw[[patient_column, target_column, partition_column]].drop_duplicates()
    if truth[patient_column].duplicated().any():
        raise ContractError("Raw target or partition is not constant within patient")
    merged = features.merge(truth, on=patient_column, suffixes=("", "_truth"), validate="one_to_one")
    if len(merged) != truth[patient_column].nunique():
        raise ContractError("Feature subjects do not match raw subjects")
    if not merged[target_column].equals(merged[f"{target_column}_truth"]):
        raise ContractError("Feature labels do not match raw truth")
    if not merged[partition_column].equals(merged[f"{partition_column}_truth"]):
        raise ContractError("Feature partitions do not match raw provenance")
    forbidden = {patient_column, target_column, partition_column, "timestamp"}
    if forbidden & set(feature_names):
        raise ContractError("Provenance or target column declared as a feature")
    numeric = features[feature_names].to_numpy(dtype=float)
    if not np.isfinite(numeric).all():
        raise ContractError("Feature table contains non-finite values")


def apply_threshold_model(model: dict[str, Any], frame: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    if model.get("model_type") != "single_feature_threshold_v1":
        raise ContractError("Unsupported or placeholder model type")
    feature = model.get("feature")
    if feature not in frame.columns:
        raise ContractError(f"Model feature missing: {feature}")
    direction = model.get("direction")
    threshold = model.get("threshold")
    if direction not in (-1, 1) or not isinstance(threshold, (int, float)) or not math.isfinite(threshold):
        raise ContractError("Invalid threshold model parameters")
    values = frame[feature].to_numpy(dtype=float)
    scores = direction * values
    predicted = (scores >= direction * float(threshold)).astype(int)
    return scores, predicted


def validate_model_and_predictions(
    model_path: Path,
    frame: pd.DataFrame,
    predictions_path: Path,
    patient_column: str,
    target_column: str,
    expected_auc: float,
) -> tuple[float, float]:
    raw = model_path.read_bytes()
    if raw.strip().lower() in {b"dummy_model", b"placeholder", b"todo"}:
        raise ContractError("Placeholder model artifact rejected")
    try:
        model = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        try:
            pickle.loads(raw)
        except Exception as error:
            raise ContractError("Model artifact is neither a supported JSON model nor a valid pickle") from error
        raise ContractError("Pickle model type is not allowlisted by the MVP runtime")
    predictions = pd.read_csv(predictions_path)
    expected_columns = {patient_column, target_column, "score", "prediction"}
    if not expected_columns.issubset(predictions.columns):
        raise ContractError("Prediction artifact is missing required columns")
    ordered = frame.sort_values(patient_column).reset_index(drop=True)
    observed = predictions.sort_values(patient_column).reset_index(drop=True)
    if not ordered[patient_column].equals(observed[patient_column]):
        raise ContractError("Prediction subjects do not match evaluation subjects")
    if not ordered[target_column].equals(observed[target_column]):
        raise ContractError("Prediction labels do not match feature truth")
    scores, predicted = apply_threshold_model(model, ordered)
    if not np.allclose(scores, observed["score"].to_numpy(dtype=float)):
        raise ContractError("Stored prediction scores do not match model recomputation")
    if not np.array_equal(predicted, observed["prediction"].to_numpy(dtype=int)):
        raise ContractError("Stored predictions do not match model recomputation")
    recomputed_auc = auc(ordered[target_column], scores)
    recomputed_f1 = f1_score(ordered[target_column], predicted)
    if abs(recomputed_auc - expected_auc) > 1e-12:
        raise ContractError("Stored AUC does not match recomputed AUC")
    return recomputed_auc, recomputed_f1


def validate_review_evidence(evidence_path: Path, code_path: Path) -> None:
    evidence = load_json(evidence_path)
    if evidence.get("approved") is not True or evidence.get("leakage_detected") is not False:
        raise ContractError("Reviewer did not approve execution")
    if set(evidence.get("checks", [])) != REQUIRED_REVIEW_CHECKS:
        raise ContractError("Reviewer evidence does not contain all mandatory checks")
    actual_hash = sha256_file(code_path)
    if evidence.get("reviewed_code_sha256") != actual_hash or evidence.get("code_sha256") != actual_hash:
        raise ContractError("Reviewer approval is not bound to the executed code hash")


def validate_literature_evidence(path: Path, minimum: int = 2) -> list[dict[str, Any]]:
    payload = load_json(path)
    sources = payload.get("sources", [])
    verified = []
    identifiers: set[tuple[str, str]] = set()
    for source in sources:
        key = (source.get("identifier_type"), source.get("identifier"))
        if source.get("verified") is not True or source.get("independent_cohort") is not True:
            continue
        if key[0] not in {"PMID", "DOI"} or not key[1] or key in identifiers:
            continue
        identifiers.add(key)
        verified.append(source)
    if len(verified) < minimum:
        raise ContractError(f"At least {minimum} independently verified literature sources are required")
    return verified


def validate_report(path: Path, expected_values: Iterable[str]) -> None:
    if not path.is_file():
        raise ContractError("Final report is missing")
    text = path.read_text(encoding="utf-8")
    required_sections = [
        "# Executive Summary",
        "# Methodology",
        "# Biomarker Results",
        "# Literature Cross-Validation",
        "# Limitations",
    ]
    if len(text.encode("utf-8")) < 500 or any(section not in text for section in required_sections):
        raise ContractError("Final report is empty or missing required sections")
    lowered = text.lower()
    if any(token in lowered for token in ("dummy_model", "placeholder", "todo")):
        raise ContractError("Final report contains placeholder content")
    for value in expected_values:
        if value not in text:
            raise ContractError(f"Final report does not contain committed result: {value}")
