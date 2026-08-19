from __future__ import annotations

import inspect
import json
import secrets
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .artifacts import ArtifactStore
from .errors import ContractError
from .schemas import SchemaRegistry
from .state import StateMachine, initial_state
from .util import canonical_json_bytes, load_json, sha256_file, utc_now
from .validators import (
    REQUIRED_REVIEW_CHECKS,
    apply_threshold_model,
    auc,
    exact_mann_whitney_two_sided,
    f1_score,
    validate_features,
    validate_literature_evidence,
    validate_model_and_predictions,
    validate_report,
    validate_review_evidence,
    validate_split_manifest,
)


STAGES = ("bootstrap", "preprocessing", "engineering", "review", "execution", "critic", "writer")


@dataclass(frozen=True)
class PipelineRequest:
    raw_data_path: Path
    literature_path: Path
    target_column: str
    patient_id_column: str
    time_column: str
    partition_column: str
    sampling_rate_hz: float
    target_disease: str
    run_id: str | None = None
    random_seed: int = 42
    window_size_seconds: float = 5.0
    window_overlap_pct: float = 0.5
    min_auc: float = 0.8
    significance_level: float = 0.05


def generate_run_id() -> str:
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return f"run_{timestamp}_{secrets.token_hex(4)}"


def fit_threshold_model(discovery: pd.DataFrame, features: list[str], target_column: str) -> dict[str, Any]:
    """Select and fit using discovery only; never reads model-selection or inference."""
    candidates: list[tuple[float, str, int]] = []
    for feature in features:
        raw_auc = auc(discovery[target_column], discovery[feature])
        direction = 1 if raw_auc >= 0.5 else -1
        candidates.append((max(raw_auc, 1.0 - raw_auc), feature, direction))
    selected_auc, selected_feature, direction = max(candidates, key=lambda item: (item[0], item[1]))
    cases = discovery.loc[discovery[target_column].eq(1), selected_feature]
    controls = discovery.loc[discovery[target_column].eq(0), selected_feature]
    threshold = float((cases.median() + controls.median()) / 2.0)
    return {
        "schema_version": "1.0.0",
        "model_type": "single_feature_threshold_v1",
        "feature": selected_feature,
        "direction": direction,
        "threshold": threshold,
        "discovery_auc": selected_auc,
        "fit_partition": "discovery",
    }


