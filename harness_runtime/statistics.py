from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd

from .errors import ContractError
from .validators import exact_mann_whitney_two_sided


def mann_whitney_two_sided(x: np.ndarray, y: np.ndarray) -> dict[str, Any]:
    """Return exact small-sample or tie-corrected asymptotic inference with provenance."""
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    if len(x) == 0 or len(y) == 0 or not np.isfinite(np.concatenate([x, y])).all():
        raise ContractError("Mann-Whitney requires two non-empty finite groups")
    if len(x) + len(y) <= 22:
        statistic, pvalue = exact_mann_whitney_two_sided(x, y)
        return {"statistic": statistic, "pvalue": pvalue, "method": "exact_permutation_v1", "backend": "harness_runtime", "backend_version": "0.2.0"}
    combined = np.concatenate([x, y])
    ranks = pd.Series(combined).rank(method="average").to_numpy()
    n_x, n_y = len(x), len(y)
    statistic = float(ranks[:n_x].sum() - n_x * (n_x + 1) / 2)
    _, counts = np.unique(combined, return_counts=True)
    n_total = n_x + n_y
    tie_term = float(np.sum(counts**3 - counts))
    variance = n_x * n_y / 12.0 * ((n_total + 1) - tie_term / (n_total * (n_total - 1)))
    if variance <= 0:
        raise ContractError("Mann-Whitney variance is zero after tie correction")
    mean = n_x * n_y / 2.0
    continuity = 0.5 if statistic != mean else 0.0
    z = (abs(statistic - mean) - continuity) / math.sqrt(variance)
    pvalue = math.erfc(abs(z) / math.sqrt(2.0))
    return {
        "statistic": statistic,
        "pvalue": min(max(pvalue, 0.0), 1.0),
        "method": "asymptotic_normal_tie_corrected_continuity_v1",
        "backend": "harness_runtime",
        "backend_version": "0.2.0",
        "z": z,
    }
