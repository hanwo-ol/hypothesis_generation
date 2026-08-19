from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd

from .errors import ContractError


MODEL_ALLOWLIST = {"single_feature_threshold_v1", "linear_logistic_v1"}


def apply_allowlisted_model(model: dict[str, Any], frame: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    model_type = model.get("model_type")
    if model_type not in MODEL_ALLOWLIST:
        raise ContractError(f"Model type is not allowlisted: {model_type}")
    if model_type == "single_feature_threshold_v1":
        feature = model.get("feature")
        direction = model.get("direction")
        threshold = model.get("threshold")
        if feature not in frame or direction not in (-1, 1) or not isinstance(threshold, (int, float)) or not math.isfinite(threshold):
            raise ContractError("Invalid threshold model")
        score = direction * frame[feature].to_numpy(dtype=float)
        return score, (score >= direction * float(threshold)).astype(int)
    features = model.get("features")
    coefficients = model.get("coefficients")
    intercept = model.get("intercept")
    if not isinstance(features, list) or not features or len(features) != len(coefficients or []):
        raise ContractError("Invalid logistic feature/coefficient contract")
    if len(set(features)) != len(features) or any(feature not in frame for feature in features):
        raise ContractError("Logistic model features are missing or duplicated")
    values = np.asarray(coefficients, dtype=float)
    if not np.isfinite(values).all() or not isinstance(intercept, (int, float)) or not math.isfinite(intercept):
        raise ContractError("Logistic model parameters must be finite")
    logits = frame[features].to_numpy(dtype=float) @ values + float(intercept)
    logits = np.clip(logits, -709, 709)
    probability = 1.0 / (1.0 + np.exp(-logits))
    return probability, (probability >= 0.5).astype(int)
