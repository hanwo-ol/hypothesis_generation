from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from harness_runtime.errors import ContractError
from harness_runtime.literature import verify_evidence_file, verify_identifier
from harness_runtime.models import apply_allowlisted_model
from harness_runtime.statistics import mann_whitney_two_sided


class RuntimeExtensionTests(unittest.TestCase):
    def test_linear_logistic_model_is_allowlisted_and_recomputed(self) -> None:
        frame = pd.DataFrame({"a": [-2.0, 2.0], "b": [0.0, 0.0]})
        score, prediction = apply_allowlisted_model({
            "model_type": "linear_logistic_v1", "features": ["a", "b"], "coefficients": [2.0, 0.5], "intercept": 0.0
        }, frame)
        self.assertTrue(score[0] < 0.5 < score[1])
        np.testing.assert_array_equal(prediction, [0, 1])
        with self.assertRaises(ContractError):
            apply_allowlisted_model({"model_type": "pickle_v1"}, frame)

    def test_large_sample_mann_whitney_has_method_provenance(self) -> None:
        result = mann_whitney_two_sided(np.arange(30, dtype=float), np.arange(30, 60, dtype=float))
        self.assertEqual(result["method"], "asymptotic_normal_tie_corrected_continuity_v1")
        self.assertEqual(result["backend_version"], "0.2.0")
        self.assertLess(result["pvalue"], 0.05)

    def test_pubmed_registry_response_is_bound_by_hash(self) -> None:
        raw = json.dumps({"result": {"123": {"uid": "123", "title": "Test record"}}}).encode()
        result = verify_identifier("PMID", "123", fetcher=lambda url, timeout: raw)
        self.assertTrue(result["existence_verified"])
        self.assertEqual(result["title"], "Test record")
        self.assertEqual(len(result["response_sha256"]), 64)

    def test_doi_registry_mismatch_is_rejected(self) -> None:
        raw = json.dumps({"message": {"DOI": "10.1/different", "title": ["Other"]}}).encode()
        with self.assertRaises(ContractError):
            verify_identifier("DOI", "10.1/requested", fetcher=lambda url, timeout: raw)

    def test_verified_evidence_file_is_immutable_output(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "input.json"
            output = root / "verified.json"
            source.write_text(json.dumps({"sources": [{"identifier_type": "PMID", "identifier": "123", "independent_cohort": True}]}), encoding="utf-8")
            raw = json.dumps({"result": {"123": {"uid": "123", "title": "Test record"}}}).encode()
            result = verify_evidence_file(source, output, fetcher=lambda url, timeout: raw)
            self.assertEqual(result["source_count"], 1)
            verified = json.loads(output.read_text(encoding="utf-8"))["sources"][0]
            self.assertEqual(verified["verification_method"], "live_registry_lookup_v1")
            with self.assertRaises(ContractError):
                verify_evidence_file(source, output, fetcher=lambda url, timeout: raw)


if __name__ == "__main__":
    unittest.main()
