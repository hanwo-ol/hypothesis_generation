from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from harness_runtime.audit import validate_completed_run
from harness_runtime.errors import ContractError
from harness_runtime.pipeline import PipelineRequest, SyntheticPipeline
from tests.test_runtime import REPOSITORY_ROOT, make_fixture


class RuntimeAuditTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        raw, literature = make_fixture(self.root)
        request = PipelineRequest(
            raw_data_path=raw,
            literature_path=literature,
            target_column="condition",
            patient_id_column="subject_key",
            time_column="timestamp",
            partition_column="synthetic_partition",
            sampling_rate_hz=20,
            target_disease="Parkinson's disease",
            run_id="run_20260819T011500Z_deadbeef",
        )
        self.pipeline = SyntheticPipeline(REPOSITORY_ROOT, self.root, request)
        self.pipeline.run()

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def test_independent_semantic_revalidation_passes(self) -> None:
        result = validate_completed_run(REPOSITORY_ROOT, self.root, self.pipeline.run_id)
        self.assertTrue(result["semantic_revalidation"])
        self.assertEqual(result["recomputed_auc"], 1.0)

    def test_forged_hashes_do_not_hide_dummy_model(self) -> None:
        run = self.pipeline.store.run_root
        model = run / "models/model.json"
        model.write_bytes(b"dummy_model")
        model_hash = hashlib.sha256(model.read_bytes()).hexdigest()
        execution_receipt = next((run / "receipts").glob("*_execution.json"))
        receipt = json.loads(execution_receipt.read_text(encoding="utf-8"))
        receipt["output_hashes"]["models/model.json"] = model_hash
        execution_receipt.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        manifest = run / "manifest.sha256"
        lines = []
        for path in sorted(item for item in run.rglob("*") if item.is_file() and item != manifest):
            lines.append(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.relative_to(run).as_posix()}")
        manifest.write_text("\n".join(lines) + "\n", encoding="utf-8")
        with self.assertRaises(ContractError):
            validate_completed_run(REPOSITORY_ROOT, self.root, self.pipeline.run_id)


if __name__ == "__main__":
    unittest.main()
