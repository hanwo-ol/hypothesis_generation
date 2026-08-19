from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

from harness_runtime.artifacts import ArtifactStore
from harness_runtime.config import validate_harness_config
from harness_runtime.errors import ContractError, TransitionError
from harness_runtime.sandbox import execute_reviewed_python
from harness_runtime.schemas import SchemaRegistry
from harness_runtime.state import StateMachine, initial_state
from harness_runtime.transport import ingest_antigravity_output, parse_raw_json, resume_snapshot
from harness_runtime.util import sha256_file, utc_now


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]


class RuntimeControlTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.schemas = SchemaRegistry(REPOSITORY_ROOT)
        self.run_id = "run_20260819T020000Z_ab12cd34"
        self.store = ArtifactStore(self.root, self.run_id, self.schemas, create=True)
        self.store.write_state(initial_state(self.run_id, "input.csv", "target", "patient", "timestamp"))

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def test_retry_counter_enters_hitl_on_exact_limit(self) -> None:
        machine = StateMachine(self.store)
        first = machine.record_failure("code_review", "rejected", "review-1")
        second = machine.record_failure("code_review", "rejected", "review-2")
        third = machine.record_failure("code_review", "rejected", "review-3")
        self.assertEqual([first["retry_counters"]["code_review"], second["retry_counters"]["code_review"], third["retry_counters"]["code_review"]], [1, 2, 3])
        self.assertEqual((third["status"], third["current_state"]), ("human_required", "human_in_the_loop"))
        with self.assertRaises(TransitionError):
            machine.record_failure("code_review", "rejected", "review-4")

    def test_retry_reset_requires_explicit_human_approval(self) -> None:
        machine = StateMachine(self.store)
        for index in range(3):
            machine.record_failure("code_review", "rejected", f"review-{index}")
        with self.assertRaises(TransitionError):
            machine.reset_retry("code_review", human_approved=False)
        reset = machine.reset_retry("code_review", human_approved=True)
        self.assertEqual(reset["retry_counters"]["code_review"], 0)

    def test_empty_template_disease_fails_fast(self) -> None:
        config = REPOSITORY_ROOT / ".agents" / "config" / "harness_config.yaml"
        with self.assertRaises(ContractError):
            validate_harness_config(config)
        validated = validate_harness_config(config, "Parkinson's disease")
        self.assertEqual(validated["study"]["target_disease"], "Parkinson's disease")

    def test_raw_json_rejects_markdown_and_nonfinite_values(self) -> None:
        with self.assertRaises(ContractError):
            parse_raw_json(b"```json\n{}\n```")
        with self.assertRaises(ContractError):
            parse_raw_json(b'{"value": NaN}')

    def test_proposal_requires_structured_output_and_matching_run(self) -> None:
        payload = {
            "schema_version": "1.0.0",
            "message_type": "bootstrap_request",
            "run_id": self.run_id,
            "iteration": 0,
            "raw_data_path": "input.csv",
            "metadata": {"target_column": "target", "patient_id_column": "patient", "time_column": "timestamp", "sampling_rate_hz": 20},
            "target_disease": "Parkinson's disease",
        }
        with self.assertRaises(ContractError):
            ingest_antigravity_output(self.store, self.schemas, json.dumps(payload).encode())
        path = ingest_antigravity_output(self.store, self.schemas, json.dumps({"structured_output": payload, "response": "diagnostic"}).encode(), "bootstrap_request")
        self.assertTrue(path.is_file())

    def test_resume_uses_persisted_state_not_conversation(self) -> None:
        machine = StateMachine(self.store)
        machine.record_failure("critic", "rejected", "critic-1")
        snapshot = resume_snapshot(self.store)
        self.schemas.validate("resume_context.schema.json", snapshot)
        self.assertEqual(snapshot["retry_counters"]["critic"], 1)
        self.assertEqual(snapshot["run_id"], self.run_id)

    def test_sandbox_requires_review_hash_and_emits_raw_json(self) -> None:
        code = self.store.write_text_once("code/stage.py", 'import json\nprint(json.dumps({"status": "ok"}))\n')
        code_hash = sha256_file(code)
        now = utc_now()
        receipt = {
            "schema_version": "1.0.0", "receipt_id": f"{self.run_id}_000_review", "run_id": self.run_id,
            "sequence": 0, "stage": "review", "attempt": 1, "status": "validated", "started_at": now,
            "finished_at": now, "command": ["review"], "exit_code": 0, "input_hashes": {},
            "output_hashes": {"code/stage.py": code_hash}, "validators": {"review_approved": True}, "code_sha256": code_hash,
        }
        self.store.write_receipt(receipt)
        result = execute_reviewed_python(self.store, "code/stage.py", python_executable=Path(sys.executable), timeout_seconds=10)
        self.assertEqual(result["structured_output"], {"status": "ok"})
        self.assertTrue(result["isolation"]["network_audit_denied"])

    def test_sandbox_denies_network(self) -> None:
        code = self.store.write_text_once("code/network.py", 'import socket\nsocket.socket()\nprint("{}")\n')
        code_hash = sha256_file(code)
        now = utc_now()
        self.store.write_receipt({
            "schema_version": "1.0.0", "receipt_id": f"{self.run_id}_001_review", "run_id": self.run_id,
            "sequence": 1, "stage": "review", "attempt": 1, "status": "validated", "started_at": now,
            "finished_at": now, "command": ["review"], "exit_code": 0, "input_hashes": {},
            "output_hashes": {"code/network.py": code_hash}, "validators": {"review_approved": True}, "code_sha256": code_hash,
        })
        with self.assertRaises(ContractError):
            execute_reviewed_python(self.store, "code/network.py", python_executable=Path(sys.executable), timeout_seconds=10)


if __name__ == "__main__":
    unittest.main()
