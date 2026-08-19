from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from harness_runtime.artifacts import ArtifactStore
from harness_runtime.errors import ArtifactError, ContractError, TransitionError
from harness_runtime.pipeline import PipelineRequest, SyntheticPipeline
from harness_runtime.schemas import SchemaRegistry
from harness_runtime.state import StateMachine, initial_state
from harness_runtime.validators import validate_features, validate_model_and_predictions, validate_report


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]


def make_fixture(root: Path) -> tuple[Path, Path]:
    rng = np.random.default_rng(42)
    rows: list[pd.DataFrame] = []
    sample_rate = 20
    sample_count = 200
    for partition_index, partition in enumerate(("discovery", "model_selection", "inference")):
        base = pd.Timestamp("2026-01-01T00:00:00Z") + pd.Timedelta(days=partition_index * 31)
        for subject_index in range(18):
            target = subject_index % 2
            subject = f"SYN-{partition_index}-{subject_index:02d}"
            elapsed = np.arange(sample_count) / sample_rate
            frequency = 5.0 if target else 1.2
            amplitude = 1.5 if target else 0.25
            signal = amplitude * np.sin(2 * np.pi * frequency * elapsed) + rng.normal(0, 0.05, sample_count)
            timestamps = base + pd.Timedelta(minutes=subject_index) + pd.to_timedelta(elapsed, unit="s")
            rows.append(pd.DataFrame({
                "subject_key": subject,
                "timestamp": timestamps.strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
                "accel_x": signal,
                "accel_y": signal * 0.7 + rng.normal(0, 0.05, sample_count),
                "accel_z": signal * 0.4 + rng.normal(0, 0.05, sample_count),
                "condition": target,
                "synthetic_partition": partition,
            }))
    raw_path = root / "synthetic.csv"
    pd.concat(rows, ignore_index=True).to_csv(raw_path, index=False)
    literature = {"sources": [
        {"identifier_type": "PMID", "identifier": "23206750", "url": "https://pubmed.ncbi.nlm.nih.gov/23206750/", "verified": True, "independent_cohort": True, "effect_direction": "positive"},
        {"identifier_type": "PMID", "identifier": "33066691", "url": "https://pubmed.ncbi.nlm.nih.gov/33066691/", "verified": True, "independent_cohort": True, "effect_direction": "positive"},
    ]}
    literature_path = root / "literature.json"
    literature_path.write_text(json.dumps(literature), encoding="utf-8")
    return raw_path, literature_path


class RuntimeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.raw_path, self.literature_path = make_fixture(self.root)
        self.schemas = SchemaRegistry(REPOSITORY_ROOT)

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def run_pipeline(self, suffix: str = "a1b2c3d4") -> tuple[SyntheticPipeline, dict]:
        request = PipelineRequest(
            raw_data_path=self.raw_path,
            literature_path=self.literature_path,
            target_column="condition",
            patient_id_column="subject_key",
            time_column="timestamp",
            partition_column="synthetic_partition",
            sampling_rate_hz=20,
            target_disease="Parkinson's disease",
            run_id=f"run_20260819T010000Z_{suffix}",
        )
        pipeline = SyntheticPipeline(REPOSITORY_ROOT, self.root, request)
        return pipeline, pipeline.run()

    def test_positive_pipeline_reaches_completed_with_valid_manifest(self) -> None:
        pipeline, result = self.run_pipeline()
        self.assertEqual(result["message_type"], "writer_result")
        state = pipeline.store.load_state()
        self.assertEqual((state["status"], state["current_state"]), ("completed", "completed"))
        self.assertGreater(pipeline.store.verify_manifest(), 20)
        for stage in ("bootstrap", "preprocessing", "engineering", "review", "execution", "critic", "writer"):
            pipeline.store.require_validated_receipt(stage)
        model = json.loads(pipeline.store.path("models/model.json").read_text(encoding="utf-8"))
        self.assertEqual(model["model_type"], "single_feature_threshold_v1")
        self.assertIn("1.000000", pipeline.store.path("reports/final_report.md").read_text(encoding="utf-8"))

    def test_state_skip_is_rejected(self) -> None:
        store = ArtifactStore(self.root, "run_20260819T010001Z_a1b2c3d4", self.schemas, create=True)
        store.write_state(initial_state(store.run_id, str(self.raw_path), "condition", "subject_key", "timestamp"))
        with self.assertRaises(TransitionError):
            StateMachine(store).transition("engineering", "engineering_result")

    def test_execution_without_reviewer_receipt_is_rejected(self) -> None:
        store = ArtifactStore(self.root, "run_20260819T010002Z_a1b2c3d4", self.schemas, create=True)
        state = initial_state(store.run_id, str(self.raw_path), "condition", "subject_key", "timestamp")
        state["current_state"] = "review"
        store.write_state(state)
        with self.assertRaises(ContractError):
            StateMachine(store).transition("execution", "review_result")

    def test_reversed_feature_labels_are_rejected(self) -> None:
        raw = pd.read_csv(self.raw_path)
        truth = raw[["subject_key", "condition", "synthetic_partition"]].drop_duplicates()
        features = truth.copy()
        features["condition"] = 1 - features["condition"]
        features["rms"] = 1.0
        with self.assertRaises(ContractError):
            validate_features(features, raw, "subject_key", "condition", "synthetic_partition", ["rms"])

    def test_dummy_model_is_rejected(self) -> None:
        model = self.root / "model.pkl"
        model.write_bytes(b"dummy_model")
        frame = pd.DataFrame({"subject_key": ["a", "b"], "condition": [0, 1], "rms": [0.1, 1.0]})
        predictions = self.root / "predictions.csv"
        pd.DataFrame({"subject_key": ["a", "b"], "condition": [0, 1], "score": [0.1, 1.0], "prediction": [0, 1]}).to_csv(predictions, index=False)
        with self.assertRaises(ContractError):
            validate_model_and_predictions(model, frame, predictions, "subject_key", "condition", 1.0)

    def test_empty_report_is_rejected(self) -> None:
        report = self.root / "report.md"
        report.write_text("# Final Report\n", encoding="utf-8")
        with self.assertRaises(ContractError):
            validate_report(report, ["dominant_frequency"])

    def test_manifest_detects_tampering(self) -> None:
        pipeline, _ = self.run_pipeline("b1c2d3e4")
        pipeline.store.path("models/model.json").write_text("{}\n", encoding="utf-8")
        with self.assertRaises(ArtifactError):
            pipeline.store.verify_manifest()


if __name__ == "__main__":
    unittest.main()