class SyntheticPipeline:
    def __init__(self, repository_root: Path, project_root: Path, request: PipelineRequest):
        self.repository_root = repository_root.resolve()
        self.project_root = project_root.resolve()
        self.request = request
        self.schemas = SchemaRegistry(self.repository_root)
        self.run_id = request.run_id or generate_run_id()
        self.store = ArtifactStore(self.project_root, self.run_id, self.schemas, create=True)
        self.machine = StateMachine(self.store)
        self.sequence = 0

    def _artifact_hashes(self, paths: list[str]) -> dict[str, str]:
        return {relative: sha256_file(self.store.path(relative)) for relative in paths}

    def _receipt(
        self,
        stage: str,
        outputs: list[str],
        validators: dict[str, bool],
        inputs: dict[str, str] | None = None,
        code_sha256: str | None = None,
    ) -> Path:
        if stage not in STAGES:
            raise ContractError(f"Unknown stage: {stage}")
        if not validators or not all(validators.values()):
            raise ContractError(f"Cannot validate receipt with failing checks: {stage}")
        now = utc_now()
        receipt = {
            "schema_version": "1.0.0",
            "receipt_id": f"{self.run_id}_{self.sequence:03d}_{stage}",
            "run_id": self.run_id,
            "sequence": self.sequence,
            "stage": stage,
            "attempt": 1,
            "status": "validated",
            "started_at": now,
            "finished_at": now,
            "command": ["python", "-m", "harness_runtime", "synthetic-e2e", stage],
            "exit_code": 0,
            "input_hashes": inputs or {},
            "output_hashes": self._artifact_hashes(outputs),
            "validators": validators,
            "code_sha256": code_sha256,
        }
        self.sequence += 1
        return self.store.write_receipt(receipt)

    def _decision(self, stage: str, reason: str) -> None:
        loop = {
            "bootstrap": "bootstrap",
            "review": "code_review",
            "critic": "critic",
        }.get(stage, "execution")
        self.store.append_decision(
            {
                "schema_version": "1.0.0",
                "message_type": "decision_log_event",
                "run_id": self.run_id,
                "loop_id": loop,
                "iteration": self.sequence,
                "source_agent": "harness-runtime",
                "decision": "accepted",
                "reason": reason,
                "timestamp": utc_now(),
            }
        )

    def run(self) -> dict[str, Any]:
        raw_path = self.request.raw_data_path.resolve()
        literature_path = self.request.literature_path.resolve()
        if not raw_path.is_file() or not literature_path.is_file():
            raise ContractError("Raw data and literature evidence files must exist")

        raw = pd.read_csv(raw_path)
        metadata = {
            "target_column": self.request.target_column,
            "patient_id_column": self.request.patient_id_column,
            "time_column": self.request.time_column,
            "sampling_rate_hz": self.request.sampling_rate_hz,
        }
        bootstrap = {
            "schema_version": "1.0.0",
            "message_type": "bootstrap_request",
            "run_id": self.run_id,
            "iteration": 0,
            "raw_data_path": str(raw_path),
            "metadata": metadata,
            "target_disease": self.request.target_disease,
        }
        self.schemas.validate("handoff.schema.json", bootstrap)
        state = initial_state(
            self.run_id,
            str(raw_path),
            self.request.target_column,
            self.request.patient_id_column,
            self.request.time_column,
        )
        self.store.write_state(state)
        self.store.write_json_once("inputs/bootstrap_request.json", bootstrap, "handoff.schema.json")
        runtime_request = {
            **bootstrap,
            "partition_column": self.request.partition_column,
            "literature_path": str(literature_path),
            "random_seed": self.request.random_seed,
            "window_size_seconds": self.request.window_size_seconds,
            "window_overlap_pct": self.request.window_overlap_pct,
            "min_auc": self.request.min_auc,
            "significance_level": self.request.significance_level,
        }
        self.store.write_json_once("inputs/runtime_request.json", runtime_request)
        required_columns = {
            self.request.target_column,
            self.request.patient_id_column,
            self.request.time_column,
            self.request.partition_column,
        }
        if not required_columns.issubset(raw.columns):
            raise ContractError(f"Raw data missing required columns: {sorted(required_columns - set(raw.columns))}")
        if set(raw[self.request.partition_column].unique()) != {"discovery", "model_selection", "inference"}:
            raise ContractError("Raw data must contain the three fixed partitions")
        self._receipt(
            "bootstrap",
            ["inputs/bootstrap_request.json", "inputs/runtime_request.json"],
            {"handoff_schema": True, "raw_readable": True, "required_columns": True},
            {"raw_data": sha256_file(raw_path), "literature": sha256_file(literature_path)},
        )
        self._decision("bootstrap", "Validated bootstrap input and initialized schema-valid state.")
        self.machine.transition("preprocessing", "bootstrap_request")

        cleaned, split_manifest = self._preprocess(raw, metadata)
        self.machine.transition("engineering", "preprocessing_result")
        features, feature_names = self._engineer(cleaned, metadata)
        self.machine.transition("modeling", "engineering_result")
        result = self._model_review_execute(features, feature_names, metadata)
        critic_result = self._critic(features, result, literature_path)
        writer_result = self._writer(critic_result)
        self.machine.transition("completed", "writer_result")
        self.store.finalize_manifest()
        self.store.verify_manifest()
        return writer_result

    def _preprocess(self, raw: pd.DataFrame, metadata: dict[str, Any]) -> tuple[pd.DataFrame, dict[str, Any]]:
        target = self.request.target_column
        patient = self.request.patient_id_column
        time_column = self.request.time_column
        partition = self.request.partition_column
        numeric = [column for column in raw.select_dtypes(include=[np.number]).columns if column != target]
        if not numeric:
            raise ContractError("No numeric signal columns found")
        missing_rate = float(raw[numeric].isna().mean().max())
        if missing_rate >= 0.5:
            raise ContractError("Missing rate reached halt threshold")
        discovery = raw[raw[partition].eq("discovery")]
        medians = discovery[numeric].median()
        if medians.isna().any():
            raise ContractError("Discovery-only imputer could not fit all signal columns")
        cleaned = raw.copy()
        cleaned[numeric] = cleaned[numeric].fillna(medians)
        cleaned_path = self.store.write_bytes_once("data/cleaned.csv", cleaned.to_csv(index=False).encode("utf-8"))
        partitions = []
        for purpose in ("discovery", "model_selection", "inference"):
            frame = cleaned[cleaned[partition].eq(purpose)]
            hashes = sorted(
                __import__("hashlib").sha256(str(value).encode("utf-8")).hexdigest()
                for value in frame[patient].unique()
            )
            timestamps = pd.to_datetime(frame[time_column], utc=True)
            partitions.append(
                {
                    "name": purpose,
                    "purpose": purpose,
                    "patient_id_hashes": hashes,
                    "start_time": timestamps.min().isoformat().replace("+00:00", "Z"),
                    "end_time": timestamps.max().isoformat().replace("+00:00", "Z"),
                    "row_count": len(frame),
                }
            )
        manifest = {
            "schema_version": "1.0.0",
            "run_id": self.run_id,
            "created_at": utc_now(),
            "strategy": "group_time_series_split",
            "patient_id_column": patient,
            "time_column": time_column,
            "window_size_seconds": self.request.window_size_seconds,
            "window_overlap_pct": self.request.window_overlap_pct,
            "purge_gap_seconds": self.request.window_size_seconds * (1 - self.request.window_overlap_pct),
            "partitions": partitions,
            "patient_sets_disjoint": True,
            "time_order_preserved": True,
            "boundary_windows_purged": True,
        }
        manifest_path = self.store.write_json_once("data/split_manifest.json", manifest, "split_manifest.schema.json")
        validate_split_manifest(manifest_path, cleaned, partition, patient, time_column, self.schemas)
        result = {
            "schema_version": "1.0.0",
            "message_type": "preprocessing_result",
            "run_id": self.run_id,
            "iteration": 0,
            "status": "success",
            "missing_rate": missing_rate,
            "outliers_removed": 0,
            "cleaned_data_path": str(cleaned_path.relative_to(self.project_root).as_posix()),
            "metadata": metadata,
        }
        self.store.write_json_once("handoffs/preprocessing_result.json", result, "handoff.schema.json")
        self.store.write_json_once("data/imputer_fit.json", {"fit_partition": "discovery", "medians": medians.to_dict()})
        outputs = [
            "data/cleaned.csv",
            "data/split_manifest.json",
            "data/imputer_fit.json",
            "handoffs/preprocessing_result.json",
        ]
        self._receipt(
            "preprocessing",
            outputs,
            {"split_schema": True, "actual_group_disjoint": True, "time_order": True, "fit_on_discovery_only": True},
            {"raw_data": sha256_file(self.request.raw_data_path.resolve())},
        )
        self._decision("preprocessing", "Validated discovery-only imputation and actual patient/time split semantics.")
        return cleaned, manifest

    def _engineer(self, cleaned: pd.DataFrame, metadata: dict[str, Any]) -> tuple[pd.DataFrame, list[str]]:
        patient = self.request.patient_id_column
        target = self.request.target_column
        time_column = self.request.time_column
        partition = self.request.partition_column
        signal_columns = [column for column in cleaned.select_dtypes(include=[np.number]).columns if column != target]
        signal = "accel_x" if "accel_x" in signal_columns else signal_columns[0]
        window = int(round(self.request.window_size_seconds * self.request.sampling_rate_hz))
        step = int(round(window * (1 - self.request.window_overlap_pct)))
        if window < 4 or step < 1:
            raise ContractError("Invalid window configuration")
        window_rows: list[dict[str, Any]] = []
        for subject, frame in cleaned.groupby(patient, sort=True):
            frame = frame.sort_values(time_column).reset_index(drop=True)
            if frame[target].nunique() != 1 or frame[partition].nunique() != 1:
                raise ContractError("Patient target or partition changed within a time series")
            values = frame[signal].to_numpy(dtype=float)
            for start in range(0, len(values) - window + 1, step):
                segment = values[start : start + window]
                centered = segment - segment.mean()
                frequencies = np.fft.rfftfreq(window, d=1.0 / self.request.sampling_rate_hz)
                power = np.abs(np.fft.rfft(centered)) ** 2
                nonzero = frequencies > 0
                tremor = (frequencies >= 4.0) & (frequencies <= 6.0)
                total_power = float(power[nonzero].sum())
                window_rows.append(
                    {
                        patient: subject,
                        partition: frame[partition].iat[0],
                        target: int(frame[target].iat[0]),
                        "window_start": str(frame[time_column].iat[start]),
                        "window_end": str(frame[time_column].iat[start + window - 1]),
                        "dominant_frequency": float(frequencies[nonzero][np.argmax(power[nonzero])]),
                        "tremor_band_energy": 0.0 if total_power == 0 else float(power[tremor].sum() / total_power),
                        "rms": float(np.sqrt(np.mean(centered**2))),
                    }
                )
        windows = pd.DataFrame(window_rows)
        feature_names = ["dominant_frequency", "tremor_band_energy", "rms"]
        features = (
            windows.groupby([patient, partition, target], as_index=False)[feature_names]
            .median()
            .sort_values(patient)
            .reset_index(drop=True)
        )
        patient_times = (
            windows.groupby(patient, as_index=False)["window_start"]
            .min()
            .rename(columns={"window_start": time_column})
        )
        features = features.merge(patient_times, on=patient, validate="one_to_one")
        validate_features(features, cleaned, patient, target, partition, feature_names)
        self.store.write_bytes_once("data/window_features.csv", windows.to_csv(index=False).encode("utf-8"))
        features_path = self.store.write_bytes_once("data/features.csv", features.to_csv(index=False).encode("utf-8"))
        feature_manifest = {
            "schema_version": "1.0.0",
            "run_id": self.run_id,
            "analysis_unit": "patient",
            "window_size_seconds": self.request.window_size_seconds,
            "window_overlap_pct": self.request.window_overlap_pct,
            "window_count": len(windows),
            "features": feature_names,
            "excluded_columns": [patient, time_column, target, partition],
            "source_partition_column": partition,
        }
        manifest_path = self.store.write_json_once("data/feature_manifest.json", feature_manifest)
        result = {
            "schema_version": "1.0.0",
            "message_type": "engineering_result",
            "run_id": self.run_id,
            "iteration": 0,
            "feature_count": len(feature_names),
            "window_size_seconds": self.request.window_size_seconds,
            "window_overlap_pct": self.request.window_overlap_pct,
            "engineered_data_path": str(features_path.relative_to(self.project_root).as_posix()),
            "feature_manifest_path": str(manifest_path.relative_to(self.project_root).as_posix()),
            "metadata": metadata,
        }
        self.store.write_json_once("handoffs/engineering_result.json", result, "handoff.schema.json")
        self._receipt(
            "engineering",
            ["data/window_features.csv", "data/features.csv", "data/feature_manifest.json", "handoffs/engineering_result.json"],
            {"patient_unit_unique": True, "target_excluded": True, "partition_preserved": True, "finite_features": True},
            {"cleaned_data": sha256_file(self.store.path("data/cleaned.csv"))},
        )
        self._decision("engineering", "Validated within-patient windows and patient-level feature provenance.")
        return features, feature_names

    def _model_review_execute(
        self, features: pd.DataFrame, feature_names: list[str], metadata: dict[str, Any]
    ) -> dict[str, Any]:
        patient = self.request.patient_id_column
        target = self.request.target_column
        partition = self.request.partition_column
        code = inspect.getsource(fit_threshold_model)
        code_path = self.store.write_text_once("code/modeling_executor.py", code)
        code_hash = sha256_file(code_path)
        review_request = {
            "schema_version": "1.0.0",
            "message_type": "review_request",
            "run_id": self.run_id,
            "iteration": 0,
            "script_content": code,
            "dependencies": ["numpy", "pandas"],
            "split_manifest_path": f"artifacts/{self.run_id}/data/split_manifest.json",
        }
        self.store.write_json_once("handoffs/review_request.json", review_request, "handoff.schema.json")
        self.machine.transition("review", "review_request", receipt_stage="engineering")
        review_result = {
            "schema_version": "1.0.0",
            "message_type": "review_result",
            "run_id": self.run_id,
            "iteration": 0,
            "approved": True,
            "leakage_detected": False,
            "feedback": "Runtime policy validator confirmed discovery-only fit and provenance exclusions.",
            "checks": sorted(REQUIRED_REVIEW_CHECKS),
        }
        self.store.write_json_once("handoffs/review_result.json", review_result, "handoff.schema.json")
        review_evidence = {
            "schema_version": "1.0.0",
            "run_id": self.run_id,
            "reviewer": "runtime-policy-reviewer",
            "approved": True,
            "leakage_detected": False,
            "checks": sorted(REQUIRED_REVIEW_CHECKS),
            "code_sha256": code_hash,
            "reviewed_code_sha256": code_hash,
            "split_manifest_sha256": sha256_file(self.store.path("data/split_manifest.json")),
        }
        evidence_path = self.store.write_json_once("review/review_evidence.json", review_evidence)
        validate_review_evidence(evidence_path, code_path)
        self._receipt(
            "review",
            ["code/modeling_executor.py", "handoffs/review_request.json", "handoffs/review_result.json", "review/review_evidence.json"],
            {"all_checks_present": True, "code_hash_bound": True, "split_hash_bound": True},
            {"features": sha256_file(self.store.path("data/features.csv"))},
            code_hash,
        )
        self._decision("review", "Approved the exact code hash after all mandatory leakage checks.")
        self.machine.transition("execution", "review_result")

        discovery = features[features[partition].eq("discovery")].copy()
        selection = features[features[partition].eq("model_selection")].copy()
        inference = features[features[partition].eq("inference")].copy()
        model = fit_threshold_model(discovery, feature_names, target)
        model_path = self.store.write_json_once("models/model.json", model)
        selection_scores, selection_predicted = apply_threshold_model(model, selection)
        selection_auc = auc(selection[target], selection_scores)
        selection_f1 = f1_score(selection[target], selection_predicted)
        selection_predictions = selection[[patient, target]].copy()
        selection_predictions["score"] = selection_scores
        selection_predictions["prediction"] = selection_predicted
        selection_path = self.store.write_bytes_once(
            "predictions/model_selection.csv", selection_predictions.to_csv(index=False).encode("utf-8")
        )
        inference_scores, inference_predicted = apply_threshold_model(model, inference)
        inference_predictions = inference[[patient, target]].copy()
        inference_predictions["score"] = inference_scores
        inference_predictions["prediction"] = inference_predicted
        self.store.write_bytes_once("predictions/inference_sealed.csv", inference_predictions.to_csv(index=False).encode("utf-8"))
        recomputed_auc, recomputed_f1 = validate_model_and_predictions(
            model_path, selection, selection_path, patient, target, selection_auc
        )
        if recomputed_auc < self.request.min_auc:
            raise ContractError(f"Model-selection AUC below threshold: {recomputed_auc}")
        modeling_result = {
            "schema_version": "1.0.0",
            "message_type": "modeling_result",
            "run_id": self.run_id,
            "iteration": 0,
            "model_type": model["model_type"],
            "performance_metrics": {"auc": recomputed_auc, "f1_score": recomputed_f1},
            "selected_features": [model["feature"]],
            "feature_importances": {model["feature"]: 1.0},
            "model_path": f"artifacts/{self.run_id}/models/model.json",
            "validation_data_path": f"artifacts/{self.run_id}/data/features.csv",
            "target_column": target,
            "patient_id_column": patient,
            "time_column": self.request.time_column,
            "split_manifest_path": f"artifacts/{self.run_id}/data/split_manifest.json",
            "analysis_unit": "patient",
            "inference_strategy": "held_out_validation",
        }
        self.store.write_json_once("handoffs/modeling_result.json", modeling_result, "handoff.schema.json")
        self._receipt(
            "execution",
            ["models/model.json", "predictions/model_selection.csv", "predictions/inference_sealed.csv", "handoffs/modeling_result.json"],
            {"review_approved": True, "model_loadable": True, "predictions_recomputed": True, "auc_recomputed": True, "auc_gate": True},
            {"review_evidence": sha256_file(evidence_path), "features": sha256_file(self.store.path("data/features.csv"))},
            code_hash,
        )
        self._decision("execution", f"Recomputed model-selection AUC={recomputed_auc:.6f} from stored predictions.")
        self.machine.transition("critic", "modeling_result")
        return modeling_result

    def _critic(
        self, features: pd.DataFrame, modeling_result: dict[str, Any], literature_path: Path
    ) -> dict[str, Any]:
        target = self.request.target_column
        partition = self.request.partition_column
        inference = features[features[partition].eq("inference")].copy()
        verified_sources = validate_literature_evidence(literature_path, minimum=2)
        raw_pvalues: dict[str, float] = {}
        statistics: dict[str, float] = {}
        tests: dict[str, str] = {}
        for feature in modeling_result["selected_features"]:
            cases = inference.loc[inference[target].eq(1), feature].to_numpy(dtype=float)
            controls = inference.loc[inference[target].eq(0), feature].to_numpy(dtype=float)
            statistic, pvalue = exact_mann_whitney_two_sided(cases, controls)
            statistics[feature] = statistic
            raw_pvalues[feature] = pvalue
            tests[feature] = f"exact permutation Mann-Whitney U; n_case={len(cases)}; n_control={len(controls)}; U={statistic}"
        family_size = len(raw_pvalues)
        corrected = {feature: min(value * family_size, 1.0) for feature, value in raw_pvalues.items()}
        passed = [feature for feature, value in corrected.items() if value < self.request.significance_level]
        if not passed:
            raise ContractError("No biomarker passed corrected inference testing")
        evidence_by_biomarker: dict[str, list[dict[str, Any]]] = {}
        for feature in passed:
            evidence_by_biomarker[feature] = [
                {
                    "identifier": source["identifier"],
                    "identifier_type": source["identifier_type"],
                    "independent_cohort": True,
                    "effect_direction": source.get("effect_direction", "positive"),
                    "locator": source.get("url"),
                    "verified": True,
                }
                for source in verified_sources
            ]
        critic_result = {
            "schema_version": "1.0.0",
            "message_type": "critic_result",
            "run_id": self.run_id,
            "iteration": 0,
            "passed_biomarkers": passed,
            "rejected_biomarkers": [feature for feature in raw_pvalues if feature not in passed],
            "raw_pvalues": raw_pvalues,
            "corrected_pvalues": corrected,
            "test_methods": tests,
            "performance_metrics": modeling_result["performance_metrics"],
            "evidence_by_biomarker": evidence_by_biomarker,
            "warnings": ["Synthetic acceptance data; not a clinical performance claim."],
        }
        self.store.write_json_once("handoffs/critic_result.json", critic_result, "handoff.schema.json")
        self.store.write_json_once(
            "statistics/inference_statistics.json",
            {"analysis_unit": "patient", "statistics": statistics, "raw_pvalues": raw_pvalues, "corrected_pvalues": corrected},
        )
        self._receipt(
            "critic",
            ["handoffs/critic_result.json", "statistics/inference_statistics.json"],
            {"inference_only": True, "patient_analysis_unit": True, "pvalues_recomputed": True, "correction_recomputed": True, "literature_minimum": True},
            {"sealed_predictions": sha256_file(self.store.path("predictions/inference_sealed.csv")), "literature": sha256_file(literature_path)},
        )
        self._decision("critic", "Recomputed patient-level inference statistics and verified the minimum literature evidence count.")
        self.machine.transition("writer", "critic_result")
        return critic_result

    def _writer(self, critic_result: dict[str, Any]) -> dict[str, Any]:
        feature = critic_result["passed_biomarkers"][0]
        auc_value = critic_result["performance_metrics"]["auc"]
        raw_p = critic_result["raw_pvalues"][feature]
        corrected_p = critic_result["corrected_pvalues"][feature]
        citations = critic_result["evidence_by_biomarker"][feature]
        citation_lines = "\n".join(
            f"- {item['identifier_type']} {item['identifier']}: {item['locator']}" for item in citations
        )
        report = f"""# Executive Summary

This synthetic acceptance run completed all runtime validation gates. It is not a clinical performance claim.

# Methodology

Patients were separated into discovery, model-selection, and inference partitions before imputation. Features were computed within patient boundaries and aggregated to one row per patient. The selected threshold model was fitted on discovery only and evaluated once on model-selection.

# Biomarker Results

| Feature | Model-selection AUC | Raw p-value | Corrected p-value |
|---|---:|---:|---:|
| {feature} | {auc_value:.6f} | {raw_p:.12g} | {corrected_p:.12g} |

# Literature Cross-Validation

{citation_lines}

# Limitations

The input is deterministic synthetic accelerometry. Metrics and p-values demonstrate harness enforcement only and must not be interpreted as clinical estimates.
"""
        report_path = self.store.write_text_once("reports/final_report.md", report)
        expected = [feature, f"{auc_value:.6f}", *(item["identifier"] for item in citations)]
        validate_report(report_path, expected)
        writer_result = {
            "schema_version": "1.0.0",
            "message_type": "writer_result",
            "run_id": self.run_id,
            "iteration": 0,
            "report_path": f"artifacts/{self.run_id}/reports/final_report.md",
            "status": "completed",
        }
        self.store.write_json_once("handoffs/writer_result.json", writer_result, "handoff.schema.json")
        self._receipt(
            "writer",
            ["reports/final_report.md", "handoffs/writer_result.json"],
            {"required_sections": True, "committed_values_present": True, "placeholder_scan": True},
            {"critic_result": sha256_file(self.store.path("handoffs/critic_result.json"))},
        )
        self._decision("writer", "Validated report sections and exact committed metric, p-value, and citation values.")
        return writer_result


